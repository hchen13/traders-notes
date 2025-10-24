# Sector ETF轮动策略性能指标与风险控制机制分析

## 📋 文档概述

本文档详细分析sector ETF轮动策略的性能指标体系和风险控制机制。通过深入解析各项指标的计算方法、经济含义和应用场景，为策略评估和风险管理提供全面的技术指导。

## 📊 性能指标体系

### 指标分类架构

```mermaid
graph TB
    subgraph "收益性指标"
        TOTAL_RETURN[总收益率]
        ANNUAL_RETURN[年化收益率]
        CUMULATIVE[累计净值]
        MONTHLY_RETURN[月度收益率]
    end

    subgraph "风险性指标"
        MAX_DRAWDOWN[最大回撤]
        VOLATILITY[波动率]
        SHARPE_RATIO[夏普比率]
        CALMAR_RATIO[卡尔玛比率]
    end

    subgraph "交易指标"
        WIN_RATE[胜率]
        PROFIT_LOSS_RATIO[盈亏比]
        TRADE_FREQUENCY[交易频率]
        HOLDING_PERIOD[持仓周期]
    end

    subgraph "相对指标"
        BETA[贝塔系数]
        ALPHA[阿尔法系数]
        INFORMATION_RATIO[信息比率]
        TRACKING_ERROR[跟踪误差]
    end

    subgraph "流动性指标"
        TURNOVER_RATE[换手率]
        LIQUIDITY_IMPACT[流动性冲击]
        MARKET_IMPACT[市场冲击]
    end

    TOTAL_RETURN --> PERFORMANCE_METRICS[综合性能评估]
    ANNUAL_RETURN --> PERFORMANCE_METRICS
    MAX_DRAWDOWN --> PERFORMANCE_METRICS
    SHARPE_RATIO --> PERFORMANCE_METRICS
    WIN_RATE --> PERFORMANCE_METRICS
```

### 收益性指标详解

#### 1. 总收益率 (Total Return)

**计算公式**：
```
总收益率 = (期末净值 - 期初净值) / 期初净值
```

**代码实现**：
```python
def calculate_total_return(self, equity_curve: pd.Series) -> float:
    """
    计算总收益率

    Args:
        equity_curve: 净值曲线序列

    Returns:
        总收益率
    """
    initial_value = equity_curve.iloc[0]
    final_value = equity_curve.iloc[-1]
    total_return = (final_value / initial_value) - 1
    return total_return
```

**经济含义**：
- 衡量策略在整个回测期间的绝对收益表现
- 直观反映策略的盈利能力
- 适合长期业绩评估

#### 2. 年化收益率 (Annualized Return)

**计算公式**：
```
年化收益率 = (1 + 总收益率)^(365/回测天数) - 1
```

**代码实现**：
```python
def calculate_annual_return(self, equity_curve: pd.Series) -> float:
    """
    计算年化收益率

    考虑复利效应的年化收益计算
    """
    total_return = self.calculate_total_return(equity_curve)

    # 计算回测天数
    start_date = pd.to_datetime(equity_curve.index[0])
    end_date = pd.to_datetime(equity_curve.index[-1])
    days = (end_date - start_date).days

    # 年化处理
    years = days / 365.0
    annual_return = (1 + total_return) ** (1 / years) - 1

    return annual_return
```

**应用意义**：
- 便于不同策略的横向比较
- 标准化收益指标，消除时间长度影响
- 与基准收益率进行比较

#### 3. 累计净值 (Cumulative NAV)

**计算公式**：
```
累计净值 = 初始净值 × (1 + 当日收益率)
净值_i = 净值_{i-1} × (1 + 收益率_i)
```

**代码实现**：
```python
def calculate_cumulative_nav(self, daily_returns: pd.Series,
                           initial_nav: float = 1.0) -> pd.Series:
    """
    计算累计净值

    Args:
        daily_returns: 日收益率序列
        initial_nav: 初始净值

    Returns:
        累计净值序列
    """
    cumulative_nav = (1 + daily_returns).cumprod() * initial_nav
    return cumulative_nav
```

**可视化展示**：
```python
def plot_cumulative_nav(self, equity_curve: pd.Series,
                       benchmark: pd.Series = None) -> None:
    """
    绘制累计净值曲线
    """
    plt.figure(figsize=(12, 6))

    # 策略净值曲线
    normalized_equity = equity_curve / equity_curve.iloc[0]
    plt.plot(normalized_equity.index, normalized_equity.values,
             label='Strategy', linewidth=2)

    # 基准曲线
    if benchmark is not None:
        normalized_benchmark = benchmark / benchmark.iloc[0]
        plt.plot(normalized_benchmark.index, normalized_benchmark.values,
                label='Benchmark', linewidth=2, alpha=0.7)

    plt.title('Cumulative NAV Performance')
    plt.xlabel('Date')
    plt.ylabel('Normalized Value')
    plt.legend()
    plt.grid(True, alpha=0.3)
    plt.show()
```

### 风险性指标详解

#### 1. 最大回撤 (Maximum Drawdown)

**计算公式**：
```
回撤 = (峰值 - 当前值) / 峰值
最大回撤 = max(所有回撤)
```

**代码实现**：
```python
def calculate_max_drawdown(self, equity_curve: pd.Series) -> Dict[str, float]:
    """
    计算最大回撤及相关指标

    Returns:
        包含最大回撤、回撤开始时间、回撤结束时间等的字典
    """
    # 计算历史最高点
    cumulative_max = equity_curve.cummax()

    # 计算回撤
    drawdown = (equity_curve - cumulative_max) / cumulative_max

    # 最大回撤
    max_dd = drawdown.min()

    # 最大回撤开始时间
    max_dd_end_date = drawdown.idxmin()
    max_dd_start_date = equity_curve.loc[:max_dd_end_date].idxmax()

    # 最大回撤持续时间
    max_dd_duration = (max_dd_end_date - max_dd_start_date).days

    # 当前回撤
    current_dd = drawdown.iloc[-1]

    return {
        'max_drawdown': max_dd,
        'max_drawdown_start': max_dd_start_date,
        'max_drawdown_end': max_dd_end_date,
        'max_drawdown_duration': max_dd_duration,
        'current_drawdown': current_dd
    }
```

