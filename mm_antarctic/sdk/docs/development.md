# Antarctic SDK 开发文档

本文档详细描述 SDK 的技术架构、函数接口定义及实现原理。

## 1. 项目背景

Antarctic Exchange 是一个链下撮合、链上结算的永续合约 DEX，不提供公开 API。因此 SDK 采用 **Playwright 浏览器自动化** 方案，通过模拟用户操作与页面 DOM 交互来获取数据和执行操作。

## 2. 技术架构

### 2.1 架构图

```
┌─────────────────────────────────────────────────────────────────┐
│                         用户代码层                               │
│   ax = Antarctic()                                              │
│   ax.connect() / ax.get_orderbook() / ax.place_order()          │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                      client.py (Antarctic 类)                    │
│   - 统一入口，封装所有公开 API                                    │
│   - 同步/异步转换层                                              │
└─────────────────────────────────────────────────────────────────┘
                                │
                ┌───────────────┼───────────────┐
                ▼               ▼               ▼
┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐
│  _internal/     │ │  _internal/     │ │  _internal/     │
│  browser.py     │ │  parser.py      │ │  actions.py     │
│  浏览器会话管理  │ │  DOM 数据解析   │ │  页面操作执行   │
└─────────────────┘ └─────────────────┘ └─────────────────┘
                │               │               │
                └───────────────┼───────────────┘
                                ▼
                    ┌─────────────────────┐
                    │  _internal/poller.py │
                    │  事件轮询检测        │
                    └─────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Playwright Browser                          │
│                     (Chromium 实例)                             │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                   Antarctic Exchange Web                         │
│                   https://www.antarctic.exchange                │
└─────────────────────────────────────────────────────────────────┘
```

### 2.2 模块职责

| 模块 | 文件 | 职责 |
|------|------|------|
| 入口层 | `client.py` | 统一对外 API，同步/异步封装 |
| 浏览器管理 | `_internal/browser.py` | Playwright 生命周期管理、页面导航 |
| 数据解析 | `_internal/parser.py` | DOM 元素定位、数据提取与解析 |
| 操作执行 | `_internal/actions.py` | 下单、撤单、平仓等页面操作 |
| 事件轮询 | `_internal/poller.py` | 订单成交、持仓变化检测 |
| 数据模型 | `models.py` | 数据结构定义 |
| 异常定义 | `exceptions.py` | 错误类型定义 |

## 3. 数据模型定义

### 3.1 OrderBookLevel - 订单簿单档

```python
@dataclass
class OrderBookLevel:
    price: float    # 价格
    amount: float   # 数量 (USDT)
    total: float    # 累计数量 (USDT)
```

### 3.2 OrderBook - 订单簿

```python
@dataclass
class OrderBook:
    symbol: str                    # 交易对，如 "BTCUSDT"
    timestamp: int                 # 时间戳 (毫秒)
    asks: list[OrderBookLevel]     # 卖单列表 (价格升序)
    bids: list[OrderBookLevel]     # 买单列表 (价格降序)
```

### 3.3 FundingRate - 资金费率

```python
@dataclass
class FundingRate:
    symbol: str           # 交易对
    rate: float           # 费率 (小数形式，0.000236 = 0.0236%)
    countdown: int        # 距下次结算的秒数
    next_funding_time: int  # 下次结算时间戳 (毫秒)
```

### 3.4 Ticker - 行情摘要

```python
@dataclass
class Ticker:
    symbol: str         # 交易对
    last: float         # 最新价
    index_price: float  # 指数价格
    mark_price: float   # 标记价格
    change_24h: float   # 24h 涨跌幅 (小数形式)
    high_24h: float     # 24h 最高价
    low_24h: float      # 24h 最低价
    volume_24h: float   # 24h 成交量
    turnover_24h: float # 24h 成交额 (USDT)
    open_interest: float  # 合约持仓量 (USDT)
```

### 3.5 Account - 账户信息

