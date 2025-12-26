# Bitfinex Arbitrage 模拟交易代理

本目录包含 `bitfinex_arbi` 项目的模拟交易代理实现，用于在不使用真实资金的情况下测试和验证套利策略。

## 文件结构

```
agents/
├── __init__.py       # 模块初始化文件
├── sim_agent.py      # 模拟交易代理核心实现
├── example.py        # 使用示例
└── README.md         # 本文档
```

## 核心类：SimTradeAgent

`SimTradeAgent` 是模拟交易的核心类，提供了完整的模拟交易功能：

### 初始化参数

```python
agent = SimTradeAgent(
    lot_size=0.001,           # 最小交易单位
    init_capital=1000.,       # 初始资金
    slippage=0.5,             # 滑点
    qty_type="percent",       # 数量类型: "percent"/"fixed"/"cash"
    qty_value=0.5,            # 数量值
    logger=logger             # 日志记录器（可选）
)
```

### 数量类型说明

- **percent**: 使用余额的百分比进行交易（例如 `qty_value=0.5` 表示 50% 仓位）
- **fixed**: 固定数量交易（例如 `qty_value=0.01` 表示固定交易 0.01 个单位）
- **cash**: 固定金额交易（例如 `qty_value=100` 表示固定交易 $100）

### 主要方法

#### `update(ask, bid)`
更新未实现盈亏

```python
agent.update(ask_price, bid_price)
```

#### `entry(side, ask, bid)`
开仓操作

```python
# 开多仓
await agent.entry('long', ask_price, bid_price)

# 开空仓
await agent.entry('short', ask_price, bid_price)
```

#### `exit(side, ask, bid)`
平仓操作

```python
# 平多仓
await agent.exit('long', ask_price, bid_price)

# 平空仓
await agent.exit('short', ask_price, bid_price)
```

#### `equity()`
计算总权益

```python
total_equity = agent.equity()
```

#### `nav(side)`
计算净资产价值

```python
long_nav = agent.nav('long')
short_nav = agent.nav('short')
```

#### `get_summary()`
获取账户摘要信息

```python
summary = agent.get_summary()
# 返回字典包含:
# - initial_capital: 初始资金
# - balance: 当前余额
# - equity: 总权益
# - pnl: 总盈亏
# - pnl_percent: 盈亏百分比
# - position_long: 多仓数量
# - position_short: 空仓数量
# - entry_price_long: 多仓入场价
# - entry_price_short: 空仓入场价
# - upl_long: 多仓未实现盈亏
# - upl_short: 空仓未实现盈亏
# - upl_total: 总未实现盈亏
```

#### `print_summary()`
打印格式化的账户摘要

```python
agent.print_summary()
```

## 使用示例

### 1. 基础交易

```python
from agents.sim_agent import SimTradeAgent, QTY_TYPE_PERCENT

# 创建代理
agent = SimTradeAgent(
    lot_size=0.001,
    init_capital=1000.,
    slippage=0.5,
    qty_type=QTY_TYPE_PERCENT,
    qty_value=0.5
)

# 开多仓
await agent.entry('long', 45000.0, 44995.0)

# 更新价格
agent.update(45100.0, 45095.0)

# 平多仓
await agent.exit('long', 45000.0, 44995.0)

# 查看摘要
agent.print_summary()
```

### 2. 与策略引擎集成

```python
from engine.strategy_engine import StrategyEngine
from agents.sim_agent import SimTradeAgent

# 创建策略引擎
strategy = StrategyEngine(
    asset="BTC",
    lookback_length=60,
    signal_length=5,
    mult=1.0,
    max_spread_percent=0.005
)

# 创建模拟交易代理
agent = SimTradeAgent(
    lot_size=0.001,
    init_capital=1000.,
    slippage=0.5
)

# 在策略循环中使用
while True:
    # 获取价格
    ask, bid = get_market_prices()

    # 处理信号
    ind_ask = strategy.process_signals(reference_prices, ask_prices, "REF-ASK", ts)
    ind_bid = strategy.process_signals(reference_prices, bid_prices, "REF-BID", ts)

    # 判断交易信号
    if strategy.should_enter_long(ind_ask, ind_bid, spread, ask, reference_prices):
        await agent.entry('long', ask, bid)
        logger.info("开多仓")

    if strategy.should_exit_long(ind_ask, ind_bid):
        await agent.exit('long', ask, bid)
        logger.info("平多仓")

    if strategy.should_enter_short(ind_ask, ind_bid, spread, bid, reference_prices):
        await agent.entry('short', ask, bid)
        logger.info("开空仓")

    if strategy.should_exit_short(ind_ask, ind_bid):
        await agent.exit('short', ask, bid)
        logger.info("平空仓")

    # 更新未实现盈亏
    agent.update(ask, bid)

    await asyncio.sleep(interval)
```