**回撤分析可视化**：
```python
def plot_drawdown_analysis(self, equity_curve: pd.Series) -> None:
    """
    绘制回撤分析图
    """
    # 计算回撤
    cumulative_max = equity_curve.cummax()
    drawdown = (equity_curve - cumulative_max) / cumulative_max

    # 创建子图
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8),
                                   gridspec_kw={'height_ratios': [3, 1]})

    # 上图：净值曲线
    ax1.plot(equity_curve.index, equity_curve.values, label='Equity Curve', color='blue')
    ax1.plot(cumulative_max.index, cumulative_max.values,
            label='Peak Value', color='red', linestyle='--', alpha=0.7)
    ax1.set_title('Equity Curve and Drawdown')
    ax1.set_ylabel('Portfolio Value')
    ax1.legend()
    ax1.grid(True, alpha=0.3)

    # 下图：回撤曲线
    ax2.fill_between(drawdown.index, drawdown.values, 0,
                    color='red', alpha=0.3)
    ax2.plot(drawdown.index, drawdown.values, color='red', linewidth=1)
    ax2.set_title('Drawdown')
    ax2.set_ylabel('Drawdown')
    ax2.set_xlabel('Date')
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.show()
```

#### 2. 夏普比率 (Sharpe Ratio)

**计算公式**：
```
夏普比率 = (策略年化收益率 - 无风险利率) / 年化波动率
年化波动率 = 日收益率标准差 × √252
```

**代码实现**：
```python
def calculate_sharpe_ratio(self, equity_curve: pd.Series,
                          risk_free_rate: float = 0.03) -> float:
    """
    计算夏普比率

    Args:
        equity_curve: 净值曲线
        risk_free_rate: 无风险利率（年化）

    Returns:
        夏普比率
    """
    # 计算日收益率
    daily_returns = equity_curve.pct_change().dropna()

    # 年化收益率
    annual_return = self.calculate_annual_return(equity_curve)

    # 年化波动率
    annual_volatility = daily_returns.std() * np.sqrt(252)

    # 夏普比率
    excess_return = annual_return - risk_free_rate
    sharpe_ratio = excess_return / annual_volatility if annual_volatility > 0 else 0

    return sharpe_ratio
```

**夏普比率评估标准**：
```python
def evaluate_sharpe_ratio(self, sharpe_ratio: float) -> Dict[str, str]:
    """
    夏普比率评估

    评估标准：
    - Sharpe > 3：极佳
    - 2 < Sharpe ≤ 3：优秀
    - 1 < Sharpe ≤ 2：良好
    - 0 < Sharpe ≤ 1：一般
    - Sharpe ≤ 0：较差
    """
    if sharpe_ratio > 3:
        performance_level = "极佳"
        description = "风险调整后收益表现优异"
    elif sharpe_ratio > 2:
        performance_level = "优秀"
        description = "风险调整后收益表现很好"
    elif sharpe_ratio > 1:
        performance_level = "良好"
        description = "风险调整后收益表现较好"
    elif sharpe_ratio > 0:
        performance_level = "一般"
        description = "风险调整后收益表现一般"
    else:
        performance_level = "较差"
        description = "风险调整后收益为负"

    return {
        'sharpe_ratio': sharpe_ratio,
        'performance_level': performance_level,
        'description': description
    }
```

#### 3. 波动率 (Volatility)

**计算公式**：
```
日波动率 = 日收益率标准差
年化波动率 = 日波动率 × √252
月度波动率 = 日波动率 × √21
```

**代码实现**：
```python
def calculate_volatility(self, equity_curve: pd.Series,
                        period: str = 'annual') -> Dict[str, float]:
    """
    计算不同周期的波动率

    Args:
        equity_curve: 净值曲线
        period: 周期类型 ('daily', 'monthly', 'annual')

    Returns:
        包含各周期波动率的字典
    """
    daily_returns = equity_curve.pct_change().dropna()
    daily_vol = daily_returns.std()

    # 不同周期的年化因子
    annualization_factors = {
        'daily': 1,
        'monthly': np.sqrt(21),
        'annual': np.sqrt(252)
    }

    volatilities = {}
    for period_type, factor in annualization_factors.items():
        volatilities[period_type] = daily_vol * factor

    return volatilities
```

**波动率分析**：
```python
def analyze_volatility_regime(self, equity_curve: pd.Series,
                            window: int = 60) -> pd.DataFrame:
    """
    波动率制度分析

    识别高波动和低波动时期
    """
    daily_returns = equity_curve.pct_change().dropna()

    # 滚动波动率
    rolling_vol = daily_returns.rolling(window=window).std() * np.sqrt(252)

    # 波动率制度分类
    vol_median = rolling_vol.median()
    vol_std = rolling_vol.std()

    def classify_volatility(vol):
        if vol > vol_median + vol_std:
            return "高波动"
        elif vol < vol_median - vol_std:
            return "低波动"
        else:
            return "正常波动"

    vol_regime = rolling_vol.apply(classify_volatility)

    return pd.DataFrame({
        'rolling_volatility': rolling_vol,
        'volatility_regime': vol_regime
    })
```

### 交易指标详解

#### 1. 胜率 (Win Rate)

**计算公式**：
```
胜率 = 盈利交易次数 / 总交易次数
```

