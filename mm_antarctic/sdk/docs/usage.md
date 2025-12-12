# Antarctic Exchange SDK

基于 Playwright 浏览器自动化的 Antarctic Exchange 做市 SDK。

## 特性

- **统一入口**: 类似 ccxt/okx 风格的简洁 API 设计
- **完整功能**: 订单簿、资金费率、持仓、委托、下单、撤单
- **事件驱动**: 支持订单成交、持仓变化等事件回调
- **同步/异步**: 同时提供同步和异步两种 API

## 安装依赖

```bash
pip install playwright
playwright install chromium
```

## 快速开始

```python
from mm_antarctic.sdk import Antarctic

# 初始化 (首次使用建议 headless=False 以便手动登录)
ax = Antarctic(headless=False)
ax.connect()

# 获取市场数据
orderbook = ax.get_orderbook("BTCUSDT")
print(f"最优买价: {orderbook['bids'][0]['price']}")
print(f"最优卖价: {orderbook['asks'][0]['price']}")

# 获取资金费率
funding = ax.get_funding_rate("BTCUSDT")
print(f"资金费率: {funding['rate']*100:.4f}%")
print(f"倒计时: {funding['countdown']}秒")

# 获取账户信息
account = ax.get_account()
print(f"可用保证金: {account['available_margin']}")

# 关闭连接
ax.close()
```

## API 参考

### 连接管理

#### `Antarctic(headless=True)`

初始化 SDK。

- `headless`: 是否无头模式运行浏览器，调试时设为 `False`

#### `connect(timeout=120)`

连接交易所。首次连接需要用户在浏览器中手动完成钱包登录。

- `timeout`: 等待登录完成的超时时间（秒）

#### `close()`

关闭连接，释放浏览器资源。

#### `connected` (属性)

返回是否已连接。

---

### 市场数据

#### `get_orderbook(symbol, depth=8)`

获取订单簿。

```python
orderbook = ax.get_orderbook("BTCUSDT", depth=5)
# 返回:
# {
#     "symbol": "BTCUSDT",
#     "timestamp": 1702345678000,
#     "asks": [{"price": 92500.0, "amount": 89630.0, "total": 343750.0}, ...],
#     "bids": [{"price": 92480.0, "amount": 307910.0, "total": 307910.0}, ...]
# }
```

#### `get_funding_rate(symbol)`

获取资金费率。

```python
funding = ax.get_funding_rate("BTCUSDT")
# 返回:
# {
#     "symbol": "BTCUSDT",
#     "rate": 0.000236,           # 0.0236%
#     "countdown": 3660,          # 距结算秒数
#     "next_funding_time": 1702348800000
# }
```

#### `get_ticker(symbol)`

获取行情摘要。

```python
ticker = ax.get_ticker("BTCUSDT")
# 返回:
# {
#     "symbol": "BTCUSDT",
#     "last": 92481.94,
#     "index_price": 92469.90,
#     "mark_price": 92472.67,
#     "change_24h": 0.0248,
#     "high_24h": 93526.09,
#     "low_24h": 89227.23,
#     "volume_24h": 1087.0,
#     "turnover_24h": 100547000.0,
#     "open_interest": 147588000.0
# }
```

---

### 账户信息

#### `get_account()`

获取账户信息。

```python
account = ax.get_account()
# 返回:
# {
#     "fund_balance": 10000.0,       # 资金账户余额
#     "trade_balance": 5000.0,       # 交易账户余额
#     "available_margin": 4500.0,    # 全仓可用保证金
#     "leverage": 25.0,              # 账户杠杆
#     "margin_ratio": 0.15,          # 保证金率
#     "unrealized_pnl": 120.5,       # 未实现盈亏
#     "position_value": 25000.0,     # 仓位价值
#     "maintenance_margin": 250.0    # 维持保证金
# }
```

#### `get_positions(symbol=None)`

获取持仓列表。

```python
positions = ax.get_positions()
# 返回:
# [
#     {
#         "symbol": "BTCUSDT",
#         "side": "long",
#         "mode": "cross",
#         "size": 25000.0,
#         "entry_price": 92000.0,
#         "mark_price": 92472.67,
#         "liq_price": 85000.0,
#         "margin": 1000.0,
#         "margin_ratio": 0.04,
#         "unrealized_pnl": 127.5,
#         "realized_pnl": 50.0,
#         "tp_price": None,
#         "sl_price": None
#     }
# ]
```

#### `get_open_orders(symbol=None, order_type=None)`

获取当前委托。

- `order_type`: `"limit"` / `"tp_sl"` / `"plan"`

