# 缠论策略 (Interweaving Theory Strategy)

基于缠中说禅108课的完整缠论理论体系Python实现。该策略实现了缠论的核心概念，包括分型、笔、线段、中枢、背驰理论以及三类买卖点系统。

## 理论基础

缠论是一套完整的市场分析理论体系，具有以下核心特征：

- **数学严谨性**：所有概念都有精确的数学定义
- **逻辑完备性**：理论体系内部无矛盾，具有完整的逻辑结构
- **实用性强**：理论直接指导实战操作，具有可操作性
- **适用性广**：适用于不同市场和不同时间周期

## 核心组件

### 1. 分型分析器 (FractalAnalyzer)
- **顶分型**：第二K线高点是相邻三K线高点中最高的，而低点也是相邻三K线低点中最高的
- **底分型**：第二K线低点是相邻三K线低点中最低的，而高点也是相邻三K线高点中最低的
- **笔的构建**：连接相邻顶底分型的直线段

### 2. 线段分析器 (SegmentAnalyzer)
- **线段定义**：至少由三笔组成的价格结构，具有明确的方向性
- **线段破坏**：满足特定条件时线段被破坏
- **线段关系**：分析线段间的重叠和连接关系

### 3. 中枢分析器 (CenterAnalyzer)
- **中枢定义**：某级别走势类型中，被至少三个连续次级别走势类型所重叠的部分
- **中枢类型**：盘整中枢、趋势中枢、扩展中枢
- **趋势识别**：基于中枢识别上涨、下跌、盘整趋势

### 4. 背驰分析器 (DivergenceAnalyzer)
- **趋势背驰**：发生在明确趋势中的背驰
- **盘整背驰**：在盘整中利用类似背驰的判断方法
- **MACD背驰**：基于MACD指标的背驰识别
- **趋势力度**：基于均线围成的面积计算趋势强度

### 5. 信号生成器 (SignalGenerator)
- **第一类买卖点**：趋势转折后的第一个买卖点，对应背驰点
- **第二类买卖点**：第一类买卖点后的第一次次级别回抽/反弹
- **第三类买卖点**：中枢破坏确认点

## 安装依赖

```bash
pip install pandas numpy talib matplotlib plotly yfinance
```

注意：TA-Lib需要单独安装，具体方法请参考官方文档。

## 快速开始

### 基本使用

```python
import pandas as pd
from interweaving_theory import InterweavingStrategy, StrategyConfig

# 加载数据
df = pd.read_csv('your_data.csv')  # 需要包含 time, open, high, low, close, volume 列

# 初始化策略
strategy = InterweavingStrategy()

# 执行分析
result = strategy.analyze(df)

# 获取交易决策
decision = strategy.get_trading_decision(df)
print(f"交易决策: {decision['action']}")
print(f"原因: {decision['reason']}")
print(f"置信度: {decision['confidence']}")
```

### 自定义配置

```python
config = StrategyConfig(
    min_signal_confidence=0.7,      # 最小信号置信度
    default_stop_loss_pct=0.02,     # 默认止损百分比
    default_take_profit_pct=0.05,   # 默认止盈百分比
    macd_fast=12,                   # MACD快线周期
    macd_slow=26,                   # MACD慢线周期
    macd_signal=9                   # MACD信号线周期
)

strategy = InterweavingStrategy(config)
```

### 回测示例

```python
# 执行回测
backtest_result = strategy.backtest(df, initial_capital=100000.0)

print(f"总交易次数: {backtest_result['total_trades']}")
print(f"总收益率: {backtest_result['total_return']:.2%}")
print(f"最大回撤: {backtest_result['max_drawdown']:.2%}")
print(f"胜率: {backtest_result['winning_trades']/backtest_result['total_trades']:.2%}")
```

## 数据格式要求

输入数据需要是pandas DataFrame格式，包含以下列：

- `time`: 时间戳 (datetime类型)
- `open`: 开盘价
- `high`: 最高价
- `low`: 最低价
- `close`: 收盘价
- `volume`: 成交量 (可选)

## 信号类型说明

### 买入信号 (BUY)
- **第一类买点**: 下跌趋势背驰后的买点，最安全的买点
- **第二类买点**: 第一类买点后的回调低点
- **第三类买点**: 向上突破中枢并回抽确认的买点

### 卖出信号 (SELL)
- **第一类卖点**: 上涨趋势背驰后的卖点，最安全的卖点
- **第二类卖点**: 第一类卖点后的反弹高点
- **第三类卖点**: 向下突破中枢并回抽确认的卖点

## 风险管理

策略内置了完整的风险管理机制：

- **止损设置**: 基于技术位自动设置止损价格
- **止盈设置**: 基于风险收益比设置止盈价格
- **信号过滤**: 根据置信度过滤低质量信号
- **风险评估**: 评估每个信号的风险级别

## 策略优势

1. **理论基础扎实**: 基于完整的缠论理论体系
2. **信号质量高**: 三类买卖点100%安全保证
3. **风险可控**: 完善的止损止盈机制
4. **适用性广**: 适用于股票、期货、外汇等市场
5. **可扩展性**: 模块化设计，便于定制和优化

## 注意事项

1. **数据质量**: 确保输入数据的准确性和完整性
2. **参数调优**: 根据不同品种和时间周期调整参数
3. **风险控制**: 严格遵守资金管理原则
4. **市场环境**: 理论在价格充分有效市场中最有效

## 完整示例

查看 `example.py` 文件获取完整的使用示例，包括：

- 实时数据下载和分析
- 多股票批量分析
- 回测功能演示
- 结果可视化

## 技术支持

如有问题或建议，请查看：
1. 代码注释和文档字符串
2. 缠论108课原文
3. 示例代码中的具体实现

## 免责声明

本策略仅供学习和研究使用，不构成投资建议。投资有风险，入市需谨慎。使用者应根据自身情况谨慎决策，并承担相应风险。