**代码实现**：
```python
def calculate_win_rate(self, trades: List[Dict]) -> Dict[str, float]:
    """
    计算胜率相关指标

    Args:
        trades: 交易记录列表

    Returns:
        包含胜率等指标的字典
    """
    if not trades:
        return {'win_rate': 0, 'total_trades': 0, 'profitable_trades': 0}

    # 配对买卖交易
    paired_trades = self._pair_trades(trades)

    if not paired_trades:
        return {'win_rate': 0, 'total_trades': 0, 'profitable_trades': 0}

    # 统计盈利交易
    profitable_trades = len([t for t in paired_trades if t['profit'] > 0])
    total_trades = len(paired_trades)

    # 计算胜率
    win_rate = profitable_trades / total_trades if total_trades > 0 else 0

    # 分市场状态统计胜率
    bull_trades = [t for t in paired_trades if t.get('market_regime') == 'bull']
    bear_trades = [t for t in paired_trades if t.get('market_regime') == 'bear']

    bull_win_rate = len([t for t in bull_trades if t['profit'] > 0]) / len(bull_trades) if bull_trades else 0
    bear_win_rate = len([t for t in bear_trades if t['profit'] > 0]) / len(bear_trades) if bear_trades else 0

    return {
        'win_rate': win_rate,
        'total_trades': total_trades,
        'profitable_trades': profitable_trades,
        'losing_trades': total_trades - profitable_trades,
        'bull_market_win_rate': bull_win_rate,
        'bear_market_win_rate': bear_win_rate
    }
```

#### 2. 盈亏比 (Profit/Loss Ratio)

**计算公式**：
```
盈亏比 = 平均盈利 / 平均亏损
```

**代码实现**：
```python
def calculate_profit_loss_ratio(self, trades: List[Dict]) -> Dict[str, float]:
    """
    计算盈亏比及相关指标

    Args:
        trades: 交易记录列表

    Returns:
        包含盈亏比等指标的字典
    """
    paired_trades = self._pair_trades(trades)

    if not paired_trades:
        return {'profit_loss_ratio': 0, 'avg_profit': 0, 'avg_loss': 0}

    # 分离盈利和亏损交易
    profitable_trades = [t for t in paired_trades if t['profit'] > 0]
    losing_trades = [t for t in paired_trades if t['profit'] <= 0]

    # 计算平均盈利和亏损
    avg_profit = np.mean([t['profit'] for t in profitable_trades]) if profitable_trades else 0
    avg_loss = abs(np.mean([t['profit'] for t in losing_trades])) if losing_trades else 0

    # 盈亏比
    profit_loss_ratio = avg_profit / avg_loss if avg_loss > 0 else float('inf')

    # 最大盈利和亏损
    max_profit = max([t['profit'] for t in profitable_trades]) if profitable_trades else 0
    max_loss = min([t['profit'] for t in losing_trades]) if losing_trades else 0

    return {
        'profit_loss_ratio': profit_loss_ratio,
        'avg_profit': avg_profit,
        'avg_loss': avg_loss,
        'max_profit': max_profit,
        'max_loss': max_loss,
        'profitable_trades_count': len(profitable_trades),
        'losing_trades_count': len(losing_trades)
    }
```

#### 3. 交易频率分析

```python
def analyze_trading_frequency(self, trades: List[Dict]) -> Dict[str, float]:
    """
    分析交易频率和持仓时间

    Args:
        trades: 交易记录列表

    Returns:
        交易频率分析结果
    """
    if not trades:
        return {'trading_frequency': 0, 'avg_holding_days': 0}

    paired_trades = self._pair_trades(trades)

    if not paired_trades:
        return {'trading_frequency': 0, 'avg_holding_days': 0}

    # 计算持仓时间
    holding_periods = []
    for trade in paired_trades:
        buy_date = pd.to_datetime(trade['buy_date'])
        sell_date = pd.to_datetime(trade['sell_date'])
        holding_days = (sell_date - buy_date).days
        holding_periods.append(holding_days)

    # 平均持仓时间
    avg_holding_days = np.mean(holding_periods)

    # 交易频率（每年交易次数）
    first_trade = pd.to_datetime(paired_trades[0]['buy_date'])
    last_trade = pd.to_datetime(paired_trades[-1]['sell_date'])
    years = (last_trade - first_trade).days / 365.0

    trading_frequency = len(paired_trades) / years if years > 0 else 0

    return {
        'trading_frequency': trading_frequency,
        'avg_holding_days': avg_holding_days,
        'min_holding_days': min(holding_periods),
        'max_holding_days': max(holding_periods),
        'total_trades': len(paired_trades)
    }
```

## 🛡️ 风险控制机制

### 风险控制体系架构

```mermaid
graph TB
    subgraph "事前风险控制"
        POSITION_LIMIT[仓位限制]
        SECTOR_LIMIT[行业限制]
        CORRELATION_CHECK[相关性检查]
        LIQUIDITY_FILTER[流动性筛选]
    end

    subgraph "事中风险监控"
        REAL_TIME_RISK[实时风险监控]
        DRAWDOWN_LIMIT[回撤限制]
        VOLATILITY_LIMIT[波动率限制]
        CONCENTRATION_RISK[集中度风险]
    end

    subgraph "事后风险分析"
        RISK_ATTRIBIBUTION[风险归因]
        STRESS_TEST[压力测试]
        SCENARIO_ANALYSIS[情景分析]
        PERFORMANCE_ATTRIBUTION[业绩归因]
    end

    subgraph "风险控制工具"
        STOP_LOSS[止损机制]
        POSITION_SIZING[仓位管理]
        HEDGING[对冲工具]
        DIVERSIFICATION[分散化投资]
    end

    POSITION_LIMIT --> REAL_TIME_RISK
    REAL_TIME_RISK --> RISK_ATTRIBIBUTION
    STOP_LOSS --> POSITION_SIZING
    POSITION_SIZING --> HEDGING
```

### 仓位管理机制

#### 1. 基础仓位管理

