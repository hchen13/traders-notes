"""
背驰分析器 - 缠论背驰理论
Divergence Analyzer - Divergence Theory of Interweaving Theory

实现缠论中的背驰识别和分析，包括趋势背驰和盘整背驰
"""

import numpy as np
import pandas as pd
import talib
from typing import List, Tuple, Optional, Dict
from dataclasses import dataclass
from enum import Enum

from .fractals import Stroke
from .segments import Segment
from .centers import Center, Trend


class DivergenceType(Enum):
    """背驰类型枚举"""
    TREND = "trend"           # 趋势背驰
    CONSOLIDATION = "consolidation"  # 盘整背驰
    MACD = "macd"             # MACD背驰
    NONE = "none"             # 无背驰


class DivergenceDirection(Enum):
    """背驰方向枚举"""
    BULLISH = "bullish"       # 看涨背驰（底背驰）
    BEARISH = "bearish"       # 看跌背驰（顶背驰）


@dataclass
class DivergenceSignal:
    """背驰信号数据结构"""
    index: int                    # 背驰发生位置
    divergence_type: DivergenceType  # 背驰类型
    direction: DivergenceDirection   # 背驰方向
    strength: float               # 背驰强度
    price_high: float             # 价格高点
    price_low: float              # 价格低点
    indicator_value: float        # 指标值
    confirmation: bool            # 是否确认
    segments_involved: List[int]  # 涉及的线段索引


@dataclass
class TrendStrength:
    """趋势强度数据结构"""
    index: int                # 计算位置
    strength_value: float     # 趋势强度值
    direction: str           # 方向：'up' 或 'down'
    area: float              # 均线围成的面积
    duration: int            # 持续时间


