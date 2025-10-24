"""
RSRS择时系统

基于阻力支撑相对强度的市场择时模块。
核心算法：OLS回归 -> Z-score标准化 -> 双重确认机制生成信号

参考：光大证券2017年研报《基于阻力支撑相对强度的市场择时》
"""

import pandas as pd
import numpy as np
from sklearn.linear_model import LinearRegression
from typing import Tuple


class RsrsScorer:
    """
    RSRS择时系统

    核心功能：计算RSRS指标、生成择时信号（BUY/SELL/KEEP）、双重确认机制

    支持两种指标类型：
        - modified: 修正标准分 (Z-score × R²)
        - right_skew: 右偏标准分 (Z-score × R² × β) - 推荐使用

    主要方法：
        - calculate_rsrs_score(): 计算RSRS得分及来源变量（z-score, r², beta）
        - generate_signal(): 生成择时信号（BUY/SELL/KEEP）

    使用示例：
        >>> scorer = RsrsScorer(indicator_type='right_skew', rsrs_window=18, threshold=0.7)
        >>> result = scorer.calculate_rsrs_score(high_prices, low_prices)
        >>> rsrs_scores = result['rsrs_scores']  # 最终RSRS得分序列
        >>> z_scores = result['z_scores']       # Z-score标准化序列
        >>> r_squareds = result['r_squareds']   # R²拟合度序列
        >>> betas = result['betas']             # OLS回归斜率序列
        >>> signal = scorer.generate_signal(close_prices, high_prices, low_prices)
    """

    def __init__(
        self,
        indicator_type: str = "right_skew",
        rsrs_window: int = 18,
        zscore_window: int = 600,
        ma_window: int = 20,
        ma_diff_days: int = 5,
        threshold: float = 0.7,
        min_periods: int = None,
    ):
        """
        初始化RSRS择时器

        Args:
            indicator_type: 指标类型，'modified'（修正标准分）或'right_skew'（右偏标准分，默认）
            rsrs_window: RSRS回归窗口（默认18）
            zscore_window: Z-score窗口（默认600）
            ma_window: 均线窗口（默认20）
            ma_diff_days: 均线比较天数（默认5）
            threshold: 信号阈值（默认0.7）
            min_periods: Z-score计算的最小周期数。None表示使用zscore_window（标准实现），
                        1表示立即开始计算（当前默认行为，保持向后兼容）
        """
        if indicator_type not in ["modified", "right_skew"]:
            raise ValueError("indicator_type必须为'modified'或'right_skew'")
        if rsrs_window <= 0 or zscore_window <= 0 or ma_window <= 0:
            raise ValueError("窗口参数必须为正数")
        if ma_diff_days <= 0 or threshold <= 0:
            raise ValueError("均线比较天数和阈值必须为正数")

        # 设置min_periods，保持向后兼容性
        if min_periods is None:
            # 保持向后兼容：默认使用1（立即开始计算）
            min_periods = 1
        elif min_periods < 0:
            raise ValueError("min_periods必须为非负数")

        self.indicator_type = indicator_type
        self.rsrs_window = rsrs_window
        self.zscore_window = zscore_window
        self.ma_window = ma_window
        self.ma_diff_days = ma_diff_days
        self.threshold = threshold
        self.min_periods = min_periods

    def _ols_regression(self, x: np.ndarray, y: np.ndarray) -> Tuple[float, float]:
        """
        执行OLS线性回归

        Args:
            x: 自变量（最低价）
            y: 因变量（最高价）

        Returns:
            Tuple[float, float]: (斜率, R²)
        """
        # 检查并处理NaN值
        valid_mask = ~(np.isnan(x) | np.isnan(y))

        if not valid_mask.any():
            # 如果没有有效数据，返回NaN
            return np.nan, np.nan

        if valid_mask.sum() < 2:
            # 如果有效数据点少于2个，无法进行回归，返回NaN
            return np.nan, np.nan

        # 过滤掉NaN值
        x_clean = x[valid_mask]
        y_clean = y[valid_mask]

        x = x_clean.reshape(-1, 1)
        lr = LinearRegression()
        lr.fit(x, y_clean)
        slope = lr.coef_[0]
        r_squared = lr.score(x, y_clean)
        return slope, r_squared

    def _calculate_zscore(self, series: pd.Series, window: int) -> pd.Series:
        """
        计算滚动Z-score标准分

        公式：Z-score = (当前值 - 均值) / 标准差

        Args:
            series: 需要计算Z-score的序列
            window: 滚动窗口大小

        Returns:
            pd.Series: Z-score序列
        """
        # 使用实际可用的数据窗口（如果数据不足window天）
        actual_window = min(window, len(series))
        # 使用配置的min_periods参数
        actual_min_periods = min(self.min_periods, actual_window)

        rolling_mean = series.rolling(window=actual_window, min_periods=actual_min_periods).mean()
        rolling_std = series.rolling(window=actual_window, min_periods=actual_min_periods).std()

        # 避免除以0
        rolling_std = rolling_std.replace(0, np.nan)
        zscore = (series - rolling_mean) / rolling_std

        return zscore

    def calculate_rsrs_score(
        self, high_prices: pd.Series, low_prices: pd.Series
    ) -> dict:
        """
        计算RSRS得分序列及其来源变量

        步骤：滚动OLS回归 -> 斜率 -> Z-score -> 得分

        根据指标类型计算：
            - modified: 修正标准分 = Z-score × R²
            - right_skew: 右偏标准分 = Z-score × R² × β

        Args:
            high_prices: 最高价序列
            low_prices: 最低价序列

        Returns:
            dict: 包含以下键值的字典：
                - 'rsrs_scores': pd.Series, 最终RSRS得分序列
                - 'z_scores': pd.Series, Z-score标准化序列
                - 'r_squareds': pd.Series, R²拟合度序列
                - 'betas': pd.Series, OLS回归斜率序列

        Raises:
            ValueError: 数据长度不足时
        """
        if len(high_prices) != len(low_prices):
            raise ValueError("最高价和最低价序列长度必须相同")
        if len(high_prices) < self.rsrs_window:
            raise ValueError(
                f"数据不足：需要至少 {self.rsrs_window} 天数据，"
                f"当前只有 {len(high_prices)} 天"
            )

        slopes = []
        r_squareds = []

        # 滚动计算OLS回归
        for i in range(len(high_prices)):
            if i < self.rsrs_window - 1:
                slopes.append(np.nan)
                r_squareds.append(np.nan)
            else:
                window_low = low_prices.iloc[i - self.rsrs_window + 1 : i + 1].values
                window_high = high_prices.iloc[i - self.rsrs_window + 1 : i + 1].values
                slope, r_squared = self._ols_regression(window_low, window_high)
                slopes.append(slope)
                r_squareds.append(r_squared)

        slope_series = pd.Series(slopes, index=high_prices.index)
        r_squared_series = pd.Series(r_squareds, index=high_prices.index)

        # 计算Z-score
        zscore_series = self._calculate_zscore(slope_series, self.zscore_window)
        
        # 根据指标类型计算最终RSRS得分
        if self.indicator_type == "modified":
            # 修正标准分：Z-score × R²
            rsrs_scores = zscore_series * r_squared_series
        else:  # right_skew
            # 右偏标准分：Z-score × R² × β
            rsrs_scores = zscore_series * r_squared_series * slope_series

        # 返回所有来源变量
        return {
            'rsrs_scores': rsrs_scores,
            'z_scores': zscore_series,
            'r_squareds': r_squared_series,
            'betas': slope_series
        }

    def generate_signal(
        self,
        close_prices: pd.Series,
        high_prices: pd.Series,
        low_prices: pd.Series,
    ) -> str:
        """
        生成择时信号

        信号规则：
            - BUY: RSRS > threshold 且 均线上升（双重确认）
            - SELL: RSRS < -threshold（单一确认，快速止损）
            - KEEP: 其他情况

        Args:
            close_prices: 收盘价序列
            high_prices: 最高价序列
            low_prices: 最低价序列

        Returns:
            str: 交易信号 ("BUY", "SELL", "KEEP")

        Raises:
            ValueError: 数据不足时
        """
        # 计算RSRS得分
        rsrs_result = self.calculate_rsrs_score(high_prices, low_prices)
        rsrs_scores = rsrs_result['rsrs_scores']

        # 使用新的批量方法生成信号序列，取最后一个
        signals = self.generate_signals(rsrs_scores, close_prices)

        return signals.iloc[-1]

    def generate_signals(
        self,
        rsrs_scores: pd.Series,
        close_prices: pd.Series
    ) -> pd.Series:
        """
        基于RSRS得分序列和收盘价序列生成交易信号序列

        这个方法将信号生成逻辑抽象出来，可以批量生成信号序列，
        避免重复计算RSRS得分

        Args:
            rsrs_scores: RSRS得分序列
            close_prices: 收盘价序列

        Returns:
            pd.Series: 交易信号序列，索引与输入序列一致

        Raises:
            ValueError: 数据长度不匹配时
        """
        if len(rsrs_scores) != len(close_prices):
            raise ValueError("RSRS得分序列和收盘价序列长度必须相同")

        min_required = self.ma_window + self.ma_diff_days
        if len(close_prices) < min_required:
            raise ValueError(
                f"数据不足：需要至少 {min_required} 天数据，"
                f"当前只有 {len(close_prices)} 天"
            )

        # 预计算均线
        ma_series = close_prices.rolling(window=self.ma_window).mean()

        signals = []

        for i in range(len(close_prices)):
            if i < min_required - 1:
                # 前面数据不足，使用KEEP
                signals.append("KEEP")
                continue

            current_rsrs = rsrs_scores.iloc[i]

            if pd.isna(current_rsrs):
                signals.append("KEEP")
                continue

            # 获取当前均线和之前均线
            current_ma = ma_series.iloc[i]
            before_ma = ma_series.iloc[i - self.ma_diff_days]

            # 生成信号
            if current_rsrs > self.threshold and current_ma > before_ma:
                signals.append("BUY")
            elif current_rsrs < -self.threshold:
                signals.append("SELL")
            else:
                signals.append("KEEP")

        return pd.Series(signals, index=close_prices.index)

