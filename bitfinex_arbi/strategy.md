# Bitfinex统计套利策略

## 策略概述

通过高频且实时地监控Binance与Bitfinex两家交易所在BTCUSDT永续合约品种上的订单簿数据，统计两家交易所的价差，基于价差回归这一假设在Bitfinex上进行多空交易实现盈利，本质上是一种统计套利策略。

**核心优势**: Bitfinex的taker手续费率低至0%，为价差套利提供了足够的成本空间，使得微小的价差偏离也能产生盈利。

## 策略算法

### 1. 数据监控与价格发现

**双交易所数据源**:
- **参考交易所**: Binance - 作为价格基准，流动性高，价格发现机制成熟
- **套利交易所**: Bitfinex - 作为交易执行场所，零手续费优势

**实时数据获取**:
- 监控两家交易所的实时订单簿数据
- 提取best bid和best ask价格
- 计算公平价格: `fair_price = (bid + ask) / 2`
- 计算价差: `spread = binance_fair_price - bitfinex_price`

### 2. 技术指标体系

**移动平均线系统**:
```python
# 计算价差的移动平均
diff = binance_fair_price - bitfinex_price
ma = moving_average(diff, lookback_length)  # 长期均线，价差均值
signal = moving_average(diff, signal_length)  # 短期均线，交易信号
```

**布林通道构建**:
```python
# 标准差通道
deviation = standard_deviation(diff, lookback_length) * multiplier
upper_band = ma + deviation  # 上轨
lower_band = ma - deviation  # 下轨
```

**动态参数**:
- `lookback_length`: 历史回望期(默认60)，用于计算均值和标准差
- `signal_length`: 信号周期(默认5)，用于生成交易信号
- `multiplier`: 标准差倍数(默认1.0)，控制通道宽度

### 3. 交易信号逻辑

**三组价差分析系统**:
策略同时计算三组独立的价差指标：
- **FAIR价差**: `diff = binance_fair - bitfinex_fair` - 用于监控整体价差趋势
- **ASK价差**: `diff = binance_fair - bitfinex_ask` - 专门用于生成做多信号
- **BID价差**: `diff = binance_fair - bitfinex_bid` - 专门用于生成做空信号

**做多信号**:
```
条件: REFERENCE-ASK的signal_line 上穿 upper_band
含义: Bitfinex的ask价格相对Binance公平价格被低估
操作: 在Bitfinex以ask价格开多头仓位
逻辑: 当ask价格偏离过大时，预期其将向均值回归
```

**做空信号**:
```
条件: REFERENCE-BID的signal_line 下穿 lower_band
含义: Bitfinex的bid价格相对Binance公平价格被高估
操作: 在Bitfinex以bid价格开空头仓位
逻辑: 当bid价格偏离过大时，预期其将向均值回归
```

**完整的开平仓条件**:

**开多头**:
```
条件: ind_ask['cross_upper'] == CROSS_UP
额外限制:
1. 若同时ASK上穿上轨且BID下穿下轨，则不开仓（盘口异常）
2. spread[-1] > MAX_SPREAD_PERCENT 时不开仓（价差过大，MAX_SPREAD_PERCENT = 0.005% for BTC）
3. 价差变化必须由reference交易所驱动，否则不开仓
操作: 在Bitfinex开多头仓位
```

**开空头**:
```
条件: ind_bid['cross_lower'] == CROSS_DOWN
额外限制:
1. 若同时ASK上穿上轨且BID下穿下轨，则不开仓（盘口异常）
2. spread[-1] > MAX_SPREAD_PERCENT 时不开仓（价差过大）
3. 价差变化必须由reference交易所驱动，否则不开仓
操作: 在Bitfinex开空头仓位
```

**平多头**:
```
条件: ind_ask['cross_upper'] == CROSS_DOWN OR ind_bid['cross_upper'] == CROSS_DOWN
说明: ASK信号下穿上轨 或 BID信号下穿上轨时平多头
操作: 平掉所有多头仓位
```

**平空头**:
```
条件: ind_bid['cross_lower'] == CROSS_UP OR ind_ask['cross_lower'] == CROSS_UP
说明: BID信号上穿下轨 或 ASK信号上穿下轨时平空头
操作: 平掉所有空头仓位
```

**风险控制机制**:

**强制平仓条件**:
```
if spread[-1] < 0:
    # spread < 0表示数据已经不准确，强制平仓所有多头和空头
    for agent in agents:
        exit('long', ask[-1], bid[-1])
        exit('short', ask[-1], bid[-1])
```

**价差阈值控制**:
- **BTC**: MAX_SPREAD_PERCENT = 0.005% (价差超过约$2.15时停止交易)
- **ETH**: MAX_SPREAD_PERCENT = 0.025%
- **BNB**: MAX_SPREAD_PERCENT = 0.1%

### 5. 价格驱动验证机制（增强版）

策略包含增强版的价格驱动验证机制，通过监控Binance异常成交活动来确保交易决策的合理性：

**核心思路**:
- **成交量激增检测**: 监控Binance是否有反常的成交量激增
- **大单活动检测**: 检测是否有大额交易活动
- **成交方向策略验证**: 验证Binance的成交方向与策略交易方向是否一致

#### 5.1 成交量序列分析

**成交量序列获取**:
```python
def get_trades_volume_sequence(trades_window_seconds=60):
    """
    获取成交量序列
    
    Args:
        trades_window_seconds: 成交量统计时间窗口，默认60秒
        
    Returns:
        返回一个列表，包含每秒的成交量数据
        格式: [(timestamp1, volume1), (timestamp2, volume2), ...]
    """
    # 从 PriceFeed 的缓存中获取 trades 数据
    # 按时间戳分组，计算每秒的总成交量
    # 返回时间序列和对应的成交量
```

#### 5.2 成交方向统计

**交易方向统计**:
```python
def get_trades_direction_stats():
    """
    获取交易方向统计
    
    Returns:
        返回一个字典，包含买入和卖出统计
        格式: {'buy_volume': x, 'sell_volume': y, 'buy_count': a, 'sell_count': b}
    """
    # 从缓存中获取最近的 trades 数据
    # 分别统计买入和卖出的总量和笔数
```

#### 5.3 大单活动检测

**大单检测**:
```python
def get_large_trades_activity(large_order_threshold=1.0):
    """
    获取大单活动检测
    
    Args:
        large_order_threshold: 大单阈值，默认1.0 BTC
        
    Returns:
        返回布尔值，表示是否存在大单活动
        格式: True 或 False
    """
    # 遍历最近的 trades 数据
    # 检查是否存在单笔交易数量超过阈值
    # 发现大单即返回 True
```

#### 5.4 增强的价格驱动验证

**完整验证流程**:
```python
def driven_by_reference(target_prices, reference_prices, upper, lower, signal_length,
                      price_feed=None, strategy_signal=None,
                      volume_spike_multiplier=1.3, large_order_threshold=1.0, 
                      direction_multiplier=1.5):
    """
    判断价格变动是否由参考价格驱动（增强版）
    
    Args:
        target_prices: 目标价格数组
        reference_prices: 参考价格数组
        upper: 上轨数组
        lower: 下轨数组
        signal_length: 信号长度
        price_feed: 价格数据源管理器实例（可选）
        strategy_signal: 策略信号类型（'LONG' 或 'SHORT'）（可选）
        volume_spike_multiplier: 成交量激增倍数，默认1.3
        large_order_threshold: 大单阈值，默认1.0 BTC
        direction_multiplier: 方向对比倍数，默认1.5
        
    Returns:
        True 如果由参考价格驱动
    """
    # 1. 保留原有的价格变动检测逻辑
    # 2. 添加成交量激增检测
    volume_sequence = price_feed.get_trades_volume_sequence()
    if not volume_sequence:
        return False
    
    # 获取最近N秒的平均成交量
    avg_volume = sum(v for _, v in volume_sequence[-window_seconds:]) / min(window_seconds, len(volume_sequence))
    current_volume = volume_sequence[-1][1] if volume_sequence else 0
    
    # 检测成交量激增
    volume_spike = current_volume > avg_volume * volume_spike_multiplier
    
    # 3. 添加大单活动检测
    large_order_activity = price_feed.get_large_trades_activity(large_order_threshold)
    
    # 4. 添加成交方向一致性检查
    # 获取最近的交易方向统计
    direction_stats = price_feed.get_trades_direction_stats()
    
    if strategy_signal == 'LONG':
        # 做多信号时应有大量买入
        buy_sell_ratio = direction_stats.get('buy_volume', 0) / max(direction_stats.get('sell_volume', 1), 1)
        return buy_sell_ratio > direction_multiplier
    elif strategy_signal == 'SHORT':
        # 做空信号时应有大量卖出
        sell_buy_ratio = direction_stats.get('sell_volume', 0) / max(direction_stats.get('buy_volume', 1), 1)
        return sell_buy_ratio > direction_multiplier
```

