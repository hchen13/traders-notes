# 高级回测分析与可视化指南

## 概述

本文档详细介绍了ETF轮动策略回测系统中新增的高级分析与可视化功能。这些功能提供了专业级的回测评估，包括详细的性能指标、风险分析和交易统计。

---

## 新增模块

### 1. `analytics/metrics.py` - 性能指标计算

完整的金融指标计算引擎，包含30+个指标。

#### 主要类：`PerformanceMetrics`

**初始化**
```python
from analytics.metrics import PerformanceMetrics

pm = PerformanceMetrics(
    equity_curve=equity_series,      # 策略净值序列 (datetime index)
    benchmark_curve=benchmark_series, # 基准净值序列 (可选)
    risk_free_rate=0.03              # 无风险年化收益率
)
```

#### 核心指标

**收益类指标**
- `cagr()` - 年化复合增长率（%）
- `total_return()` - 总收益率（%）
- `annual_volatility()` - 年化波动率（%）
- `annual_downside_volatility()` - 年化下行波动率（%）

**风险指标**
- `max_drawdown()` - 最大回撤（%）
- `average_drawdown()` - 平均回撤（%）
- `drawdown_duration_stats()` - 回撤持续时间统计
- `value_at_risk(confidence=0.95)` - VaR 风险价值
- `expected_shortfall(confidence=0.95)` - ES 预期亏损（CVaR）
- `skewness()` - 偏度（衡量分布左右对称性）
- `kurtosis()` - 峰度（衡量尾部厚度）

**风险调整收益指标**
- `sharpe_ratio()` - 夏普比率（收益/风险）
- `sortino_ratio()` - 索提诺比率（关注下行风险）
- `calmar_ratio()` - 卡玛比率 (CAGR / |MaxDD|)
- `martin_ratio()` - 马丁比率 (CAGR / UlcerIndex)
- `omega_ratio()` - 奥美加比率（收益与亏损比）

**基准相关指标**
- `beta()` - 贝塔系数（市场敏感度）
- `alpha()` - 阿尔法（超额收益）
- `r_squared()` - R平方（拟合度）
- `tracking_error()` - 跟踪误差（主动风险）
- `information_ratio()` - 信息比率

**滚动指标**（窗口大小：252个交易日 ≈ 1年）
- `rolling_cagr(window=252)` - 滚动年化收益
- `rolling_volatility(window=252)` - 滚动波动率
- `rolling_sharpe_ratio(window=252)` - 滚动夏普比率
- `rolling_calmar_ratio(window=252)` - 滚动卡玛比率

#### 使用示例

```python
# 获取所有指标
metrics_dict = pm.get_all_metrics()

# 打印关键指标
print(f"CAGR: {metrics_dict['CAGR']*100:.2f}%")
print(f"Sharpe Ratio: {metrics_dict['Sharpe_Ratio']:.4f}")
print(f"Max Drawdown: {metrics_dict['Max_Drawdown']*100:.2f}%")

# 计算滚动指标
rolling_returns = pm.rolling_cagr(window=252)
rolling_returns.plot()
```

---

### 2. `analytics/trades.py` - 交易分析

FIFO买卖配对和交易级统计。

#### 主要类：`TradeAnalyzer`

**初始化**
```python
from analytics.trades import TradeAnalyzer

analyzer = TradeAnalyzer(trades_list)  # trades_list 包含 BUY/SELL 记录
```

#### 核心方法

**交易统计**
- `total_trades()` - 总交易对数（完整的买→卖对）
- `win_count()` - 盈利交易数
- `loss_count()` - 亏损交易数
- `win_rate()` - 胜率（盈利交易/总交易）
- `profit_factor()` - 利润因子 (总利润/总亏损)
- `expectancy()` - 期望值（平均单笔收益）
- `payoff_ratio()` - 盈亏比 (平均盈利/平均亏损)

**连续性统计**
- `max_consecutive_wins()` - 最大连续赢
- `max_consecutive_losses()` - 最大连续亏

**持仓时间分析**
- `average_hold_days()` - 平均持仓天数
- `median_hold_days()` - 中位持仓天数
- `max_hold_days()` / `min_hold_days()` - 持仓时间范围