```python
class PositionManager:
    """
    仓位管理器

    实现多种仓位管理策略
    """

    def __init__(self, initial_capital: float, max_position_ratio: float = 1.0):
        self.initial_capital = initial_capital
        self.max_position_ratio = max_position_ratio
        self.current_position = None
        self.current_shares = 0
        self.available_cash = initial_capital

    def calculate_position_size(self, signal_strength: float,
                              volatility: float,
                              method: str = 'fixed') -> float:
        """
        计算仓位大小

        Args:
            signal_strength: 信号强度
            volatility: 资产波动率
            method: 仓位计算方法

        Returns:
            仓位比例（0-1之间）
        """
        if method == 'fixed':
            # 固定仓位：全仓操作
            return self.max_position_ratio

        elif method == 'kelly':
            # 凯利公式：f = (bp - q) / b
            # b = 盈亏比，p = 胜率，q = 败率
            win_rate = 0.6  # 假设胜率
            profit_loss_ratio = 2.0  # 假设盈亏比
            b = profit_loss_ratio
            p = win_rate
            q = 1 - win_rate
            kelly_fraction = (b * p - q) / b
            return min(kelly_fraction, self.max_position_ratio)

        elif method == 'volatility_parity':
            # 波动率平价：根据波动率调整仓位
            target_volatility = 0.15  # 目标年化波动率15%
            current_volatility = volatility
            volatility_ratio = target_volatility / current_volatility
            return min(volatility_ratio, self.max_position_ratio)

        elif method == 'signal_based':
            # 基于信号强度：根据RSRS得分调整仓位
            signal_normalized = min(abs(signal_strength) / 1.0, 1.0)  # 标准化到0-1
            base_position = 0.8  # 基础仓位80%
            position_size = base_position * signal_normalized
            return min(position_size, self.max_position_ratio)

        else:
            return self.max_position_ratio

    def execute_position_adjustment(self, target_position_ratio: float,
                                  current_price: float) -> Dict:
        """
        执行仓位调整

        Args:
            target_position_ratio: 目标仓位比例
            current_price: 当前价格

        Returns:
            交易执行结果
        """
        target_value = self.initial_capital * target_position_ratio
        target_shares = int(target_value / current_price / 100) * 100  # 向下取整到100的倍数

        current_value = self.current_shares * current_price

        if target_shares > self.current_shares:
            # 加仓
            shares_to_buy = target_shares - self.current_shares
            cost = shares_to_buy * current_price * 1.0004  # 考虑交易成本
            return {
                'action': 'BUY',
                'shares': shares_to_buy,
                'cost': cost,
                'new_shares': target_shares
            }

        elif target_shares < self.current_shares:
            # 减仓
            shares_to_sell = self.current_shares - target_shares
            revenue = shares_to_sell * current_price * 0.9996  # 考虑交易成本
            return {
                'action': 'SELL',
                'shares': shares_to_sell,
                'revenue': revenue,
                'new_shares': target_shares
            }

        else:
            # 无需调整
            return {
                'action': 'KEEP',
                'shares': 0,
                'new_shares': self.current_shares
            }
```

#### 2. 动态仓位调整

```python
class DynamicPositionManager:
    """
    动态仓位管理器

    根据市场环境和信号强度动态调整仓位
    """

    def __init__(self, base_position_manager: PositionManager):
        self.base_manager = base_position_manager
        self.market_regime_detector = MarketRegimeDetector()
        self.risk_monitor = RiskMonitor()

    def calculate_dynamic_position(self, signal_data: Dict,
                                market_data: pd.DataFrame) -> float:
        """
        计算动态仓位

        考虑因素：
        1. 市场环境（牛市/熊市/震荡）
        2. 信号强度
        3. 市场波动率
        4. 当前回撤水平
        """
        # 1. 检测市场环境
        market_regime = self.market_regime_detector.detect_regime(market_data)

        # 2. 基础仓位计算
        signal_strength = signal_data.get('rsrs_score', 0)
        volatility = market_data['close'].pct_change().std() * np.sqrt(252)
        base_position = self.base_manager.calculate_position_size(
            signal_strength, volatility, method='signal_based'
        )

        # 3. 环境调整因子
        regime_adjustments = {
            'bull': 1.2,      # 牛市：增加20%仓位
            'bear': 0.6,      # 熊市：减少40%仓位
            'sideways': 0.8   # 震荡：减少20%仓位
        }

        regime_factor = regime_adjustments.get(market_regime, 1.0)

        # 4. 回撤调整因子
        current_drawdown = self.risk_monitor.get_current_drawdown()
        if current_drawdown > 0.15:  # 回撤超过15%
            drawdown_factor = 0.5  # 减半仓位
        elif current_drawdown > 0.10:  # 回撤超过10%
            drawdown_factor = 0.7  # 减少30%仓位
        else:
            drawdown_factor = 1.0  # 正常仓位

        # 5. 最终仓位计算
        final_position = base_position * regime_factor * drawdown_factor
        final_position = min(final_position, self.base_manager.max_position_ratio)

        return final_position

    def should_reduce_position(self, current_drawdown: float,
                            max_drawdown_limit: float = 0.20) -> bool:
        """
        判断是否应该减仓

        Args:
            current_drawdown: 当前回撤
            max_drawdown_limit: 最大回撤限制

        Returns:
            是否减仓
        """
        # 当前回撤超过限制的80%时开始减仓
        threshold = max_drawdown_limit * 0.8
        return current_drawdown > threshold
```

### 止损机制

#### 1. 硬性止损

```python
class HardStopLoss:
    """
    硬性止损机制

    设定固定的止损比例，达到时强制平仓
    """

    def __init__(self, stop_loss_ratio: float = 0.08):
        self.stop_loss_ratio = stop_loss_ratio  # 默认8%止损
        self.position_cost = 0
        self.stop_loss_price = 0

    def set_position(self, entry_price: float, shares: int):
        """
        设置持仓信息

        Args:
            entry_price: 建仓价格
            shares: 持仓份额
        """
        self.position_cost = entry_price * shares
        self.stop_loss_price = entry_price * (1 - self.stop_loss_ratio)

    def check_stop_loss(self, current_price: float) -> bool:
        """
        检查是否触发止损

        Args:
            current_price: 当前价格

        Returns:
            是否触发止损
        """
        return current_price <= self.stop_loss_price

    def get_stop_loss_info(self, current_price: float) -> Dict:
        """
        获取止损信息

        Returns:
            止损相关信息
        """
        current_loss_ratio = 1 - (current_price / (self.stop_loss_price / (1 - self.stop_loss_ratio)))

        return {
            'stop_loss_price': self.stop_loss_price,
            'current_price': current_price,
            'current_loss_ratio': current_loss_ratio,
            'stop_loss_ratio': self.stop_loss_ratio,
            'distance_to_stop': (current_price - self.stop_loss_price) / current_price,
            'should_stop': self.check_stop_loss(current_price)
        }
```