class DivergenceAnalyzer:
    """
    背驰分析器

    实现缠论中的背驰识别和分析：
    - 趋势背驰：发生在明确趋势中的背驰
    - 盘整背驰：在盘整中利用类似背驰的判断方法
    - MACD背驰：基于MACD指标的背驰识别
    - 趋势力度计算：基于均线围成的面积
    """

    def __init__(self, fast_period: int = 12, slow_period: int = 26, signal_period: int = 9):
        self.fast_period = fast_period
        self.slow_period = slow_period
        self.signal_period = signal_period
        self.divergence_signals: List[DivergenceSignal] = []
        self.trend_strengths: List[TrendStrength] = []

    def calculate_macd(self, df: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        计算MACD指标

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据，必须包含close列

        Returns:
        --------
        Tuple[np.ndarray, np.ndarray, np.ndarray]
            (MACD线, 信号线, 柱状图)
        """
        close_prices = df['close'].values

        macd, signal, histogram = talib.MACD(
            close_prices,
            fastperiod=self.fast_period,
            slowperiod=self.slow_period,
            signalperiod=self.signal_period
        )

        return macd, signal, histogram

    def calculate_trend_strength(self, df: pd.DataFrame, short_ma: int = 5, long_ma: int = 20) -> List[TrendStrength]:
        """
        计算趋势力度（缠中说禅趋势力度）

        趋势力度定义：前一"吻"的结束与后一"吻"开始由短线均线与长期均线相交所形成的面积

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        short_ma : int
            短期均线周期
        long_ma : int
            长期均线周期

        Returns:
        --------
        List[TrendStrength]
            趋势强度列表
        """
        close_prices = df['close'].values

        # 计算均线
        short_ma_values = talib.SMA(close_prices, timeperiod=short_ma)
        long_ma_values = talib.SMA(close_prices, timeperiod=long_ma)

        # 寻找均线交叉点（吻）
        kisses = self._find_ma_kisses(short_ma_values, long_ma_values)

        trend_strengths = []
        for i in range(len(kisses) - 1):
            current_kiss = kisses[i]
            next_kiss = kisses[i + 1]

            # 计算两个吻之间的面积
            area = self._calculate_ma_area(
                short_ma_values, long_ma_values,
                current_kiss['index'], next_kiss['index']
            )

            # 确定方向
            direction = self._determine_trend_direction(
                close_prices, current_kiss['index'], next_kiss['index']
            )

            strength = TrendStrength(
                index=next_kiss['index'],
                strength_value=area,
                direction=direction,
                area=area,
                duration=next_kiss['index'] - current_kiss['index']
            )

            trend_strengths.append(strength)

        self.trend_strengths = trend_strengths
        return trend_strengths

    def _find_ma_kisses(self, short_ma: np.ndarray, long_ma: np.ndarray) -> List[Dict]:
        """
        寻找均线交叉点（吻）

        Parameters:
        -----------
        short_ma : np.ndarray
            短期均线值
        long_ma : np.ndarray
            长期均线值

        Returns:
        --------
        List[Dict]
            交叉点列表
        """
        kisses = []

        for i in range(1, len(short_ma)):
            if np.isnan(short_ma[i]) or np.isnan(long_ma[i]):
                continue

            # 检查是否发生交叉
            prev_diff = short_ma[i-1] - long_ma[i-1]
            current_diff = short_ma[i] - long_ma[i]

            if prev_diff * current_diff < 0:  # 符号相反，表示交叉
                kisses.append({
                    'index': i,
                    'type': 'golden' if current_diff > 0 else 'death',
                    'price': short_ma[i]  # 近似价格
                })

        return kisses

    def _calculate_ma_area(self, short_ma: np.ndarray, long_ma: np.ndarray,
                          start_index: int, end_index: int) -> float:
        """
        计算两条均线之间的面积

        Parameters:
        -----------
        short_ma, long_ma : np.ndarray
            均线值
        start_index, end_index : int
            开始和结束索引

        Returns:
        --------
        float
            面积值
        """
        if start_index >= end_index or end_index >= len(short_ma):
            return 0.0

        area = 0.0
        for i in range(start_index, end_index):
            if not np.isnan(short_ma[i]) and not np.isnan(long_ma[i]):
                area += abs(short_ma[i] - long_ma[i])

        return area

    def _determine_trend_direction(self, prices: np.ndarray, start_index: int, end_index: int) -> str:
        """
        确定趋势方向

        Parameters:
        -----------
        prices : np.ndarray
            价格数据
        start_index, end_index : int
            开始和结束索引

        Returns:
        --------
        str
            趋势方向：'up' 或 'down'
        """
        if start_index >= end_index or end_index >= len(prices):
            return 'unknown'

        start_price = prices[start_index]
        end_price = prices[end_index]

        return 'up' if end_price > start_price else 'down'

    def identify_trend_divergence(self, df: pd.DataFrame, segments: List[Segment],
                                 trend: Trend) -> List[DivergenceSignal]:
        """
        识别趋势背驰

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        segments : List[Segment]
            线段列表
        trend : Trend
            当前趋势

        Returns:
        --------
        List[DivergenceSignal]
            背驰信号列表
        """
        if not trend.segments or len(trend.segments) < 2:
            return []

        divergence_signals = []

        # 计算MACD指标
        macd, signal, histogram = self.calculate_macd(df)

        # 计算趋势力度
        trend_strengths = self.calculate_trend_strength(df)

        # 寻找趋势中的背驰
        if trend.trend_type.value == 'up':
            # 寻找顶背驰
            signals = self._find_bearish_divergence(df, trend.segments, trend_strengths, macd)
            divergence_signals.extend(signals)
        elif trend.trend_type.value == 'down':
            # 寻找底背驰
            signals = self._find_bullish_divergence(df, trend.segments, trend_strengths, macd)
            divergence_signals.extend(signals)

        return divergence_signals

    def identify_consolidation_divergence(self, df: pd.DataFrame, segments: List[Segment],
                                        center: Center) -> List[DivergenceSignal]:
        """
        识别盘整背驰

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        segments : List[Segment]
            线段列表
        center : Center
            当前中枢

        Returns:
        --------
        List[DivergenceSignal]
            背驰信号列表
        """
        divergence_signals = []

        # 获取中枢相关的线段
        center_segments = self._get_segments_around_center(segments, center)

        if len(center_segments) < 3:
            return divergence_signals

        # 计算MACD指标
        macd, signal, histogram = self.calculate_macd(df)

        # 分析盘整背驰的三种情况
        signals = self._analyze_consolidation_divergence(df, center_segments, center, macd)
        divergence_signals.extend(signals)

        return divergence_signals

    def _find_bearish_divergence(self, df: pd.DataFrame, segments: List[Segment],
                               trend_strengths: List[TrendStrength], macd: np.ndarray) -> List[DivergenceSignal]:
        """
        寻找看跌背驰（顶背驰）

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        segments : List[Segment]
            线段列表
        trend_strengths : List[TrendStrength]
            趋势强度列表
        macd : np.ndarray
            MACD指标

        Returns:
        --------
        List[DivergenceSignal]
            看跌背驰信号列表
        """
        signals = []

        # 寻找连续的上涨线段
        up_segments = [s for s in segments if s.direction.value == 'up']

        for i in range(len(up_segments) - 1):
            current_segment = up_segments[i]
            next_segment = up_segments[i + 1]

            # 检查价格创新高但力度减弱
            if (next_segment.end_price > current_segment.end_price and
                i + 1 < len(trend_strengths) and i < len(trend_strengths)):

                current_strength = trend_strengths[i].strength_value
                next_strength = trend_strengths[i + 1].strength_value

                if next_strength < current_strength:
                    # 形成趋势力度背驰
                    divergence_strength = (current_strength - next_strength) / current_strength

                    signal = DivergenceSignal(
                        index=next_segment.end_index,
                        divergence_type=DivergenceType.TREND,
                        direction=DivergenceDirection.BEARISH,
                        strength=divergence_strength,
                        price_high=next_segment.end_price,
                        price_low=next_segment.low,
                        indicator_value=next_strength,
                        confirmation=False,
                        segments_involved=[i, i + 1]
                    )

                    signals.append(signal)

        # 检查MACD背驰
        macd_signals = self._find_macd_divergence(df, up_segments, macd, DivergenceDirection.BEARISH)
        signals.extend(macd_signals)

        return signals

    def _find_bullish_divergence(self, df: pd.DataFrame, segments: List[Segment],
                               trend_strengths: List[TrendStrength], macd: np.ndarray) -> List[DivergenceSignal]:
        """
        寻找看涨背驰（底背驰）

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        segments : List[Segment]
            线段列表
        trend_strengths : List[TrendStrength]
            趋势强度列表
        macd : np.ndarray
            MACD指标

        Returns:
        --------
        List[DivergenceSignal]
            看涨背驰信号列表
        """
        signals = []

        # 寻找连续的下跌线段
        down_segments = [s for s in segments if s.direction.value == 'down']

        for i in range(len(down_segments) - 1):
            current_segment = down_segments[i]
            next_segment = down_segments[i + 1]

            # 检查价格创新低但力度减弱
            if (next_segment.end_price < current_segment.end_price and
                i + 1 < len(trend_strengths) and i < len(trend_strengths)):

                current_strength = trend_strengths[i].strength_value
                next_strength = trend_strengths[i + 1].strength_value

                if next_strength < current_strength:
                    # 形成趋势力度背驰
                    divergence_strength = (current_strength - next_strength) / current_strength

                    signal = DivergenceSignal(
                        index=next_segment.end_index,
                        divergence_type=DivergenceType.TREND,
                        direction=DivergenceDirection.BULLISH,
                        strength=divergence_strength,
                        price_high=next_segment.high,
                        price_low=next_segment.end_price,
                        indicator_value=next_strength,
                        confirmation=False,
                        segments_involved=[i, i + 1]
                    )

                    signals.append(signal)

        # 检查MACD背驰
        macd_signals = self._find_macd_divergence(df, down_segments, macd, DivergenceDirection.BULLISH)
        signals.extend(macd_signals)

        return signals

    def _find_macd_divergence(self, df: pd.DataFrame, segments: List[Segment],
                            macd: np.ndarray, direction: DivergenceDirection) -> List[DivergenceSignal]:
        """
        寻找MACD背驰

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        segments : List[Segment]
            线段列表
        macd : np.ndarray
            MACD指标
        direction : DivergenceDirection
            背驰方向

        Returns:
        --------
        List[DivergenceSignal]
            MACD背驰信号列表
        """
        signals = []

        for i in range(len(segments) - 1):
            current_segment = segments[i]
            next_segment = segments[i + 1]

            # 获取线段结束点的MACD值
            current_macd = macd[current_segment.end_index] if current_segment.end_index < len(macd) else np.nan
            next_macd = macd[next_segment.end_index] if next_segment.end_index < len(macd) else np.nan

            if np.isnan(current_macd) or np.isnan(next_macd):
                continue

            if direction == DivergenceDirection.BEARISH:
                # 看跌背驰：价格新高，MACD不创新高
                if (next_segment.end_price > current_segment.end_price and
                    next_macd < current_macd):
                    divergence_strength = (current_macd - next_macd) / abs(current_macd)

                    signal = DivergenceSignal(
                        index=next_segment.end_index,
                        divergence_type=DivergenceType.MACD,
                        direction=direction,
                        strength=divergence_strength,
                        price_high=next_segment.end_price,
                        price_low=next_segment.low,
                        indicator_value=next_macd,
                        confirmation=False,
                        segments_involved=[i, i + 1]
                    )

                    signals.append(signal)

            else:  # BULLISH
                # 看涨背驰：价格新低，MACD不创新低
                if (next_segment.end_price < current_segment.end_price and
                    next_macd > current_macd):
                    divergence_strength = (next_macd - current_macd) / abs(current_macd)

                    signal = DivergenceSignal(
                        index=next_segment.end_index,
                        divergence_type=DivergenceType.MACD,
                        direction=direction,
                        strength=divergence_strength,
                        price_high=next_segment.high,
                        price_low=next_segment.end_price,
                        indicator_value=next_macd,
                        confirmation=False,
                        segments_involved=[i, i + 1]
                    )

                    signals.append(signal)

        return signals

    def _analyze_consolidation_divergence(self, df: pd.DataFrame, segments: List[Segment],
                                        center: Center, macd: np.ndarray) -> List[DivergenceSignal]:
        """
        分析盘整背驰的三种情况

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        segments : List[Segment]
            线段列表
        center : Center
            中枢
        macd : np.ndarray
            MACD指标

        Returns:
        --------
        List[DivergenceSignal]
            盘整背驰信号列表
        """
        signals = []

        if len(segments) < 3:
            return signals

        # 假设segments包含A、B、C三段（或更多）
        # A段：进入中枢的线段
        # B段：中枢内的线段
        # C段：离开中枢的线段

        # 情况1：C段不破中枢，MACD柱子面积小于A段
        # 情况2：C段上破中枢，但MACD柱子面积小于A段
        # 情况3：形成第三类买点的情况

        # 简化实现：检查最近离开中枢的线段
        c_segment = segments[-1]  # C段

        if not center.start_index <= c_segment.start_index <= center.end_index:
            return signals

        # 检查C段的MACD表现
        if c_segment.end_index < len(macd):
            c_macd_area = self._calculate_macd_area(macd, c_segment.start_index, c_segment.end_index)

            # 找到A段（第一个进入中枢的线段）
            a_segment = None
            for segment in reversed(segments[:-1]):
                if segment.end_index < center.start_index:
                    a_segment = segment
                    break

            if a_segment and a_segment.end_index < len(macd):
                a_macd_area = self._calculate_macd_area(macd, a_segment.start_index, a_segment.end_index)

                # 检查盘整背驰
                if c_macd_area < a_macd_area:
                    # 确定背驰方向
                    direction = DivergenceDirection.BEARISH if c_segment.direction.value == 'up' else DivergenceDirection.BULLISH

                    divergence_strength = (a_macd_area - c_macd_area) / a_macd_area

                    signal = DivergenceSignal(
                        index=c_segment.end_index,
                        divergence_type=DivergenceType.CONSOLIDATION,
                        direction=direction,
                        strength=divergence_strength,
                        price_high=c_segment.high,
                        price_low=c_segment.low,
                        indicator_value=c_macd_area,
                        confirmation=False,
                        segments_involved=[len(segments) - 1]
                    )

                    signals.append(signal)

        return signals

    def _calculate_macd_area(self, macd: np.ndarray, start_index: int, end_index: int) -> float:
        """
        计算MACD柱状图的面积

        Parameters:
        -----------
        macd : np.ndarray
            MACD指标
        start_index, end_index : int
            开始和结束索引

        Returns:
        --------
        float
            MACD面积
        """
        if start_index >= end_index or end_index >= len(macd):
            return 0.0

        area = 0.0
        for i in range(start_index, end_index):
            if not np.isnan(macd[i]):
                area += abs(macd[i])

        return area

    def _get_segments_around_center(self, segments: List[Segment], center: Center) -> List[Segment]:
        """
        获取中枢周围的线段

        Parameters:
        -----------
        segments : List[Segment]
            所有线段列表
        center : Center
            中枢

        Returns:
        --------
        List[Segment]
            中枢周围的线段
        """
        center_segments = []

        for segment in segments:
            # 包含与中枢有时间重叠的线段
            if not (segment.end_index < center.start_index or segment.start_index > center.end_index):
                center_segments.append(segment)

        return center_segments

    def confirm_divergence(self, df: pd.DataFrame, signal: DivergenceSignal,
                          lookback: int = 5) -> bool:
        """
        确认背驰信号

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        signal : DivergenceSignal
            背驰信号
        lookback : int
            向后查看的K线数量

        Returns:
        --------
        bool
            是否确认背驰
        """
        if signal.index + lookback >= len(df):
            return False

        # 获取背驰发生后的K线
        check_data = df.iloc[signal.index + 1:signal.index + 1 + lookback]

        if signal.direction == DivergenceDirection.BEARISH:
            # 看跌背驰：检查是否出现明确的下跌
            for i in range(len(check_data)):
                if check_data.iloc[i]['low'] < signal.price_low:
                    return True
        else:
            # 看涨背驰：检查是否出现明确的上涨
            for i in range(len(check_data)):
                if check_data.iloc[i]['high'] > signal.price_high:
                    return True

        return False

    def get_current_divergence_signals(self, current_index: int, lookback: int = 10) -> List[DivergenceSignal]:
        """
        获取当前索引附近的背驰信号

        Parameters:
        -----------
        current_index : int
            当前索引
        lookback : int
            向前查看的范围

        Returns:
        --------
        List[DivergenceSignal]
            当前的背驰信号列表
        """
        current_signals = []

        for signal in self.divergence_signals:
            if current_index - lookback <= signal.index <= current_index:
                current_signals.append(signal)

        return current_signals

    def analyze_divergence_statistics(self) -> Dict:
        """
        分析背驰信号的统计信息

        Returns:
        --------
        Dict
            背驰统计信息
        """
        if not self.divergence_signals:
            return {}

        total_signals = len(self.divergence_signals)
        bullish_signals = len([s for s in self.divergence_signals if s.direction == DivergenceDirection.BULLISH])
        bearish_signals = len([s for s in self.divergence_signals if s.direction == DivergenceDirection.BEARISH])

        trend_divergences = len([s for s in self.divergence_signals if s.divergence_type == DivergenceType.TREND])
        macd_divergences = len([s for s in self.divergence_signals if s.divergence_type == DivergenceType.MACD])
        consolidation_divergences = len([s for s in self.divergence_signals if s.divergence_type == DivergenceType.CONSOLIDATION])

        confirmed_signals = len([s for s in self.divergence_signals if s.confirmation])

        stats = {
            'total_divergence_signals': total_signals,
            'bullish_signals': bullish_signals,
            'bearish_signals': bearish_signals,
            'trend_divergences': trend_divergences,
            'macd_divergences': macd_divergences,
            'consolidation_divergences': consolidation_divergences,
            'confirmed_signals': confirmed_signals,
            'confirmation_rate': confirmed_signals / total_signals if total_signals > 0 else 0,
            'avg_divergence_strength': np.mean([s.strength for s in self.divergence_signals])
        }

        return stats