```python
@dataclass
class Account:
    fund_balance: float         # 资金账户余额
    trade_balance: float        # 交易账户余额
    available_margin: float     # 全仓可用保证金
    leverage: float             # 账户杠杆
    margin_ratio: float         # 保证金率
    unrealized_pnl: float       # 未实现盈亏
    position_value: float       # 仓位价值
    maintenance_margin: float   # 维持保证金
```

### 3.6 Position - 持仓信息

```python
@dataclass
class Position:
    symbol: str           # 合约名称
    side: str             # "long" / "short"
    mode: str             # "cross" (全仓) / "isolated" (逐仓)
    size: float           # 仓位价值 (USDT)
    contracts: float      # 合约数量
    entry_price: float    # 开仓均价
    mark_price: float     # 标记价
    liq_price: float      # 强平价
    margin: float         # 保证金
    margin_ratio: float   # 保证金率
    unrealized_pnl: float # 未实现盈亏
    realized_pnl: float   # 已实现盈亏
    tp_price: Optional[float]  # 止盈价
    sl_price: Optional[float]  # 止损价
```

### 3.7 Order - 委托订单

```python
@dataclass
class Order:
    id: str               # 订单 ID
    symbol: str           # 合约名称
    side: str             # "buy" / "sell"
    type: str             # "limit" / "market" / "plan" / "tp_sl"
    price: Optional[float]  # 委托价格 (市价单为 None)
    amount: float         # 委托数量 (USDT)
    filled: float         # 已成交数量
    status: str           # "open" / "partial" / "filled" / "canceled"
    mode: str             # "cross" / "isolated"
    created_at: int       # 创建时间戳 (毫秒)
```

## 4. 函数接口详细定义

### 4.1 浏览器会话管理 (_internal/browser.py)

#### `BrowserSession.__init__(headless: bool = True)`

初始化浏览器会话管理器。

**参数:**
- `headless`: 是否无头模式运行浏览器

**实现原理:**
- 初始化实例变量，不启动浏览器

---

#### `BrowserSession.connect(timeout: int = 120) -> None`

连接到交易所并等待用户登录。

**参数:**
- `timeout`: 等待登录完成的超时时间 (秒)

**实现原理:**
1. 启动 Playwright Chromium 浏览器实例
2. 创建浏览器上下文，设置 viewport 和 user-agent
3. 导航到交易页面 `https://www.antarctic.exchange/zh-MY/trade/perpetual/btc_usdt`
4. 关闭可能的弹窗 (公告、Intercom 消息)
5. 轮询检测登录状态：
   - 检查账户余额是否显示数值 (非 "--")
   - 检查登录按钮是否消失
6. 超时未登录则抛出 `TimeoutError`

---

#### `BrowserSession.navigate_to_symbol(symbol: str) -> None`

导航到指定交易对页面。

**参数:**
- `symbol`: 交易对，如 "BTCUSDT" 或 "btc_usdt"

**实现原理:**
1. 标准化 symbol 格式
2. 构建目标 URL
3. 使用 `page.goto()` 导航
4. 等待订单簿元素加载完成

---

#### `BrowserSession.close() -> None`

关闭浏览器会话，释放资源。

**实现原理:**
- 按顺序关闭 page → context → browser → playwright

---

### 4.2 DOM 解析器 (_internal/parser.py)

#### `DOMParser.parse_orderbook(symbol: str, depth: int = 8) -> OrderBook`

解析订单簿数据。

**参数:**
- `symbol`: 交易对
- `depth`: 深度档位 (1-8)

**返回:**
- `OrderBook` 对象

**实现原理:**
1. 定位订单簿容器：`text=价格(USDT)` 的祖先元素
2. 获取所有可点击的行元素
3. 找到中间价格位置 (买卖分隔线)
4. 中间价格上方为卖单 (asks)，下方为买单 (bids)
5. 逐行解析价格、数量、合计
6. 卖单按价格升序排列，买单按价格降序排列

**页面元素定位:**
```
订单簿区域结构:
├── 表头: 价格(USDT) | 数量(USDT) | 合计(USDT)
├── 卖单行 (红色) × 8
├── 中间价格 (分隔线)
└── 买单行 (绿色) × 8
```