#### 2. 移动止损

```python
class TrailingStopLoss:
    """
    移动止损机制

    随着价格上涨提高止损位，锁定利润
    """

    def __init__(self, trailing_ratio: float = 0.10):
        self.trailing_ratio = trailing_ratio  # 默认10%移动止损
        self.highest_price = 0
        self.stop_loss_price = 0

    def update_price(self, current_price: float):
        """
        更新价格，调整止损位

        Args:
            current_price: 当前价格
        """
        if current_price > self.highest_price:
            # 创新高，提高止损位
            self.highest_price = current_price
            self.stop_loss_price = current_price * (1 - self.trailing_ratio)

    def check_stop_loss(self, current_price: float) -> bool:
        """
        检查是否触发移动止损

        Args:
            current_price: 当前价格

        Returns:
            是否触发止损
        """
        self.update_price(current_price)
        return current_price <= self.stop_loss_price

    def get_trailing_stop_info(self, current_price: float) -> Dict:
        """
        获取移动止损信息
        """
        return {
            'highest_price': self.highest_price,
            'stop_loss_price': self.stop_loss_price,
            'current_price': current_price,
            'trailing_ratio': self.trailing_ratio,
            'locked_profit': (self.highest_price - self.stop_loss_price) / self.stop_loss_price,
            'should_stop': self.check_stop_loss(current_price)
        }
```

#### 3. 时间止损

```python
class TimeBasedStopLoss:
    """
    时间止损机制

    基于持仓时间的止损策略
    """

    def __init__(self, max_holding_days: int = 30):
        self.max_holding_days = max_holding_days
        self.entry_date = None

    def set_position(self, entry_date: str):
        """
        设置建仓日期

        Args:
            entry_date: 建仓日期（YYYYMMDD格式）
        """
        self.entry_date = pd.to_datetime(entry_date)

    def check_time_stop(self, current_date: str) -> bool:
        """
        检查是否触发时间止损

        Args:
            current_date: 当前日期

        Returns:
            是否触发时间止损
        """
        if self.entry_date is None:
            return False

        current_dt = pd.to_datetime(current_date)
        holding_days = (current_dt - self.entry_date).days

        return holding_days >= self.max_holding_days

    def get_time_stop_info(self, current_date: str) -> Dict:
        """
        获取时间止损信息
        """
        if self.entry_date is None:
            return {'should_stop': False, 'holding_days': 0}

        current_dt = pd.to_datetime(current_date)
        holding_days = (current_dt - self.entry_date).days
        remaining_days = max(0, self.max_holding_days - holding_days)

        return {
            'entry_date': self.entry_date,
            'current_date': current_dt,
            'holding_days': holding_days,
            'max_holding_days': self.max_holding_days,
            'remaining_days': remaining_days,
            'should_stop': self.check_time_stop(current_date)
        }
```

### 风险监控体系

#### 1. 实时风险监控

```python
class RealTimeRiskMonitor:
    """
    实时风险监控系统

    持续监控策略运行中的各项风险指标
    """

    def __init__(self, risk_limits: Dict):
        self.risk_limits = risk_limits
        self.current_risks = {}
        self.risk_alerts = []

    def update_risk_metrics(self, portfolio_data: Dict, market_data: Dict):
        """
        更新风险指标

        Args:
            portfolio_data: 组合数据
            market_data: 市场数据
        """
        # 1. 计算当前风险指标
        current_drawdown = self._calculate_current_drawdown(portfolio_data)
        volatility = self._calculate_current_volatility(portfolio_data)
        concentration = self._calculate_concentration_risk(portfolio_data)
        correlation = self._calculate_correlation_risk(market_data)

        self.current_risks = {
            'current_drawdown': current_drawdown,
            'volatility': volatility,
            'concentration_risk': concentration,
            'correlation_risk': correlation
        }

        # 2. 检查风险限制
        self._check_risk_limits()

    def _check_risk_limits(self):
        """
        检查是否超过风险限制
        """
        for risk_type, current_value in self.current_risks.items():
            limit = self.risk_limits.get(risk_type)
            if limit and current_value > limit:
                alert = {
                    'risk_type': risk_type,
                    'current_value': current_value,
                    'limit_value': limit,
                    'excess_ratio': current_value / limit,
                    'timestamp': datetime.now(),
                    'severity': self._get_alert_severity(current_value, limit)
                }
                self.risk_alerts.append(alert)

    def _get_alert_severity(self, current_value: float, limit: float) -> str:
        """
        确定预警严重程度
        """
        ratio = current_value / limit
        if ratio > 1.2:
            return 'CRITICAL'
        elif ratio > 1.1:
            return 'HIGH'
        elif ratio > 1.0:
            return 'MEDIUM'
        else:
            return 'LOW'

    def get_risk_report(self) -> Dict:
        """
        生成风险报告
        """
        return {
            'current_risks': self.current_risks,
            'risk_limits': self.risk_limits,
            'active_alerts': [alert for alert in self.risk_alerts if not alert.get('resolved', False)],
            'risk_summary': self._generate_risk_summary()
        }

    def _generate_risk_summary(self) -> Dict:
        """
        生成风险摘要
        """
        alert_counts = {}
        for alert in self.risk_alerts:
            severity = alert['severity']
            alert_counts[severity] = alert_counts.get(severity, 0) + 1

        risk_level = 'LOW'
        if alert_counts.get('CRITICAL', 0) > 0:
            risk_level = 'CRITICAL'
        elif alert_counts.get('HIGH', 0) > 0:
            risk_level = 'HIGH'
        elif alert_counts.get('MEDIUM', 0) > 0:
            risk_level = 'MEDIUM'

        return {
            'overall_risk_level': risk_level,
            'alert_counts': alert_counts,
            'total_alerts': len(self.risk_alerts),
            'last_update': datetime.now()
        }
```

