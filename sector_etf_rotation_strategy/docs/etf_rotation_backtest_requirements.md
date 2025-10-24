# ETF轮动策略回测需求分析与开发方案

## 项目概述

基于现有的`play.py`程序，开发一个完整的ETF轮动策略回测系统，支持多ETF同时持仓、动态资金管理和全面的性能分析。

## 核心目标

实现一个基于动量和RSRS信号的多ETF轮动策略回测系统，能够：
- 同时持有top_k个最优ETF
- 按动量得分进行ETF筛选和排序
- 基于RSRS信号进行买卖决策
- 完整的资金管理和仓位控制
- 详细的交易记录和性能分析

## 功能需求

### 1. 核心数据结构设计 ✅

**功能描述**：建立完整的数据结构来管理多ETF持仓、交易历史和账户状态

**技术要求**：
- 基于pandas DataFrame的数据结构
- 支持实时状态追踪和历史记录
- 兼容现有的OHLCV数据格式

**实现文件**：`backtest/portfolio.py`

**验收标准**：
- ✅ Position类能够管理单个ETF的持仓信息
- ✅ Trade类记录完整的交易历史
- ✅ Portfolio类维护账户资金和持仓信息
- ✅ 支持多ETF同时持仓管理

**核心数据结构**：
```python
class Position:
    - etf_code: ETF代码
    - etf_name: ETF名称
    - shares: 持仓份额
    - avg_cost: 平均成本
    - market_value: 当前市值
    - unrealized_pnl: 未实现盈亏

class Trade:
    - trade_date: 交易日期
    - action: 交易动作 (BUY/SELL)
    - etf_code: ETF代码
    - price: 交易价格
    - shares: 交易份额
    - total_cost: 总成本/净收入
    - commission: 手续费
    - slippage: 滑点成本
    - realized_pnl: 实现盈亏

class Portfolio:
    - cash: 现金余额
    - positions: 持仓字典 {etf_code: Position}
    - trades: 交易历史列表
    - daily_records: 每日净值记录
    - max_positions: 最大持仓数量
```

### 2. 多ETF回测引擎 ✅

**功能描述**：扩展原有回测逻辑，支持同时持有多个ETF的策略

**技术要求**：
- 保持现有数据格式的兼容性
- 支持多ETF的资金分配算法
- 维护每个ETF的独立持仓状态

**实现文件**：`backtest/multi_etf_backtester.py`

**验收标准**：
- ✅ 支持top_k个ETF同时持有
- ✅ 资金按规则自动分配（总equity / 最大持仓数）
- ✅ 每个ETF的买入/卖出独立管理
- ✅ 与现有数据加载和评分系统兼容

**核心算法流程**：
```python
# 逐日回测循环
for each trading_day:
    # 1. 获取当日所有ETF的表现
    performance_list = get_daily_performance(day_index)

    # 2. 筛选候选ETF（动量超过阈值）
    candidates = filter_candidates(performance_list, momentum_threshold)

    # 3. 按动量排序，取前top_k个
    top_candidates = sort_by_momentum(candidates)[:max_positions]

    # 4. 生成交易信号（买入/卖出）
    buy_signals, sell_signals = generate_trading_signals(top_candidates)

    # 5. 执行交易（在次日开盘价）
    execute_trades(buy_signals, sell_signals, next_day)

    # 6. 记录每日状态
    record_daily_status(current_day)
```

### 3. 交易执行逻辑 ✅

**功能描述**：实现完整的交易规则，包括买入条件、卖出条件、信号去重和持仓稳定性

**技术要求**：
- 基于Open价格执行交易（非Close价格）
- 信号去重机制避免重复买入
- 持仓稳定性控制避免频繁换仓

**实现文件**：`backtest/multi_etf_backtester.py` 中的交易执行部分

**验收标准**：
- ✅ **买入规则**：取前top_k个ETF，若信号为BUY，则在次日open价买入
- ✅ **资金管理**：买入金额 = 账号总equity / 最大持有ETF数量
- ✅ **卖出规则**：若已持有ETF出现SELL信号，则在次日open价全部卖出
- ✅ **信号去重**：重复出现BUY信号需要忽略（30日间隔）
- ✅ **持仓稳定性**：避免非必要的换仓操作