#### 5.5 策略引擎参数扩展

**StrategyEngine 构造函数增强**:
```python
def __init__(self, asset, lookback_length, signal_length, 
             mult, max_spread_percent, mult_close=None,
             volume_spike_multiplier=1.3, large_order_threshold=1.0, 
             direction_multiplier=1.5):
    """
    初始化策略引擎（增强版）
    
    Args:
        asset: 交易资产
        lookback_length: 回看长度
        signal_length: 信号长度
        mult: 开仓布林带倍数
        max_spread_percent: 最大价差百分比
        mult_close: 平仓布林带倍数，为None时等于mult（向下兼容）
        volume_spike_multiplier: 成交量激增倍数，默认1.3
        large_order_threshold: 大单阈值，默认1.0 BTC
        direction_multiplier: 方向对比倍数，默认1.5
    """
```

**参数说明**:
- `volume_spike_multiplier`: 成交量激增倍数，默认1.3。当当前成交量超过平均成交量的1.3倍时，认为存在成交量激增。
- `large_order_threshold`: 大单阈值，默认1.0 BTC。当单笔交易数量超过此阈值时，认为存在大单活动。
- `direction_multiplier`: 方向对比倍数，默认1.5。当买入/卖出成交量比率超过此倍数时，认为方向一致。

**数据需求**:
1. **Binance逐笔成交数据**: 价格、成交量、方向
2. **成交量时间序列**: 用于计算基线和异常检测
3. **交易方向统计**: 用于验证方向一致性

**验证时机**: 在策略发出交易信号后执行，确保交易决策基于真实的价格驱动事件，而非技术性噪音。

### 6. 执行机制

**实时循环**:
```python
while True:
    await asyncio.sleep(interval)  # 1秒间隔
    ts = datetime.now(tz_cn)

    # 1. 更新价格数据
    await feed.update_price(ts)

    # 2. 检查数据完整性
    if not feed.ready():
        continue

    # 3. 计算技术指标
    reference = feed.reference  # Binance价格序列
    ask = feed.ask            # Bitfinex ask序列
    bid = feed.bid            # Bitfinex bid序列

    # 4. 生成三组交易信号
    ind_fair = process_signals(reference, fair, "REFERENCE-FAIR", ts)
    ind_ask = process_signals(reference, ask, "REFERENCE-ASK", ts)
    ind_bid = process_signals(reference, bid, "REFERENCE-BID", ts)

    # 5. 执行交易信号
    # 根据信号逻辑执行开仓和平仓操作
```

### 6. 性能指标监控

**价差统计**:
- 实时价差水平
- 价差的历史分布
- 价差的波动性特征

**交易表现**:
- 实际交易vs模拟交易对比
- 滑点分析
- 手续费影响

**风险指标**:
- 仓位暴露
- 最大回撤
- 夏普比率

## 策略优势

1. **成本优势**: Bitfinex零taker手续费，降低套利成本
2. **理论基础**: 基于价差回归的统计套利，具有较强的数学基础
3. **风险可控**: 多层风险控制机制，降低异常损失风险
4. **自动化执行**: 全自动实时监控和执行，避免人为情绪干扰

## 策略风险

1. **价差持续扩大风险**: 在极端市场条件下，价差可能持续扩大而不回归
2. **流动性风险**: 市场剧烈波动时，可能出现流动性不足
3. **技术风险**: 交易所API故障、网络延迟等技术问题
4. **手续费政策变化**: Bitfinex手续费政策调整可能影响策略收益

## 适用场景

- **正常市场环境**: 流动性充足，价格发现机制有效
- **价差波动适中**: 价差在一定范围内波动，具有回归特性
- **技术基础设施**: 稳定的网络连接和交易所API服务

## 部署要求

- **数据源**: Binance和Bitfinex的实时行情API
- **交易账户**: Bitfinex API账户配置
- **技术环境**: Python异步编程环境，稳定的网络连接
- **监控系统**: 实时监控价差和交易表现