**单笔交易**
- `best_trade()` - 最佳单笔交易记录
- `worst_trade()` - 最差单笔交易记录

**ETF维度分析**
- `etf_stats()` - 各ETF的胜率、总PnL、平均PnL等
- `etf_contribution()` - 各ETF的利润贡献度（%）

**分布分析**
- `profit_loss_distribution()` - PnL分布数据
- `profit_loss_pct_distribution()` - 收益率分布数据

#### 使用示例

```python
# 获取交易统计
stats = analyzer.get_all_stats()
print(f"总交易对: {int(stats['Total_Trades'])}")
print(f"胜率: {stats['Win_Rate']*100:.2f}%")
print(f"利润因子: {stats['Profit_Factor']:.4f}")

# ETF级分析
etf_stats = analyzer.etf_stats()
for etf_code, etf_data in etf_stats.items():
    print(f"{etf_code}: 胜率 {etf_data['win_rate']*100:.1f}%, 总PnL ¥{etf_data['total_pl']:.0f}")

# 利润贡献度
contribution = analyzer.etf_contribution()  # 百分比
```

---

## 可视化功能

### 1. 指标总览表 (`create_metrics_table`)

**包含内容**：
- 收益指标：CAGR、总收益、年化波动率
- 风险指标：最大回撤、平均回撤、下行波动率、VaR/ES
- 风险调整收益：Sharpe、Sortino、Calmar、Martin、Omega、Information Ratio
- 基准比较：Beta、Alpha、R²、跟踪误差
- 交易统计：总交易数、胜率、利润因子、盈亏比、期望值

**特点**：
- 专业的表格格式
- 分类展示所有关键指标
- 包含交易统计信息

### 2. 滚动指标时间序列 (`create_rolling_metrics`)

**包含内容**：
1. 滚动12个月年化收益率
2. 滚动12个月波动率
3. 滚动12个月Sharpe比率

**特点**：
- 展示策略在不同时期的表现变化
- 识别性能稳定性
- 检测市场环境变化的影响

### 3. 收益分布分析 (`create_returns_distribution`)

**四个子图**：
1. **直方图** - 日收益的频率分布
2. **核密度估计（KDE）** - 平滑的概率密度
3. **QQ图** - 对比正态分布（检视尾部风险）
4. **累积分布函数（CDF）** - 累积概率

**特点**：
- 识别收益分布的非正态特性
- 评估尾部风险
- 检测偏度和峰度

### 4. 交易PnL分析 (`create_trade_pnl_analysis`)

**四个子图**：
1. **单笔PnL直方图** - 展示交易收益分布
2. **PnL vs 持仓天数散点图** - 分析持仓时间与收益的关系
3. **ETF累计PnL柱状图** - 各ETF的总利润贡献
4. **统计卡片** - 最大连续赢/亏、最佳/最差交易、持仓时间统计

**特点**：
- 分析单笔交易质量
- 识别持仓时间的影响
- 评估不同ETF的贡献度

### 5. 月份与周几表现 (`create_monthly_performance_heatmap`)

**两个子图**：
1. **月份热力图** - 年份×月份的收益分布
2. **周几表现条形图** - 每周不同交易日的平均收益

**特点**：
- 识别季节性模式
- 发现周内效应
- 优化交易时机

### 6. 风险分解表 (`create_risk_decomposition`)

**包含内容**：
- **风险因子分解**
  - Beta（市场敏感度）
  - Alpha（超额收益）
  - R²（拟合度）
- **主动管理指标**
  - 信息比率
  - 跟踪误差
- **风险统计**
  - VaR (95%/99%)
  - ES (95%/99%)

**特点**：
- 理解策略的风险来源
- 评估主动管理能力
- 尾部风险评估

---

## 完整使用流程

### play.py 中的集成