### 3. 运行示例

```bash
# 运行完整示例
python agents/example.py
```

## 功能特性

1. **完整的仓位管理**
   - 支持多空双向交易
   - 自动平仓反向持仓
   - 保证金和未实现盈亏跟踪

2. **灵活的交易数量计算**
   - 支持百分比、固定数量、固定金额三种模式
   - 自动计算符合最小交易单位的数量

3. **滑点模拟**
   - 支持设置滑点参数
   - 买入时在 ask 价格上加滑点
   - 卖出时在 bid 价格上减滑点

4. **详细的日志输出**
   - 集成项目彩色日志系统
   - 盈亏显示不同颜色（绿色盈利/红色亏损）
   - 支持自定义日志记录器

5. **交易记录**
   - 记录每笔交易的详细信息
   - 支持扩展写入 InfluxDB 等时序数据库

6. **账户状态追踪**
   - 实时计算总权益
   - 跟踪已实现和未实现盈亏
   - 提供详细的账户摘要

## 与 OKXMM 项目的差异

本实现基于 `okxmm/src/agents/sim_agent.py`，主要差异：

1. **移除了 InfluxDB 依赖**
   - 原实现直接写入 InfluxDB
   - 本实现预留了接口，但没有默认实现
   - 可以根据需要扩展 `_write_to_influx` 方法

2. **适配 bitfinex_arbi 项目**
   - 使用项目的 `logger_config` 模块
   - 适配项目的日志输出格式
   - 优化了与策略引擎的集成

3. **增强的账户摘要**
   - 添加了 `print_summary()` 方法
   - 提供彩色格式化的账户信息
   - 更详细的盈亏统计

## 扩展开发

### 添加数据持久化

如果需要将交易数据持久化到 InfluxDB，可以修改 `_write_to_influx` 方法：

```python
async def _write_to_influx(self, data_point):
    """异步写入InfluxDB"""
    try:
        from ..utils.influx_client import get_influx_client
        client = await get_influx_client()
        await client.write_async(
            measurement=data_point["measurement"],
            fields=data_point["fields"],
            tags=data_point["tags"],
            timestamp=datetime.fromisoformat(data_point["time"].replace('Z', '+00:00'))
        )
    except Exception as e:
        self.logger.debug(f"InfluxDB写入失败: {e}")
```

### 添加其他功能

可以添加更多功能，如：
- 止损/止盈设置
- 仓位大小调整策略
- 风险管理功能
- 回测报告生成

## 注意事项

1. **最小交易单位**: 确保 `lot_size` 设置正确，避免数量为 0
2. **滑点设置**: 根据实际市场情况设置合理的滑点
3. **资金管理**: 使用 `qty_type="percent"` 时要谨慎设置 `qty_value`
4. **异步方法**: 所有交易相关方法都是异步的，需要使用 `await`

## 测试

```python
# 测试模拟交易代理
async def test_sim_agent():
    from logger_config import setup_logging
    from agents.sim_agent import SimTradeAgent

    logger = setup_logging()

    agent = SimTradeAgent(
        lot_size=0.001,
        init_capital=1000.,
        slippage=0.5,
        qty_type="percent",
        qty_value=0.5,
        logger=logger
    )

    # 进行一些交易...
    await agent.entry('long', 45000.0, 44995.0)
    await agent.exit('long', 45000.0, 44995.0)

    agent.print_summary()

# 运行测试
import asyncio
asyncio.run(test_sim_agent())
```

