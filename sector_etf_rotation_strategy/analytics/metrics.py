"""
高级回测评估指标计算模块

包含收益类、风险类、风险调整收益类指标的计算
"""

import pandas as pd
import numpy as np
from typing import Dict, Optional, Tuple
from scipy import stats


class PerformanceMetrics:
    """回测性能指标计算类"""

    def __init__(self, equity_curve: pd.Series, benchmark_curve: Optional[pd.Series] = None, 
                 risk_free_rate: float = 0.03):
        """
        初始化性能指标计算器

        Args:
            equity_curve: 策略净值序列（datetime index）
            benchmark_curve: 基准净值序列（可选，datetime index）
            risk_free_rate: 无风险年化收益率（默认3%）
        """
        self.equity_curve = equity_curve.sort_index()
        self.benchmark_curve = benchmark_curve.sort_index() if benchmark_curve is not None else None
        self.risk_free_rate = risk_free_rate
        self.trading_days_per_year = 252
        
        # 计算日收益率
        self.daily_returns = equity_curve.pct_change().dropna()
        self.excess_returns = self.daily_returns - risk_free_rate / self.trading_days_per_year
        
        if self.benchmark_curve is not None:
            self.benchmark_returns = benchmark_curve.pct_change().dropna()
            # 对齐日期
            common_dates = self.daily_returns.index.intersection(self.benchmark_returns.index)
            self.daily_returns_aligned = self.daily_returns.loc[common_dates]
            self.benchmark_returns_aligned = self.benchmark_returns.loc[common_dates]
            self.active_returns = self.daily_returns_aligned - self.benchmark_returns_aligned
        else:
            self.benchmark_returns = None
            self.benchmark_returns_aligned = None
            self.active_returns = None

    # ==================== 收益类指标 ====================
    
    def cagr(self) -> float:
        """年化复合增长率 (Compound Annual Growth Rate)"""
        start_value = self.equity_curve.iloc[0]
        end_value = self.equity_curve.iloc[-1]
        num_years = len(self.daily_returns) / self.trading_days_per_year
        
        if start_value <= 0 or num_years <= 0:
            return 0.0
        
        return (end_value / start_value) ** (1 / num_years) - 1

    def total_return(self) -> float:
        """总收益率"""
        start_value = self.equity_curve.iloc[0]
        end_value = self.equity_curve.iloc[-1]
        return (end_value - start_value) / start_value

    def annual_volatility(self) -> float:
        """年化波动率"""
        return self.daily_returns.std() * np.sqrt(self.trading_days_per_year)

    def annual_downside_volatility(self, threshold: float = 0.0) -> float:
        """年化下行波动率（半标准差）"""
        downside_returns = self.daily_returns[self.daily_returns < threshold]
        return downside_returns.std() * np.sqrt(self.trading_days_per_year)

    # ==================== 风险类指标 ====================

    def max_drawdown(self) -> float:
        """最大回撤"""
        cummax = self.equity_curve.cummax()
        drawdown = (self.equity_curve - cummax) / cummax
        return drawdown.min()

    def average_drawdown(self) -> float:
        """平均回撤"""
        cummax = self.equity_curve.cummax()
        drawdown = (self.equity_curve - cummax) / cummax
        return drawdown[drawdown < 0].mean()

    def drawdown_duration_stats(self) -> Dict[str, float]:
        """回撤持续时间统计"""
        cummax = self.equity_curve.cummax()
        underwater = (self.equity_curve - cummax) / cummax
        
        # 识别回撤周期
        durations = []
        current_duration = 0
        
        for value in underwater:
            if value < 0:
                current_duration += 1
            else:
                if current_duration > 0:
                    durations.append(current_duration)
                current_duration = 0
        
        if durations:
            return {
                'avg_duration': np.mean(durations),
                'max_duration': np.max(durations),
                'count': len(durations)
            }
        return {'avg_duration': 0, 'max_duration': 0, 'count': 0}

    def value_at_risk(self, confidence: float = 0.95) -> float:
        """风险价值 (Value at Risk) - 历史模拟法"""
        return np.percentile(self.daily_returns, (1 - confidence) * 100) * np.sqrt(self.trading_days_per_year)

    def expected_shortfall(self, confidence: float = 0.95) -> float:
        """预期亏损 (Expected Shortfall / CVaR)"""
        var = self.value_at_risk(confidence)
        # 取分位数以下的平均值
        below_var = self.daily_returns[self.daily_returns <= np.percentile(self.daily_returns, (1 - confidence) * 100)]
        return below_var.mean() * np.sqrt(self.trading_days_per_year)

    def skewness(self) -> float:
        """偏度"""
        return self.daily_returns.skew()

    def kurtosis(self) -> float:
        """峰度"""
        return self.daily_returns.kurtosis()

    # ==================== 风险调整收益指标 ====================

    def sharpe_ratio(self) -> float:
        """夏普比率"""
        if self.excess_returns.std() == 0:
            return 0.0
        return np.sqrt(self.trading_days_per_year) * self.excess_returns.mean() / self.excess_returns.std()

    def sortino_ratio(self, threshold: float = 0.0) -> float:
        """索提诺比率（关注下行风险）"""
        excess_returns = self.daily_returns - threshold / self.trading_days_per_year
        downside_returns = excess_returns[excess_returns < 0]
        
        if downside_returns.std() == 0:
            return 0.0
        
        downside_volatility = downside_returns.std() * np.sqrt(self.trading_days_per_year)
        excess_annual_return = excess_returns.mean() * self.trading_days_per_year
        
        return excess_annual_return / downside_volatility if downside_volatility > 0 else 0.0

    def calmar_ratio(self) -> float:
        """卡玛比率 (CAGR / |MaxDD|)"""
        max_dd = abs(self.max_drawdown())
        if max_dd == 0:
            return 0.0
        return self.cagr() / max_dd

    def martin_ratio(self) -> float:
        """马丁比率 (CAGR / UlcerIndex)"""
        ulcer_index = self._ulcer_index()
        if ulcer_index == 0:
            return 0.0
        return self.cagr() / ulcer_index

    def _ulcer_index(self) -> float:
        """溃疡指数 (Ulcer Index)"""
        cummax = self.equity_curve.cummax()
        r = (self.equity_curve - cummax) / cummax * 100  # 转换为百分比
        return np.sqrt((r[r < 0] ** 2).mean()) / 100  # 转换回小数

    def omega_ratio(self, threshold: float = 0.0) -> float:
        """奥美加比率"""
        excess = self.daily_returns - threshold / self.trading_days_per_year
        
        gains = excess[excess > 0].sum()
        losses = abs(excess[excess < 0].sum())
        
        if losses == 0:
            return 0.0 if gains == 0 else np.inf
        
        return gains / losses

    # ==================== 基准相关指标 ====================

    def beta(self) -> float:
        """贝塔系数（相对基准）"""
        if self.benchmark_returns_aligned is None or len(self.benchmark_returns_aligned) < 2:
            return 0.0
        
        covariance = np.cov(self.active_returns, self.benchmark_returns_aligned)[0, 1]
        benchmark_variance = np.var(self.benchmark_returns_aligned)
        
        if benchmark_variance == 0:
            return 0.0
        
        return covariance / benchmark_variance

    def alpha(self) -> float:
        """阿尔法（相对基准的超额收益）"""
        if self.benchmark_returns_aligned is None:
            return 0.0
        
        strategy_return = self.cagr()
        benchmark_return = (self.benchmark_curve.iloc[-1] / self.benchmark_curve.iloc[0]) ** (1 / (len(self.benchmark_returns) / self.trading_days_per_year)) - 1
        
        beta = self.beta()
        
        return strategy_return - (self.risk_free_rate + beta * (benchmark_return - self.risk_free_rate))

    def r_squared(self) -> float:
        """R平方（拟合度）"""
        if self.benchmark_returns_aligned is None or len(self.benchmark_returns_aligned) < 2:
            return 0.0
        
        correlation = np.corrcoef(self.active_returns, self.benchmark_returns_aligned)[0, 1]
        return correlation ** 2

    def tracking_error(self) -> float:
        """跟踪误差（主动风险）"""
        if self.active_returns is None:
            return 0.0
        
        return self.active_returns.std() * np.sqrt(self.trading_days_per_year)

    def information_ratio(self) -> float:
        """信息比率 (主动收益年化 / 主动风险)"""
        if self.active_returns is None:
            return 0.0
        
        tracking_error = self.tracking_error()
        if tracking_error == 0:
            return 0.0
        
        active_return = self.active_returns.mean() * self.trading_days_per_year
        return active_return / tracking_error

    # ==================== 交易相关指标 ====================

    def time_in_market(self, positions_by_day: Optional[pd.Series] = None) -> float:
        """时间暴露率 (有持仓的天数比例)"""
        if positions_by_day is None:
            return 1.0
        
        days_with_positions = (positions_by_day > 0).sum()
        total_days = len(positions_by_day)
        
        return days_with_positions / total_days if total_days > 0 else 0.0

    def turnover_rate(self, daily_positions: Optional[list] = None) -> float:
        """换手率 (建议从交易记录计算)"""
        if not daily_positions or len(daily_positions) < 2:
            return 0.0
        
        turnover_sum = 0
        for i in range(1, len(daily_positions)):
            prev_positions = daily_positions[i - 1]
            curr_positions = daily_positions[i]
            
            # 统计变化的头寸
            all_codes = set(prev_positions.keys()) | set(curr_positions.keys())
            
            for code in all_codes:
                prev_qty = prev_positions.get(code, {}).get('quantity', 0)
                curr_qty = curr_positions.get(code, {}).get('quantity', 0)
                
                turnover_sum += abs(curr_qty - prev_qty)
        
        return turnover_sum / len(daily_positions) if daily_positions else 0.0

    # ==================== 综合统计 ====================

    def get_all_metrics(self) -> Dict[str, float]:
        """获取所有指标"""
        metrics = {
            # 收益指标
            'CAGR': self.cagr(),
            'Total_Return': self.total_return(),
            'Annual_Volatility': self.annual_volatility(),
            'Annual_Downside_Vol': self.annual_downside_volatility(),
            
            # 风险指标
            'Max_Drawdown': self.max_drawdown(),
            'Average_Drawdown': self.average_drawdown(),
            'VaR_95': self.value_at_risk(0.95),
            'VaR_99': self.value_at_risk(0.99),
            'ES_95': self.expected_shortfall(0.95),
            'ES_99': self.expected_shortfall(0.99),
            'Skewness': self.skewness(),
            'Kurtosis': self.kurtosis(),
            
            # 风险调整收益
            'Sharpe_Ratio': self.sharpe_ratio(),
            'Sortino_Ratio': self.sortino_ratio(),
            'Calmar_Ratio': self.calmar_ratio(),
            'Martin_Ratio': self.martin_ratio(),
            'Omega_Ratio': self.omega_ratio(),
            
            # 基准相关
            'Beta': self.beta(),
            'Alpha': self.alpha(),
            'R_Squared': self.r_squared(),
            'Tracking_Error': self.tracking_error(),
            'Information_Ratio': self.information_ratio(),
        }
        
        # 添加回撤持续时间统计
        duration_stats = self.drawdown_duration_stats()
        metrics.update({
            'Avg_Drawdown_Duration': duration_stats['avg_duration'],
            'Max_Drawdown_Duration': duration_stats['max_duration'],
        })
        
        return metrics

    # ==================== 滚动指标 ====================

    def rolling_cagr(self, window: int = 252) -> pd.Series:
        """滚动年化收益率"""
        def calculate_cagr(prices):
            if len(prices) < 2 or prices.iloc[0] <= 0:
                return np.nan
            start = prices.iloc[0]
            end = prices.iloc[-1]
            years = len(prices) / self.trading_days_per_year
            return (end / start) ** (1 / years) - 1 if years > 0 else np.nan
        
        return self.equity_curve.rolling(window=window).apply(calculate_cagr, raw=False)

    def rolling_volatility(self, window: int = 252) -> pd.Series:
        """滚动波动率"""
        return self.daily_returns.rolling(window=window).std() * np.sqrt(self.trading_days_per_year)

    def rolling_sharpe_ratio(self, window: int = 252) -> pd.Series:
        """滚动夏普比率"""
        excess_rolling = self.excess_returns.rolling(window=window)
        rolling_mean = excess_rolling.mean() * self.trading_days_per_year
        rolling_std = excess_rolling.std() * np.sqrt(self.trading_days_per_year)
        
        return rolling_mean / rolling_std

    def rolling_calmar_ratio(self, window: int = 252) -> pd.Series:
        """滚动卡玛比率"""
        rolling_cagr = self.rolling_cagr(window=window)
        
        def rolling_max_dd(prices):
            if len(prices) < 2:
                return 0.0
            cummax = prices.cummax()
            dd = (prices - cummax) / cummax
            return dd.min()
        
        rolling_max_dd_series = self.equity_curve.rolling(window=window).apply(rolling_max_dd, raw=False)
        
        return rolling_cagr / (abs(rolling_max_dd_series) + 1e-8)
