# Bitfinex 套利策略引擎

本模块为 Bitfinex 项目提供跨交易所套利策略的核心功能。

## 目录结构

- `price_engine.py` - 价格数据管理器，负责从两个交易所获取价格数据
- `strategy_engine.py` - 策略计算引擎，提供技术指标和交易信号判断
- `__init__.py` - 包初始化文件

## 核心组件

### PriceFeedQueue

价格数据队列，用于缓存历史价格数据。提供以下功能：
- 固定长度的队列管理
- 自动移除过期数据
- 迭代器和索引访问

### PriceFeed

价格数据源管理器，管理两个交易所的价格数据流。主要功能：
- reference_adapter: 参考交易所（Binance）
- target_adapter: 目标交易所（Bitfinex）
- 并发获取两个交易所的实时价格数据
- 计算公允价格和价差
- 缓存历史价格数据供策略分析

### StrategyEngine

策略引擎类，封装所有策略相关的计算和决策逻辑。主要功能：
- 计算技术指标（移动平均、布林带）
- 检测价格交叉信号
- 判断开仓/平仓条件
- 支持双轨策略（开仓轨和平仓轨）

## 使用示例

```python
from engine import PriceFeed, StrategyEngine
from sdk.bitfinex import BitfinexAdapter
from sdk.binance import BinanceAdapter
import asyncio

async def main():
    # 初始化适配器
    binance = BinanceAdapter()
    bitfinex = BitfinexAdapter()
    
    # 创建价格数据源管理器
    price_feed = PriceFeed(
        reference_adapter=binance,  # Binance作为参考
        target_adapter=bitfinex,     # Bitfinex作为目标
        asset="BTC",
        buffer_size=50  # 缓存50个价格点
    )
    
    # 创建策略引擎
    strategy = StrategyEngine(
        asset="BTC",
        lookback_length=20,
        signal_length=10,
        mult=2.0,
        max_spread_percent=0.01,  # 1%
        mult_close=1.5
    )
    
    # 连接到交易所
    await binance.subscribe("BTC")
    await bitfinex.subscribe("BTC")
    
    # 更新价格数据
    await price_feed.update_price(datetime.now())
    
    # 获取状态
    status = price_feed.get_status()
    print(f"数据准备状态: {status['ready']}")
    
    # 处理策略信号
    if price_feed.ready():
        indicators = strategy.process_signals(
            reference=price_feed.reference,
            target=price_feed.target,
            name="test",
            ts=datetime.now()
        )
        print(f"技术指标: {indicators}")
    
    # 关闭连接
    await binance.close()
    await bitfinex.close()

asyncio.run(main())
```

## 运行测试

### 价格引擎测试
```bash
cd tests
python test_price_feed.py
```

### 策略引擎测试
```bash
cd tests
python test_strategy_engine.py
```

## API 参考

### PriceFeed 属性

| 属性 | 描述 |
|-----|-----|
| reference | 参考交易所的公允价格数组 |
| target | 目标交易所的公允价格数组 |
| reference_bid | 参考交易所的买一价数组 |
| target_bid | 目标交易所的买一价数组 |
| reference_ask | 参考交易所的卖一价数组 |
| target_ask | 目标交易所的卖一价数组 |
| reference_spread | 参考交易所的价差数组 |
| target_spread | 目标交易所的价差数组 |

### PriceFeed 方法

| 方法 | 描述 |
|-----|-----|
| update_price(dt) | 更新价格数据 |
| ready() | 检查数据是否准备好进行策略计算 |
| get_status() | 获取价格数据源状态信息 |
| symbol(exchange) | 获取交易所对应的交易对符号 |

### StrategyEngine 方法

| 方法 | 描述 |
|-----|-----|
| process_signals(reference, target, name, ts) | 处理信号计算 |
| should_enter_long(ind_ask, ind_bid, spread, ask_prices, reference_prices) | 判断是否应该开多仓 |
| should_exit_long(ind_ask, ind_bid) | 判断是否应该平多仓 |
| should_enter_short(ind_ask, ind_bid, spread, bid_prices, reference_prices) | 判断是否应该开空仓 |
| should_exit_short(ind_ask, ind_bid) | 判断是否应该平空仓 |

### 策略指标函数

| 函数 | 描述 |
|-----|-----|
| compute_indicators(reference, target, lookback_length, signal_length, mult) | 计算技术指标 |
| compute_crossover(signal, line) | 计算交叉信号 |
| driven_by_reference(target_prices, reference_prices, upper, lower, signal_length) | 判断价格变动是否由参考价格驱动 |

## 注意事项

1. 价格数据需要两个交易所都有有效数据才会被处理，确保数据对齐
2. 价差计算基于公允价格（ask和bid的中间价）
3. 实际套利策略需要考虑交易费用和滑点
4. 策略引擎不包含InfluxDB写入，由调用方决定如何存储数据
5. 使用`set_logger()`方法设置日志记录器，否则不会记录日志