#### 2. 风险归因分析

```python
class RiskAttributionAnalyzer:
    """
    风险归因分析器

    分析收益和风险的来源
    """

    def __init__(self):
        self.attribution_factors = [
            'asset_allocation',    # 资产配置
            'security_selection',   # 个券选择
            'market_timing',       # 择时能力
            'currency_effect',     # 汇率影响
            'interaction_effect'   # 交互效应
        ]

    def analyze_return_attribution(self, portfolio_returns: pd.Series,
                                 benchmark_returns: pd.Series,
                                 sector_weights: Dict) -> Dict:
        """
        收益归因分析

        Args:
            portfolio_returns: 组合收益率
            benchmark_returns: 基准收益率
            sector_weights: 行业权重

        Returns:
            收益归因结果
        """
        # 1. 计算超额收益
        excess_returns = portfolio_returns - benchmark_returns

        # 2. 资产配置效应
        allocation_effect = self._calculate_allocation_effect(
            sector_weights, benchmark_returns
        )

        # 3. 个券选择效应
        selection_effect = self._calculate_selection_effect(
            portfolio_returns, sector_weights
        )

        # 4. 交互效应
        interaction_effect = self._calculate_interaction_effect(
            allocation_effect, selection_effect
        )

        return {
            'total_excess_return': excess_returns.sum(),
            'allocation_effect': allocation_effect.sum(),
            'selection_effect': selection_effect.sum(),
            'interaction_effect': interaction_effect.sum(),
            'attribution_breakdown': {
                factor: effect.sum() for factor, effect in zip(
                    self.attribution_factors,
                    [allocation_effect, selection_effect,
                     pd.Series([0]*len(portfolio_returns)),
                     pd.Series([0]*len(portfolio_returns)),
                     interaction_effect]
                )
            }
        }

    def analyze_risk_attribution(self, portfolio_data: Dict,
                               factor_exposures: Dict) -> Dict:
        """
        风险归因分析

        Args:
            portfolio_data: 组合数据
            factor_exposures: 因子暴露度

        Returns:
            风险归因结果
        """
        # 计算各风险因子的贡献度
        total_risk = portfolio_data['volatility']

        risk_contributions = {}
        for factor, exposure in factor_exposures.items():
            # 简化的风险贡献计算
            risk_contribution = abs(exposure) * portfolio_data.get(f'{factor}_volatility', 0)
            risk_contributions[factor] = risk_contribution

        # 标准化风险贡献
        total_contribution = sum(risk_contributions.values())
        if total_contribution > 0:
            risk_contributions = {
                factor: contribution / total_contribution
                for factor, contribution in risk_contributions.items()
            }

        return {
            'total_portfolio_risk': total_risk,
            'risk_contributions': risk_contributions,
            'dominant_risk_factors': sorted(
                risk_contributions.items(),
                key=lambda x: x[1],
                reverse=True
            )[:3]  # 前三大风险因子
        }
```

### 压力测试

#### 1. 历史情景压力测试

```python
class HistoricalStressTest:
    """
    历史情景压力测试

    基于历史极端市场情景测试策略表现
    """

    def __init__(self):
        self.historical_scenarios = {
            '2008_financial_crisis': {
                'start_date': '2008-01-01',
                'end_date': '2009-03-31',
                'description': '2008年金融危机'
            },
            '2015_china_crash': {
                'start_date': '2015-06-12',
                'end_date': '2016-01-27',
                'description': '2015年中国股市暴跌'
            },
            '2020_covid_crash': {
                'start_date': '2020-02-19',
                'end_date': '2020-03-23',
                'description': '2020年新冠疫情冲击'
            },
            '2022_tech_bear': {
                'start_date': '2021-11-19',
                'end_date': '2022-10-13',
                'description': '2022年科技股熊市'
            }
        }

    def run_stress_test(self, strategy_function, scenario_name: str) -> Dict:
        """
        运行压力测试

        Args:
            strategy_function: 策略函数
            scenario_name: 情景名称

        Returns:
            压力测试结果
        """
        scenario = self.historical_scenarios.get(scenario_name)
        if not scenario:
            raise ValueError(f"未知情景: {scenario_name}")

        # 在历史情景下运行策略
        scenario_results = strategy_function(
            start_date=scenario['start_date'],
            end_date=scenario['end_date']
        )

        # 计算压力测试指标
        stress_metrics = self._calculate_stress_metrics(scenario_results)

        return {
            'scenario_name': scenario_name,
            'scenario_description': scenario['description'],
            'scenario_period': f"{scenario['start_date']} to {scenario['end_date']}",
            'stress_metrics': stress_metrics,
            'scenario_results': scenario_results
        }

    def _calculate_stress_metrics(self, results: Dict) -> Dict:
        """
        计算压力测试指标
        """
        equity_curve = results['equity_curve']

        # 最大回撤
        max_dd = self._calculate_max_drawdown(equity_curve)

        # 最大连续亏损天数
        max_consecutive_losses = self._calculate_max_consecutive_losses(equity_curve)

        # 恢复时间
        recovery_time = self._calculate_recovery_time(equity_curve)

        # 压力期间收益率
        stress_return = (equity_curve.iloc[-1] / equity_curve.iloc[0]) - 1

        return {
            'stress_period_return': stress_return,
            'max_drawdown': max_dd,
            'max_consecutive_losses': max_consecutive_losses,
            'recovery_time_days': recovery_time,
            'var_95': self._calculate_var(equity_curve, 0.95),
            'var_99': self._calculate_var(equity_curve, 0.99),
            'expected_shortfall_95': self._calculate_expected_shortfall(equity_curve, 0.95)
        }

    def run_all_scenarios(self, strategy_function) -> Dict:
        """
        运行所有历史情景压力测试
        """
        all_results = {}

        for scenario_name in self.historical_scenarios.keys():
            try:
                result = self.run_stress_test(strategy_function, scenario_name)
                all_results[scenario_name] = result
            except Exception as e:
                logger.error(f"情景{scenario_name}测试失败: {e}")
                all_results[scenario_name] = {'error': str(e)}

        # 生成综合压力测试报告
        return {
            'individual_scenarios': all_results,
            'summary': self._generate_stress_summary(all_results),
            'worst_case_scenario': self._find_worst_case(all_results)
        }
```