```python
orders = ax.get_open_orders()
# 返回:
# [
#     {
#         "id": "123456789",
#         "symbol": "BTCUSDT",
#         "side": "buy",
#         "type": "limit",
#         "price": 90000.0,
#         "amount": 100.0,
#         "filled": 0.0,
#         "status": "open",
#         "mode": "cross",
#         "created_at": 1702345678000
#     }
# ]
```

---

### 交易操作

#### `place_order(...)`

下单。

```python
order = ax.place_order(
    symbol="BTCUSDT",
    side="buy",              # "buy" / "sell"
    type="limit",            # "market" / "limit" / "plan"
    amount=100,              # 数量 (USDT)
    price=90000,             # 限价单价格
    leverage=25,             # 杠杆 (可选)
    margin_mode="cross",     # "cross" / "isolated" (可选)
    tp_price=95000,          # 止盈价 (可选)
    sl_price=88000,          # 止损价 (可选)
)
print(f"订单 ID: {order['id']}")
```

#### `cancel_order(order_id)`

撤单。

```python
success = ax.cancel_order("123456789")
```

#### `cancel_all_orders(symbol=None)`

撤销所有订单。

```python
count = ax.cancel_all_orders()
print(f"撤销了 {count} 个订单")
```

#### `close_position(...)`

平仓。

```python
order = ax.close_position(
    symbol="BTCUSDT",
    side="long",             # 不传则全平
    amount=None,             # 不传则全平该方向
    type="market",           # "market" / "limit"
)
```

---

### 事件订阅

#### `on(event, callback)`

订阅事件。

- `event`: `"fill"` / `"order"` / `"position"`

```python
def on_fill(order, fill_amount):
    print(f"成交: {order['id']}, 数量: {fill_amount}")

def on_order(order):
    print(f"订单更新: {order['id']}, 状态: {order['status']}")

def on_position(position):
    print(f"持仓变化: {position['symbol']}, 数量: {position['size']}")

ax.on("fill", on_fill)
ax.on("order", on_order)
ax.on("position", on_position)
```

#### `start_event_loop(poll_interval=0.5, blocking=True)`

启动事件监听。

- `poll_interval`: 轮询间隔（秒）
- `blocking`: 是否阻塞当前线程

```python
ax.start_event_loop(blocking=True)  # Ctrl+C 退出
```

#### `stop_event_loop()`

停止事件监听。

---

## 异步 API

SDK 同时提供异步版本 `AsyncAntarctic`：

```python
import asyncio
from mm_antarctic.sdk import AsyncAntarctic

async def main():
    ax = AsyncAntarctic(headless=False)
    await ax.connect()

    orderbook = await ax.get_orderbook("BTCUSDT")
    print(orderbook)

    await ax.close()

asyncio.run(main())
```

---

## 异常处理

```python
from mm_antarctic.sdk import (
    Antarctic,
    AntarcticError,
    ConnectionError,
    OrderError,
    InsufficientBalanceError,
    OrderNotFoundError,
)

ax = Antarctic()

try:
    ax.connect()
except ConnectionError as e:
    print(f"连接失败: {e}")

try:
    order = ax.place_order(...)
except InsufficientBalanceError:
    print("余额不足")
except OrderError as e:
    print(f"下单失败: {e}")
```

---

## 做市示例

```python
from mm_antarctic.sdk import Antarctic

ax = Antarctic(headless=False)
ax.connect()

# 做市参数
SYMBOL = "BTCUSDT"
SPREAD = 0.001  # 价差 0.1%
ORDER_SIZE = 100  # USDT

def on_fill(order, fill_amount):
    """成交回调 - 对冲或重新挂单"""
    print(f"成交: {order['side']} {fill_amount}")
    # 实现你的做市逻辑...

ax.on("fill", on_fill)

# 获取中间价
ticker = ax.get_ticker(SYMBOL)
mid_price = ticker["last"]

# 挂买卖单
bid_price = mid_price * (1 - SPREAD / 2)
ask_price = mid_price * (1 + SPREAD / 2)

ax.place_order(symbol=SYMBOL, side="buy", type="limit", 
               amount=ORDER_SIZE, price=bid_price)
ax.place_order(symbol=SYMBOL, side="sell", type="limit",
               amount=ORDER_SIZE, price=ask_price)

# 启动事件循环
ax.start_event_loop()
```

---

## 注意事项

1. **登录**: 首次使用需要手动在浏览器中完成钱包登录
2. **网络**: 确保网络能够访问 Antarctic Exchange
3. **稳定性**: 浏览器自动化可能因页面更新而失效，需要适时维护
4. **风险**: 做市有风险，请充分测试后再用于实盘

