# 回测模块使用文档

## Backtester - 回测引擎

### 功能概述

Backtester 提供完整的历史数据回测功能：
- 交易执行模拟（买入/卖出）
- 手续费和滑点计算
- 性能指标计算
- 交易记录管理
- 净值曲线生成

### 快速开始

```python
from sector_etf_rotation_strategy import Backtester

# 创建回测器（基于StrategyRunner）
backtester = Backtester(
    strategy_runner=runner,
    initial_capital=100000.0,  # 初始资金10万
    commission=0.0003,         # 万三手续费
    slippage=0.0001            # 万一滑点
)

# 执行回测
result = backtester.run_backtest(
    start_date='20240901',
    end_date='20240930',
    verbose=True
)

# 显示性能指标
backtester.display_metrics()
```

### 参数说明

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `strategy_runner` | 必需 | 策略执行器实例 |
| `initial_capital` | 100000.0 | 初始资金（元） |
| `commission` | 0.0003 | 手续费率（单边，万三） |
| `slippage` | 0.0001 | 滑点率（万一） |

### 执行回测

```python
# 执行回测
result = backtester.run_backtest(
    start_date='20200101',  # 开始日期
    end_date='20250930',    # 结束日期
    verbose=True            # 显示进度
)
```

回测过程输出：
```
================================================================================
开始回测: 20200101 - 20250930
初始资金: 100,000.00
================================================================================

进度: 50/1432 (3.5%) - 20200305
进度: 100/1432 (7.0%) - 20200520
...

================================================================================
回测完成
================================================================================
```

### 回测结果

```python
# 返回结果包含：
{
    # 性能指标
    'start_date': '20200101',
    'end_date': '20250930',
    'initial_capital': 100000.0,
    'final_equity': 1016200.0,
    'total_return': 9.162,              # 总收益率
    'total_return_pct': 916.2,          # 总收益率%
    'annual_return': 0.5139,            # 年化收益率
    'annual_return_pct': 51.39,         # 年化收益率%
    'max_drawdown': -0.28,              # 最大回撤
    'max_drawdown_pct': -28.0,          # 最大回撤%
    'sharpe_ratio': 1.46,               # 夏普比率
    'total_trades': 45,                 # 总交易次数
    'win_rate': 0.68,                   # 胜率
    'win_rate_pct': 68.0,               # 胜率%
    'avg_profit': 2340.5,               # 平均盈亏（元）
    'avg_profit_pct': 2.34,             # 平均盈亏%
    'total_days': 1432,                 # 总天数
    'years': 5.75,                      # 年数
    
    # 交易记录
    'trades': [...],                    # 交易列表
    
    # 净值曲线
    'equity_curve': pd.Series(...),     # 净值序列
    
    # 每日记录
    'daily_records': pd.DataFrame(...)  # 每日净值DataFrame
}
```

### 显示性能指标

```python
backtester.display_metrics()
```

输出示例：
```
================================================================================
回测性能指标
================================================================================

【基本信息】
  回测期间: 20200101 - 20250930
  回测天数: 1432 天 (5.75 年)
  初始资金: ¥100,000.00
  最终资产: ¥1,016,200.00

【收益指标】
  总收益率: 916.20%
  年化收益率: 51.39%
  最大回撤: -28.00%
  夏普比率: 1.46

【交易统计】
  总交易次数: 45
  胜率: 68.00%
  平均盈亏: ¥2,340.50 (2.34%)

================================================================================
```

### 导出结果

#### 1. 导出交易记录

```python
backtester.export_trades('trades.csv')
```

CSV格式：
```csv
date,action,etf_code,etf_name,price,shares,value,commission,slippage,profit,profit_pct
20200305,BUY,159819.SZ,人工智能ETF,1.234,80900,99868.6,29.96,9.99,,,
20200520,SELL,159819.SZ,人工智能ETF,1.456,80900,117750.4,35.33,11.78,17805.49,17.83
...
```

#### 2. 导出每日净值

```python
backtester.export_daily_records('daily_records.csv')
```

CSV格式：
```csv
date,cash,position_value,total_equity,position,return_pct
20200101,100000.0,0.0,100000.0,,0.00
20200305,131.4,99868.6,100000.0,159819.SZ,0.00
...
```

#### 3. 导出性能指标

```python
backtester.export_metrics('metrics.json')
```

JSON格式：
```json
{
  "start_date": "20200101",
  "end_date": "20250930",
  "total_return_pct": 916.2,
  "annual_return_pct": 51.39,
  ...
}
```