#### 2. 蒙特卡洛压力测试

```python
class MonteCarloStressTest:
    """
    蒙特卡洛压力测试

    通过随机模拟生成压力情景
    """

    def __init__(self, n_simulations: int = 10000):
        self.n_simulations = n_simulations

    def run_monte_carlo_test(self, strategy_function,
                           return_distribution: pd.Series,
                           correlation_matrix: np.ndarray = None) -> Dict:
        """
        运行蒙特卡洛压力测试

        Args:
            strategy_function: 策略函数
            return_distribution: 收益率分布
            correlation_matrix: 相关性矩阵

        Returns:
            蒙特卡洛测试结果
        """
        simulation_results = []

        for i in range(self.n_simulations):
            # 生成随机收益率路径
            simulated_returns = self._generate_return_path(
                return_distribution, correlation_matrix
            )

            # 在模拟路径上运行策略
            try:
                result = strategy_function(simulated_returns)
                simulation_results.append(result)
            except Exception as e:
                logger.warning(f"模拟{i}失败: {e}")
                continue

        # 分析模拟结果
        return self._analyze_simulation_results(simulation_results)

    def _generate_return_path(self, distribution: pd.Series,
                            correlation_matrix: np.ndarray = None) -> pd.Series:
        """
        生成随机收益率路径
        """
        n_days = 252  # 一年交易日
        returns = np.random.normal(
            loc=distribution.mean(),
            scale=distribution.std(),
            size=n_days
        )

        return pd.Series(returns)

    def _analyze_simulation_results(self, results: List[Dict]) -> Dict:
        """
        分析模拟结果
        """
        if not results:
            return {'error': '没有有效的模拟结果'}

        # 提取关键指标
        final_returns = [r['total_return'] for r in results]
        max_drawdowns = [r['max_drawdown'] for r in results]
        sharpe_ratios = [r['sharpe_ratio'] for r in results]

        return {
            'simulation_count': len(results),
            'return_statistics': {
                'mean': np.mean(final_returns),
                'std': np.std(final_returns),
                'min': np.min(final_returns),
                'max': np.max(final_returns),
                'percentile_5': np.percentile(final_returns, 5),
                'percentile_95': np.percentile(final_returns, 95)
            },
            'drawdown_statistics': {
                'mean': np.mean(max_drawdowns),
                'std': np.std(max_drawdowns),
                'max': np.max(max_drawdowns),
                'percentile_95': np.percentile(max_drawdowns, 95)
            },
            'sharpe_statistics': {
                'mean': np.mean(sharpe_ratios),
                'std': np.std(sharpe_ratios),
                'min': np.min(sharpe_ratios)
            },
            'probability_metrics': {
                'prob_positive_return': np.mean(np.array(final_returns) > 0),
                'prob_loss_greater_than_20%': np.mean(np.array(final_returns) < -0.2),
                'prob_sharpe_greater_than_1': np.mean(np.array(sharpe_ratios) > 1)
            }
        }
```

## 📈 风险调整后收益指标

### 夏普比率的深度分析

#### 1. 滚动夏普比率

```python
def calculate_rolling_sharpe(self, equity_curve: pd.Series,
                           window: int = 252,
                           risk_free_rate: float = 0.03) -> pd.Series:
    """
    计算滚动夏普比率

    Args:
        equity_curve: 净值曲线
        window: 滚动窗口（默认一年）
        risk_free_rate: 无风险利率

    Returns:
        滚动夏普比率序列
    """
    daily_returns = equity_curve.pct_change().dropna()

    # 滚动计算
    rolling_return = daily_returns.rolling(window=window).mean() * 252
    rolling_vol = daily_returns.rolling(window=window).std() * np.sqrt(252)

    # 滚动夏普比率
    rolling_sharpe = (rolling_return - risk_free_rate) / rolling_vol

    return rolling_sharpe

def analyze_sharpe_stability(self, rolling_sharpe: pd.Series) -> Dict:
    """
    分析夏普比率稳定性
    """
    sharpe_stats = {
        'mean': rolling_sharpe.mean(),
        'std': rolling_sharpe.std(),
        'min': rolling_sharpe.min(),
        'max': rolling_sharpe.max(),
        'current': rolling_sharpe.iloc[-1]
    }

    # 稳定性评估
    stability_ratio = sharpe_stats['mean'] / sharpe_stats['std'] if sharpe_stats['std'] > 0 else 0

    # 夏普比率分布
    positive_periods = (rolling_sharpe > 0).mean()

    return {
        'sharpe_statistics': sharpe_stats,
        'stability_ratio': stability_ratio,
        'positive_sharpe_ratio': positive_periods,
        'stability_assessment': self._assess_stability(stability_ratio, positive_periods)
    }

def _assess_stability(self, stability_ratio: float, positive_ratio: float) -> str:
    """
    评估夏普比率稳定性
    """
    if stability_ratio > 2 and positive_ratio > 0.8:
        return "非常稳定"
    elif stability_ratio > 1.5 and positive_ratio > 0.7:
        return "稳定"
    elif stability_ratio > 1 and positive_ratio > 0.6:
        return "中等稳定"
    else:
        return "不稳定"
```

#### 2. 不同市场环境下的夏普比率