---

#### `DOMParser.parse_funding_rate(symbol: str) -> FundingRate`

解析资金费率。

**参数:**
- `symbol`: 交易对

**返回:**
- `FundingRate` 对象

**实现原理:**
1. 定位标签：`text=资金费率 / 倒计时`
2. 获取相邻元素的文本内容
3. 解析格式：`"0.0236% / 01:01:00"`
4. 费率转换：百分比 → 小数
5. 倒计时转换：`HH:MM:SS` → 秒数
6. 计算下次结算时间戳

---

#### `DOMParser.parse_ticker(symbol: str) -> Ticker`

解析行情摘要。

**参数:**
- `symbol`: 交易对

**返回:**
- `Ticker` 对象

**实现原理:**
1. 遍历页面顶部信息栏的各个标签
2. 使用 `_get_text_after_label()` 方法提取各字段值
3. 处理数字格式 (K/M/B 后缀、逗号、百分号)

**页面元素定位:**
```
顶部信息栏:
├── 24h 涨跌: +2.48%
├── 指数价格: 92,469.90
├── 标记价格: 92,472.67
├── 24h 最高价: 93,526.09
├── 24h 最低价: 89,227.23
├── 24h 成交量: 1.087K
├── 24h 成交额: 100.547M
└── 合约持仓量: 147.588M
```

---

#### `DOMParser.parse_account() -> Account`

解析账户信息。

**返回:**
- `Account` 对象

**实现原理:**
1. 定位"账户总览"区域
2. 提取各字段：资金账户、交易账户、全仓可用、账户杠杆、保证金率、未实现盈亏、仓位价值、维持保证金
3. 处理数字格式

**页面元素定位:**
```
账户总览区域:
├── 资金账户: 10,000 USDT
├── 交易账户: 5,000 USDT
├── 全仓可用: 4,500 USDT
├── 账户杠杆: 25X
├── 保证金率: 15%
├── 未实现盈亏: +120.5 USDT
├── 仓位价值: 25,000 USDT
└── 维持保证金: 250 USDT
```

---

#### `DOMParser.parse_positions(symbol: Optional[str] = None) -> list[Position]`

解析持仓列表。

**参数:**
- `symbol`: 可选，筛选指定交易对

**返回:**
- `Position` 对象列表

**实现原理:**
1. 点击"当前持仓"标签切换到持仓页
2. 检查是否有"暂无数据"提示
3. 定位持仓表格，遍历每一行
4. 解析各列数据：合约名称、仓位模式、仓位价值、开仓均价、标记价、强平价、保证金数量、保证金率、未实现盈亏、已实现盈亏

**页面元素定位:**
```
持仓表格列:
| 合约名称 | 仓位模式 | 仓位价值 | 开仓均价 | 标记价 | 预估强平价 | 
| 保证金数量 | 保证金率 | 止盈止损 | 未实现盈亏 | 已实现盈亏 | ADL | 反手 | 平仓 |
```

---

#### `DOMParser.parse_open_orders(symbol: Optional[str] = None, order_type: Optional[str] = None) -> list[Order]`

解析当前委托。

**参数:**
- `symbol`: 可选，筛选交易对
- `order_type`: 可选，`"limit"` / `"tp_sl"` / `"plan"`

**返回:**
- `Order` 对象列表

**实现原理:**
1. 点击"当前委托"标签
2. 切换委托类型 (限价委托/止盈止损/计划委托)
3. 检查是否有"暂无数据"提示
4. 遍历委托表格行
5. 解析各列：合约名称、仓位模式、已成交数量、数量、创建时间、委托价格、订单ID

**页面元素定位:**
```
委托表格列:
| 合约名称 | 仓位模式 | 已成交数量 | 数量 | 创建时间 | 委托价格 | 订单 ID | 撤单 |
```

---

### 4.3 页面操作 (_internal/actions.py)

#### `PageActions.place_order(...) -> dict`

执行下单操作。