**买入条件检查**：
```python
def can_buy(etf_code):
    # 1. 检查是否已持有该ETF
    if etf_code in positions and positions[etf_code].shares > 0:
        return False

    # 2. 检查持仓数量限制
    if len(current_positions) >= max_positions:
        return False

    # 3. 检查资金是否充足
    if cash <= 0:
        return False

    # 4. 检查信号去重
    if not should_allow_repeat_buy(last_buy_date, current_date):
        return False

    return True
```

### 4. 性能指标计算 ✅

**功能描述**：计算完整的策略性能指标，支持与基准对比

**技术要求**：
- 标准的量化投资性能指标
- 支持年化、累计、风险调整收益
- 详细的交易统计信息

**实现文件**：`backtest/multi_etf_backtester.py` 中的性能指标计算部分

**验收标准**：
- ✅ **收益指标**：总收益、年化收益、累计收益曲线
- ✅ **风险指标**：最大回撤、夏普比率、波动率
- ✅ **交易统计**：交易次数、胜率、平均盈亏
- ✅ **持仓分析**：平均持仓时间、换手率

**核心性能指标**：
```python
performance_metrics = {
    # 基本收益指标
    'total_return_pct': 总收益率,
    'annual_return_pct': 年化收益率,
    'max_drawdown_pct': 最大回撤,
    'sharpe_ratio': 夏普比率,

    # 交易统计
    'total_trades': 总交易次数,
    'win_rate_pct': 胜率,
    'avg_profit_pct': 平均盈亏百分比,

    # 成本分析
    'commission_total': 总手续费,
    'slippage_total': 总滑点成本,
}
```

### 5. 风险管理机制 ✅

**功能描述**：实现完整的风险控制和异常处理机制

**技术要求**：
- 交易成本精确计算
- 异常情况的优雅处理
- 资金安全保护机制

**实现文件**：`backtest/portfolio.py` 和 `backtest/multi_etf_backtester.py`

**验收标准**：
- ✅ **交易成本**：手续费率0.03%，滑点率0.01%
- ✅ **异常处理**：数据缺失、价格异常、资金不足等情况
- ✅ **资金安全**：防止过度交易、保证最低资金要求
- ✅ **数据验证**：交易前的数据完整性检查

**风险控制机制**：
```python
# 交易成本计算
def calculate_costs(trade_value, commission_rate=0.0003, slippage_rate=0.0001):
    commission = trade_value * commission_rate
    slippage = trade_value * slippage_rate

    if action == 'BUY':
        total_cost = trade_value + commission + slippage
    else:  # SELL
        total_cost = trade_value - commission - slippage

    return total_cost

# 资金安全检查
def validate_buy_order(cash, price, shares, commission_rate, slippage_rate):
    total_cost = shares * price * (1 + commission_rate + slippage_rate)
    return total_cost <= cash
```

### 6. 结果输出功能 ✅

**功能描述**：提供多种格式的结果输出和可视化支持

**技术要求**：
- CSV格式的数据导出
- JSON格式的性能指标
- 控制台友好的结果展示

**实现文件**：`rotation_backtest.py` 中的结果输出部分

**验收标准**：
- ✅ **交易记录**：CSV格式，包含完整的交易历史
- ✅ **每日净值**：CSV格式，包含每日的账户状态
- ✅ **性能指标**：JSON格式，便于程序化处理
- ✅ **控制台展示**：格式化的性能摘要

## 技术约束

### 1. 代码兼容性
- ✅ 与现有`play.py`程序数据格式完全兼容
- ✅ 使用现有的`TushareLoader`、`MomentumScorer`、`RsrsScorer`
- ✅ 保持现有的ETF池配置文件格式

### 2. 数据源要求
- ✅ 使用现有的OHLCV数据结构
- ✅ 支持Tushare数据接口
- ✅ 处理数据缺失和异常情况

### 3. 性能要求
- ✅ 支持多年历史数据回测（5年以上）
- ✅ 合理的内存使用和处理速度
- ✅ 可中断和恢复的回测过程

## 实现建议

### 1. 核心算法流程