### 完整示例

```python
from sector_etf_rotation_strategy import *

# 1. 初始化策略
loader = TushareLoader()
pool_manager = EtfPoolManager(loader, 'etf_pool.csv')
runner = StrategyRunner(
    etf_pool_manager=pool_manager,
    momentum_scorer=MomentumScorer(),
    rsrs_scorer=RsrsScorer(),
    data_loader=loader
)

# 2. 创建回测器
backtester = Backtester(
    strategy_runner=runner,
    initial_capital=100000.0
)

# 3. 执行回测
print("开始执行回测...")
result = backtester.run_backtest(
    start_date='20200101',
    end_date='20250930',
    verbose=True
)

# 4. 显示结果
print("\n" + "="*80)
backtester.display_metrics()

# 5. 导出结果
print("\n导出结果...")
backtester.export_trades('backtest_trades.csv')
backtester.export_daily_records('backtest_daily.csv')
backtester.export_metrics('backtest_metrics.json')

print("\n✅ 回测完成！")
```

## 性能指标详解

### 收益指标

#### 1. 总收益率
```
总收益率 = (最终资产 - 初始资金) / 初始资金
```
衡量策略的总体盈利能力。

#### 2. 年化收益率
```
年化收益率 = (1 + 总收益率)^(1/年数) - 1
```
标准化为每年的收益率，便于与其他策略比较。

#### 3. 最大回撤
```
最大回撤 = min((当前净值 - 历史最高净值) / 历史最高净值)
```
衡量策略的风险，表示从高点下跌的最大幅度。

#### 4. 夏普比率
```
夏普比率 = (策略收益率 - 无风险利率) / 收益率标准差 × √252
```
风险调整后的收益指标，越高越好。通常：
- < 1: 一般
- 1-2: 良好
- > 2: 优秀

### 交易指标

#### 1. 总交易次数
完整的买入-卖出循环次数（卖出次数）。

#### 2. 胜率
```
胜率 = 盈利交易次数 / 总交易次数
```

#### 3. 平均盈亏
```
平均盈亏 = Σ(单笔盈亏) / 总交易次数
```

#### 4. 盈亏比
```
盈亏比 = 平均盈利 / 平均亏损
```
理想情况下 > 2。

## 交易记录说明

### 买入记录字段

| 字段 | 说明 | 示例 |
|------|------|------|
| `date` | 交易日期 | '20200305' |
| `action` | 交易类型 | 'BUY' |
| `etf_code` | ETF代码 | '159819.SZ' |
| `etf_name` | ETF名称 | '人工智能ETF' |
| `price` | 买入价格 | 1.234 |
| `shares` | 买入份额 | 80900 |
| `value` | 交易金额 | 99868.6 |
| `commission` | 手续费 | 29.96 |
| `slippage` | 滑点成本 | 9.99 |
| `total_cost` | 总成本 | 99908.55 |

### 卖出记录字段

在买入字段基础上增加：

| 字段 | 说明 | 示例 |
|------|------|------|
| `net_proceeds` | 净收入 | 117703.29 |
| `cost` | 持仓成本 | 99908.55 |
| `profit` | 盈亏金额 | 17794.74 |
| `profit_pct` | 盈亏比例% | 17.81 |

## 回测注意事项

### 1. 数据质量

- 确保有足够的历史数据（建议>600天，用于RSRS计算）
- 注意ETF上市时间，新ETF会被跳过
- 检查数据连续性（停牌、节假日）

### 2. 幸存者偏差

当前默认ETF池可能存在幸存者偏差（都是存续的ETF）。

### 3. 交易成本

默认配置：
- 手续费：万三（0.0003）
- 滑点：万一（0.0001）

根据实际情况调整：
```python
backtester = Backtester(
    strategy_runner=runner,
    commission=0.0005,  # 调整为万五
    slippage=0.0002     # 调整为万二
)
```

### 4. 回测时间

长期回测（5年）可能需要较长时间（5-10分钟），建议：
- 先用短期测试（1个月）
- 确认无误后再进行长期回测
- 使用数据缓存加速

### 5. 参数敏感性

不同参数配置可能导致显著不同的结果，建议：
- 测试多组参数
- 关注稳健性而非最优收益
- 避免过度优化

## 参数敏感性测试

### 测试不同动量窗口