```python
# 1. 计算详细的性能指标
performance_metrics_obj = PerformanceMetrics(
    equity_series, 
    benchmark_series, 
    risk_free_rate=0.03
)
performance_metrics_dict = performance_metrics_obj.get_all_metrics()

# 2. 计算交易统计
trade_analyzer = TradeAnalyzer(trades_for_analysis)
trade_stats_dict = trade_analyzer.get_all_stats()

# 3. 创建完整仪表盘
fig = dashboard.create_complete_dashboard(
    backtest_result=backtest_result,
    trades=trades_for_analysis,
    equity_curve=equity_series,
    benchmark_curve=benchmark_series,
    positions_by_day=portfolio.get_daily_positions(),
    risk_free_rate=0.03,
    performance_metrics=performance_metrics_dict,
    trade_stats=trade_stats_dict
)
fig.show()

# 4. 创建高级分析报告
advanced_report = dashboard.create_advanced_report(
    equity_curve=equity_series,
    benchmark_curve=benchmark_series,
    trades=trades_for_analysis,
    performance_metrics=performance_metrics_dict
)

# 5. 显示各个报告
advanced_report['metrics_table'].show()          # 指标表
advanced_report['rolling_metrics'].show()        # 滚动指标
advanced_report['returns_distribution'].show()   # 收益分布
advanced_report['trade_pnl'].show()              # PnL分析
advanced_report['monthly_performance'].show()    # 月份表现
advanced_report['risk_decomposition'].show()     # 风险分解
```

---

## 指标解释

### Sharpe Ratio
- **定义**：(年化收益 - 无风险率) / 年化波动率
- **含义**：每承担1单位风险获得的超额收益
- **评价**：>1优秀，>2非常优秀，<0较差

### Sortino Ratio
- **定义**：(年化收益 - 无风险率) / 年化下行波动率
- **含义**：只关注下行风险的收益-风险比
- **评价**：比Sharpe比率更重视下行保护

### Calmar Ratio
- **定义**：CAGR / |最大回撤|
- **含义**：年化收益与最大回撤的比值
- **评价**：>1较好，>0.5可接受

### Information Ratio
- **定义**：主动收益年化 / 主动风险
- **含义**：相对基准的超额收益与主动风险的比值
- **评价**：>0.5优秀，>0.3良好

### Beta & Alpha
- **Beta**：策略与市场波动的相关性
  - Beta=1：与市场同步
  - Beta>1：高于市场波动
  - Beta<1：低于市场波动
- **Alpha**：相对基准的超额收益
  - Alpha>0：跑赢基准
  - Alpha<0：跑输基准

### VaR & ES
- **VaR (95%)**：最坏情况下，95%的日子亏损不超过该值
- **ES (Expected Shortfall)**：VaR以下的平均亏损，更保守

### Profit Factor
- **定义**：总利润 / 总亏损
- **评价**：>2非常好，1.5-2良好，1-1.5可接受，<1亏损

---

## 参数配置

### 风险无风险率
默认值：**3%**（可在 `play.py` 中修改）
```python
performance_metrics_obj = PerformanceMetrics(
    equity_series, 
    benchmark_series, 
    risk_free_rate=0.03  # 修改这里
)
```

### 滚动窗口
默认：**252个交易日**（约1年）
```python
rolling_returns = pm.rolling_cagr(window=252)  # 修改窗口大小
```

### VaR/ES 置信水平
```python
var_95 = pm.value_at_risk(confidence=0.95)   # 95% 置信
var_99 = pm.value_at_risk(confidence=0.99)   # 99% 置信
```

---

## 常见问题

**Q1: 如何解释负的Alpha？**
> 负Alpha表示策略相对基准跑输。需要评估是策略本身不好，还是因为市场环境不利。

**Q2: Sharpe vs Sortino 哪个更重要？**
> 如果关心总体风险用Sharpe；如果只关心下行风险用Sortino。通常两者结合看。

**Q3: 如何处理交易手续费？**
> 系统已在回测中计入。`commission_rate` 默认万分之5可在 `play.py` 中修改。

**Q4: 为什么会出现未配对的交易？**
> 这表示还有未平仓的头寸。如需精确统计，应在回测末尾全部平仓。

---

## 性能注意事项

- 计算大量滚动指标可能需要时间
- 对于超过10年的历史数据，建议分段分析
- QQ图等统计检验在小样本(N<100)下可能不准确

---

## 参考资源

- Sharpe, W. F. (1966). "Mutual Fund Performance"
- Sortino, F. (1994). "Downside Risk"
- Calmar, T. (1991). "The Calmar Index"
- Value-at-Risk: Historical Simulation Method