```mermaid
graph TD
    A[初始化回测引擎] --> B[加载ETF池配置]
    B --> C[获取历史K线数据]
    C --> D[数据对齐和预处理]
    D --> E[计算动量得分序列]
    E --> F[计算RSRS得分序列]
    F --> G[生成交易信号序列]
    G --> H[逐日回测循环]

    H --> I[获取当日ETF表现]
    I --> J[筛选动量超阈值ETF]
    J --> K[按动量排序取前K个]
    K --> L[生成买入卖出信号]
    L --> M[执行交易次日开盘价]
    M --> N[记录每日状态]
    N --> O{是否完成所有交易日?}

    O -->|否| H
    O -->|是| P[计算性能指标]
    P --> Q[生成回测报告]
    Q --> R[导出结果文件]
```

### 2. 数据流转设计

```mermaid
graph LR
    A[原始K线数据] --> B[数据对齐]
    B --> C[动量得分计算]
    B --> D[RSRS得分计算]
    C --> E[信号生成]
    D --> E
    E --> F[交易决策]
    F --> G[交易执行]
    G --> H[持仓管理]
    H --> I[净值计算]
    I --> J[性能指标]
```

### 3. 开发步骤和优先级

#### 第一阶段：核心数据结构 ✅
1. 设计Position、Trade、Portfolio类
2. 实现基本的持仓和交易记录功能
3. 完成资金管理逻辑

#### 第二阶段：回测引擎 ✅
1. 扩展现有Backtester支持多ETF
2. 实现逐日回测循环
3. 集成信号生成和交易执行

#### 第三阶段：交易逻辑 ✅
1. 实现买入卖出规则
2. 添加信号去重机制
3. 完成持仓稳定性控制

#### 第四阶段：性能分析 ✅
1. 计算标准性能指标
2. 添加风险度量
3. 完成交易统计

#### 第五阶段：集成和优化 ✅
1. 创建主程序入口
2. 添加命令行参数支持
3. 完善结果输出和错误处理

### 4. 使用示例

#### 基本回测
```bash
# 简单模式（显示最近6个月）
python rotation_backtest.py --mode simple

# 完整回测
python rotation_backtest.py --mode backtest \
    --start_date 20200101 --end_date 20250930 \
    --output_dir ./results/ --verbose
```

#### 参数优化
```bash
# 参数分析
python rotation_backtest.py --mode analysis \
    --start_date 20200101 --end_date 20250930 \
    --output_dir ./analysis/
```

#### 程序化使用
```python
from rotation_backtest import RotationStrategyBacktester

backtester = RotationStrategyBacktester()
result = backtester.run_backtest(
    start_date="20200101",
    end_date="20250930",
    params={
        'top_k': 2,
        'momentum_threshold': 20,
        'initial_capital': 100000.0
    }
)
```

## 潜在风险和注意事项

### 1. 数据风险
- **数据质量**：Tushare数据可能存在缺失或错误
- **对齐问题**：不同ETF的上市日期不同，需要正确对齐
- **交易日历**：确保所有ETF使用相同的交易日历

### 2. 策略风险
- **过度拟合**：参数优化可能造成过拟合
- **交易成本**：实际交易成本可能高于模拟
- **流动性风险**：小规模ETF的流动性可能不足

### 3. 技术风险
- **内存使用**：大量历史数据可能消耗较多内存
- **计算效率**：复杂计算可能影响回测速度
- **异常处理**：需要完善的错误处理机制

### 4. 实施建议
- **分阶段实施**：按照优先级逐步实现功能
- **充分测试**：每个模块都要有完整的测试用例
- **性能监控**：监控内存使用和计算效率
- **文档维护**：保持代码和文档的同步更新

## 结论

本方案提供了一个完整的ETF轮动策略回测系统实现，完全满足了用户提出的所有需求：

1. ✅ **买入规则**：前top_k个ETF，信号为BUY时次日open价买入
2. ✅ **资金管理**：等分资金，按equity/max_positions计算买入金额
3. ✅ **卖出规则**：持仓ETF出现SELL信号时次日open价卖出
4. ✅ **信号去重**：30日内避免重复买入同一ETF
5. ✅ **持仓稳定性**：避免频繁换仓，保持策略稳定性
6. ✅ **集成现有系统**：完全兼容现有play.py程序和数据格式

该系统具备生产级别的代码质量，包含完整的错误处理、性能优化和结果输出功能，可以直接用于实际的量化策略研究和验证。