**参数:**
- `symbol`: 交易对
- `side`: "buy" / "sell"
- `order_type`: "market" / "limit" / "plan"
- `amount`: 数量 (USDT)
- `price`: 限价单价格 (可选)
- `leverage`: 杠杆倍数 (可选)
- `margin_mode`: "cross" / "isolated" (可选)
- `reduce_only`: 是否只减仓 (可选)
- `tp_price`: 止盈价 (可选)
- `sl_price`: 止损价 (可选)

**返回:**
- 订单信息 dict

**实现原理:**
1. 切换到"开仓"标签页
2. 设置杠杆 (点击杠杆按钮，调整滑块)
3. 设置保证金模式 (全仓/逐仓)
4. 选择订单类型标签 (市价/限价/计划)
5. 输入价格 (限价单)
6. 输入数量
7. 勾选并设置止盈止损 (可选)
8. 点击"买入/开多"或"卖出/开空"按钮
9. 等待订单提交
10. 从委托列表获取新订单 ID

**页面元素定位:**
```
下单区域:
├── 标签: 开仓 | 平仓
├── 模式: 全仓 | 逐仓
├── 杠杆: 25X ▼
├── 订单类型: 市价 | 限价 | 计划
├── 价格输入框: placeholder="请输入价格"
├── 数量输入框: placeholder="请输入数量"
├── 止盈止损: □ 勾选框
└── 按钮: 买入/开多 | 卖出/开空
```

---

#### `PageActions.cancel_order(order_id: str) -> bool`

撤销指定订单。

**参数:**
- `order_id`: 订单 ID

**返回:**
- 是否成功

**实现原理:**
1. 切换到"当前委托"标签
2. 在表格中查找包含订单 ID 的行
3. 点击该行的"撤单"按钮
4. 确认撤单弹窗 (如有)

---

#### `PageActions.cancel_all_orders(symbol: Optional[str] = None) -> int`

撤销所有订单。

**参数:**
- `symbol`: 可选，只撤销指定交易对

**返回:**
- 撤销的订单数量

**实现原理:**
1. 切换到"当前委托"标签
2. 循环点击所有"撤单"按钮
3. 每次点击后确认弹窗
4. 统计撤销数量

---

#### `PageActions.close_position(...) -> dict`

平仓。

**参数:**
- `symbol`: 交易对
- `side`: 要平的方向 (可选，不传则全平)
- `amount`: 平仓数量 (可选，不传则全平该方向)
- `order_type`: "market" / "limit"
- `price`: 限价平仓价格 (可选)

**返回:**
- 平仓订单信息

**实现原理:**
1. 切换到"当前持仓"标签
2. 在表格中找到对应交易对和方向的行
3. 点击该行的"平仓"按钮
4. 在弹窗中设置平仓数量 (如需部分平仓)
5. 确认平仓

---

### 4.4 事件轮询 (_internal/poller.py)

#### `EventPoller.on_fill(callback: Callable[[dict, float], Any]) -> None`

注册成交回调。

**参数:**
- `callback`: 回调函数，签名 `def handler(order: dict, fill_amount: float)`

---

#### `EventPoller.on_order(callback: Callable[[dict], Any]) -> None`

注册订单状态更新回调。

**参数:**
- `callback`: 回调函数，签名 `def handler(order: dict)`

---

#### `EventPoller.on_position(callback: Callable[[dict], Any]) -> None`

注册持仓变化回调。

**参数:**
- `callback`: 回调函数，签名 `def handler(position: dict)`

---

#### `EventPoller.start() -> None`

启动事件轮询。

**实现原理:**
1. 初始化订单和持仓快照
2. 启动后台协程，按 `poll_interval` 间隔循环执行：
   - `_check_orders()`: 检测订单变化
   - `_check_positions()`: 检测持仓变化
3. 变化检测逻辑：
   - 订单成交：`filled` 字段增加 → 触发 `on_fill`
   - 订单状态变化：`status` 变化或订单消失 → 触发 `on_order`
   - 持仓变化：`size` 变化或持仓消失 → 触发 `on_position`