```python
momentum_windows = [10, 15, 20, 25, 30]
results = {}

for window in momentum_windows:
    print(f"\n测试动量窗口: {window}天")
    
    runner = StrategyRunner(
        etf_pool_manager=pool_manager,
        momentum_scorer=MomentumScorer(window_days=window),
        rsrs_scorer=RsrsScorer(),
        data_loader=loader
    )
    
    backtester = Backtester(runner)
    result = backtester.run_backtest('20200101', '20250930', verbose=False)
    
    results[window] = {
        'total_return': result['total_return_pct'],
        'sharpe': result['sharpe_ratio'],
        'max_dd': result['max_drawdown_pct']
    }

# 对比结果
import pandas as pd
df = pd.DataFrame(results).T
print("\n参数敏感性分析:")
print(df)
```

### 测试不同RSRS阈值

```python
rsrs_thresholds = [0.5, 0.6, 0.7, 0.8, 0.9]
results = {}

for threshold in rsrs_thresholds:
    print(f"\n测试RSRS阈值: {threshold}")
    
    runner = StrategyRunner(
        etf_pool_manager=pool_manager,
        momentum_scorer=MomentumScorer(),
        rsrs_scorer=RsrsScorer(threshold=threshold),
        data_loader=loader
    )
    
    backtester = Backtester(runner)
    result = backtester.run_backtest('20200101', '20250930', verbose=False)
    
    results[threshold] = {
        'total_return': result['total_return_pct'],
        'sharpe': result['sharpe_ratio'],
        'trades': result['total_trades']
    }

# 对比结果
df = pd.DataFrame(results).T
print("\nRSRS阈值敏感性:")
print(df)
```

## 常见问题

### Q1: 回测很慢怎么办？

优化方法：
1. 启用数据缓存
2. 缩短回测期间
3. 减少ETF数量
4. 使用多进程（高级）

### Q2: 回测结果与实盘差异大？

可能原因：
1. 交易成本设置不准确
2. 滑点估计偏低
3. 市场流动性问题
4. 执行延迟（实盘信号生成时间）

### Q3: 最大回撤如何控制？

策略层面：
1. 提高RSRS阈值（更保守）
2. 增加均线过滤窗口
3. 添加止损机制（需修改代码）

### Q4: 如何评估策略优劣？

综合考虑：
- 收益率（年化>20%）
- 夏普比率（>1）
- 最大回撤（<30%）
- 胜率（>50%）
- 交易频率（适中）

### Q5: 回测失败怎么办？

检查：
```python
try:
    result = backtester.run_backtest('20200101', '20250930')
except Exception as e:
    print(f"回测失败: {e}")
    import traceback
    traceback.print_exc()
```

常见错误：
- 网络问题
- 数据不足
- 日期格式错误
- Token过期

## 最佳实践

### 1. 完整的回测流程

```python
from sector_etf_rotation_strategy import *
import os

# 创建输出目录
os.makedirs('backtest_results', exist_ok=True)

# 初始化
loader = TushareLoader()
pool_manager = EtfPoolManager(loader, 'etf_pool.csv')
runner = StrategyRunner(
    etf_pool_manager=pool_manager,
    momentum_scorer=MomentumScorer(),
    rsrs_scorer=RsrsScorer(),
    data_loader=loader
)

# 执行回测
backtester = Backtester(runner, initial_capital=100000.0)
result = backtester.run_backtest('20200101', '20250930', verbose=True)

# 显示和保存结果
backtester.display_metrics()
backtester.export_trades('backtest_results/trades.csv')
backtester.export_daily_records('backtest_results/daily.csv')
backtester.export_metrics('backtest_results/metrics.json')

print("\n✅ 回测完成！结果已保存至 backtest_results/ 目录")
```

### 2. 对比不同基准

```python
benchmarks = ['IXIC', '000300.SH', 'SPX']
results = {}

for benchmark in benchmarks:
    print(f"\n测试基准: {benchmark}")
    
    runner = StrategyRunner(
        etf_pool_manager=pool_manager,
        momentum_scorer=MomentumScorer(),
        rsrs_scorer=RsrsScorer(),
        data_loader=loader,
        benchmark_code=benchmark
    )
    
    backtester = Backtester(runner)
    result = backtester.run_backtest('20200101', '20250930', verbose=False)
    results[benchmark] = result['total_return_pct']

print("\n不同基准对比:")
for bm, ret in results.items():
    print(f"  {bm}: {ret:.2f}%")
```

## 参考资料

- [策略模块文档](strategy.md) - 策略执行详解
- [可视化文档](visualization.md) - 回测结果可视化
- [PRD文档](PRD.md) - 策略原理和目标