```python
def calculate_regime_sharpe(self, equity_curve: pd.Series,
                          market_regimes: pd.Series) -> Dict:
    """
    计算不同市场环境下的夏普比率

    Args:
        equity_curve: 净值曲线
        market_regimes: 市场环境标签

    Returns:
        分环境夏普比率
    """
    daily_returns = equity_curve.pct_change().dropna()

    # 确保索引对齐
    aligned_returns, aligned_regimes = daily_returns.align(market_regimes, join='inner')

    regime_sharpes = {}
    for regime in aligned_regimes.unique():
        if pd.isna(regime):
            continue

        regime_returns = aligned_returns[aligned_regimes == regime]

        if len(regime_returns) > 30:  # 至少30个交易日
            annual_return = regime_returns.mean() * 252
            annual_vol = regime_returns.std() * np.sqrt(252)
            sharpe = annual_return / annual_vol if annual_vol > 0 else 0

            regime_sharpes[regime] = {
                'sharpe_ratio': sharpe,
                'annual_return': annual_return,
                'annual_volatility': annual_vol,
                'period_count': len(regime_returns)
            }

    return regime_sharpes
```

### 卡尔玛比率 (Calmar Ratio)

```python
def calculate_calmar_ratio(self, equity_curve: pd.Series) -> float:
    """
    计算卡尔玛比率

    公式：卡尔玛比率 = 年化收益率 / 最大回撤
    """
    annual_return = self.calculate_annual_return(equity_curve)
    max_dd_result = self.calculate_max_drawdown(equity_curve)
    max_drawdown = abs(max_dd_result['max_drawdown'])

    calmar_ratio = annual_return / max_drawdown if max_drawdown > 0 else float('inf')

    return calmar_ratio

def evaluate_calmar_ratio(self, calmar_ratio: float) -> Dict:
    """
    评估卡尔玛比率
    """
    if calmar_ratio > 3:
        level = "极佳"
        description = "风险调整后收益非常优秀"
    elif calmar_ratio > 2:
        level = "优秀"
        description = "风险调整后收益很好"
    elif calmar_ratio > 1:
        level = "良好"
        description = "风险调整后收益较好"
    elif calmar_ratio > 0.5:
        level = "一般"
        description = "风险调整后收益一般"
    else:
        level = "较差"
        description = "风险调整后收益较差"

    return {
        'calmar_ratio': calmar_ratio,
        'performance_level': level,
        'description': description
    }
```

## 📊 综合风险评估

### 风险收益特征分析

```python
def comprehensive_risk_return_analysis(self, backtest_results: Dict) -> Dict:
    """
    综合风险收益分析

    整合所有风险和收益指标进行综合评估
    """
    equity_curve = backtest_results['equity_curve']
    trades = backtest_results['trades']

    # 收益指标
    return_metrics = {
        'total_return': self.calculate_total_return(equity_curve),
        'annual_return': self.calculate_annual_return(equity_curve),
        'monthly_returns': self._calculate_monthly_returns(equity_curve)
    }

    # 风险指标
    risk_metrics = {
        'max_drawdown': self.calculate_max_drawdown(equity_curve),
        'volatility': self.calculate_volatility(equity_curve),
        'sharpe_ratio': self.calculate_sharpe_ratio(equity_curve),
        'calmar_ratio': self.calculate_calmar_ratio(equity_curve)
    }

    # 交易指标
    trade_metrics = {
        'win_rate': self.calculate_win_rate(trades),
        'profit_loss_ratio': self.calculate_profit_loss_ratio(trades),
        'trading_frequency': self.analyze_trading_frequency(trades)
    }

    # 综合评分
    overall_score = self._calculate_overall_score(return_metrics, risk_metrics, trade_metrics)

    return {
        'return_metrics': return_metrics,
        'risk_metrics': risk_metrics,
        'trade_metrics': trade_metrics,
        'overall_score': overall_score,
        'investment_recommendation': self._generate_investment_recommendation(overall_score)
    }

def _calculate_overall_score(self, return_metrics: Dict,
                           risk_metrics: Dict,
                           trade_metrics: Dict) -> Dict:
    """
    计算综合评分
    """
    # 收益评分 (40%)
    return_score = min(return_metrics['annual_return'] / 0.15, 1.0) * 40  # 15%年化为满分

    # 风险评分 (35%)
    sharpe_score = min(risk_metrics['sharpe_ratio'] / 2.0, 1.0) * 20  # 夏普比率2为满分
    drawdown_score = max(0, (0.2 - abs(risk_metrics['max_drawdown'])) / 0.2) * 15  # 最大回撤20%为0分

    # 交易评分 (25%)
    win_rate_score = trade_metrics['win_rate'] * 15  # 胜率满分15%
    frequency_score = min(trade_metrics['trading_frequency']['trading_frequency'] / 12, 1.0) * 10  # 年化12次交易为满分

    total_score = return_score + sharpe_score + drawdown_score + win_rate_score + frequency_score

    return {
        'total_score': total_score,
        'return_score': return_score,
        'risk_score': sharpe_score + drawdown_score,
        'trade_score': win_rate_score + frequency_score,
        'grade': self._get_grade(total_score)
    }

def _get_grade(self, score: float) -> str:
    """
    根据评分给出等级
    """
    if score >= 85:
        return "A+"
    elif score >= 80:
        return "A"
    elif score >= 75:
        return "B+"
    elif score >= 70:
        return "B"
    elif score >= 65:
        return "C+"
    elif score >= 60:
        return "C"
    elif score >= 55:
        return "D+"
    elif score >= 50:
        return "D"
    else:
        return "F"
```

## 📝 总结

### 性能指标体系特点

1. **全面性**：涵盖收益、风险、交易等多个维度
2. **标准化**：采用行业标准的计算方法
3. **实用性**：每个指标都有明确的经济含义和应用场景
4. **可比性**：便于不同策略之间的横向比较

### 风险控制机制优势

1. **多层次**：从事前、事中、事后三个层面进行风险控制
2. **动态化**：根据市场环境和策略表现动态调整
3. **量化化**：所有风险控制都有明确的量化标准
4. **可执行**：风险控制措施具体可操作

### 改进方向

1. **指标完善**：增加更多相对指标和流动性指标
2. **模型优化**：引入机器学习方法优化风险预测
3. **实时化**：提高风险监控的实时性和准确性
4. **自动化**：实现风险控制的自动化执行

这个性能指标和风险控制体系为sector ETF轮动策略提供了全面的风险管理框架，有助于策略的稳健运行和持续优化。