---

#### `EventPoller.stop() -> None`

停止事件轮询。

---

## 5. 异常类定义

| 异常类 | 父类 | 说明 |
|--------|------|------|
| `AntarcticError` | `Exception` | SDK 基础异常 |
| `ConnectionError` | `AntarcticError` | 连接失败 |
| `AuthenticationError` | `AntarcticError` | 登录/认证失败 |
| `OrderError` | `AntarcticError` | 下单失败 |
| `InsufficientBalanceError` | `OrderError` | 余额不足 |
| `OrderNotFoundError` | `OrderError` | 订单不存在 |
| `PositionNotFoundError` | `AntarcticError` | 持仓不存在 |
| `TimeoutError` | `AntarcticError` | 操作超时 |
| `ElementNotFoundError` | `AntarcticError` | 页面元素未找到 |
| `ParseError` | `AntarcticError` | 数据解析错误 |

## 6. 页面元素定位策略

### 6.1 定位方法优先级

1. **role 定位** (最稳定): `role=tab[name*="当前持仓"]`
2. **text 定位**: `text=价格(USDT)`
3. **相对定位**: `locator('..').locator('xpath=following-sibling::*[1]')`
4. **placeholder**: `input[placeholder*="价格"]`
5. **CSS 选择器** (最后手段)

### 6.2 关键元素定位表

| 数据/操作 | 定位方式 |
|-----------|----------|
| 订单簿区域 | `text=价格(USDT)` 的祖先元素 |
| 订单簿行 | 订单簿区域内 `[cursor=pointer]` 元素 |
| 资金费率 | `text=资金费率 / 倒计时` 相邻元素 |
| 账户信息 | `text=账户总览` 下方面板 |
| 持仓标签 | `role=tab[name*="当前持仓"]` |
| 委托标签 | `role=tab[name*="当前委托"]` |
| 价格输入 | `input[placeholder*="价格"]` |
| 数量输入 | `input[placeholder*="数量"]` |
| 买入按钮 | `button:has-text("买入/开多")` |
| 卖出按钮 | `button:has-text("卖出/开空")` |

## 7. 同步/异步实现

SDK 采用**内部异步、外部同步**的方案：

### 7.1 同步 API (Antarctic)

```python
def get_orderbook(self, symbol: str, depth: int = 8) -> dict:
    self._ensure_connected()
    symbol = symbol or self._current_symbol
    self._navigate_to_symbol(symbol)
    # 使用 _run_async 将异步调用转为同步
    orderbook = self._run_async(self._parser.parse_orderbook(symbol, depth))
    return orderbook.to_dict()

def _run_async(self, coro) -> Any:
    """同步执行异步协程"""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    
    if loop and loop.is_running():
        # 已有运行中的事件循环，使用线程池
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(asyncio.run, coro)
            return future.result()
    else:
        # 直接运行
        return asyncio.run(coro)
```

### 7.2 异步 API (AsyncAntarctic)

```python
async def get_orderbook(self, symbol: str, depth: int = 8) -> dict:
    self._ensure_connected()
    symbol = symbol or self._current_symbol
    await self._navigate_to_symbol(symbol)
    orderbook = await self._parser.parse_orderbook(symbol, depth)
    return orderbook.to_dict()
```

## 8. 注意事项

### 8.1 登录流程

由于 Antarctic 使用钱包签名登录，无法完全自动化，首次使用需要：
1. 设置 `headless=False` 打开可见浏览器
2. 用户手动点击"连接钱包"
3. 在钱包插件中完成签名
4. SDK 检测到登录成功后继续执行

### 8.2 稳定性考虑

- **元素等待**: 所有 DOM 操作前都有适当的等待
- **错误重试**: 关键操作失败时可重试
- **快照对比**: 事件检测基于状态快照对比，避免重复触发

### 8.3 性能优化

- **延迟导入**: Playwright 在实际连接时才导入
- **Symbol 缓存**: 避免重复切换相同交易对
- **轮询间隔**: 可配置轮询频率，平衡实时性和性能

