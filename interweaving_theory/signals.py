"""
信号生成器 - 缠论买卖点系统
Signal Generator - Trading Points System of Interweaving Theory

实现缠论中的三类买卖点识别和信号生成
"""

import numpy as np
import pandas as pd
from typing import List, Tuple, Optional, Dict
from dataclasses import dataclass
from enum import Enum
from datetime import datetime

from .fractals import Fractal, FractalType
from .segments import Segment
from .centers import Center, CenterType
from .divergence import DivergenceSignal, DivergenceType, DivergenceDirection


class SignalType(Enum):
    """信号类型枚举"""
    BUY = "buy"
    SELL = "sell"
    HOLD = "hold"


class BuySellPointType(Enum):
    """买卖点类型枚举"""
    FIRST_BUY = "first_buy"         # 第一类买点
    SECOND_BUY = "second_buy"       # 第二类买点
    THIRD_BUY = "third_buy"         # 第三类买点
    FIRST_SELL = "first_sell"       # 第一类卖点
    SECOND_SELL = "second_sell"     # 第二类卖点
    THIRD_SELL = "third_sell"       # 第三类卖点


class SignalStrength(Enum):
    """信号强度枚举"""
    WEAK = "weak"
    MEDIUM = "medium"
    STRONG = "strong"
    VERY_STRONG = "very_strong"


@dataclass
class TradingSignal:
    """交易信号数据结构"""
    timestamp: datetime                 # 信号时间
    index: int                         # 信号索引位置
    signal_type: SignalType            # 信号类型（买/卖）
    point_type: BuySellPointType       # 买卖点类型
    price: float                       # 信号价格
    strength: SignalStrength           # 信号强度
    confidence: float                  # 信号置信度 (0-1)
    reason: str                        # 信号原因描述
    related_center: Optional[Center]   # 相关中枢
    related_divergence: Optional[DivergenceSignal]  # 相关背驰信号
    stop_loss: Optional[float]         # 止损价格
    take_profit: Optional[float]       # 止盈价格
    risk_reward_ratio: Optional[float] # 风险收益比
    additional_info: Dict              # 附加信息


class SignalGenerator:
    """
    信号生成器

    实现缠论中的三类买卖点系统：
    - 第一类买卖点：趋势转折后的第一个买卖点，对应背驰点
    - 第二类买卖点：第一类买卖点后的第一次次级别回抽/反弹
    - 第三类买卖点：中枢破坏确认点
    """

    def __init__(self):
        self.trading_signals: List[TradingSignal] = []
        self.signal_history: List[TradingSignal] = []
        self.min_signal_confidence = 0.6  # 最小信号置信度

    def generate_first_buy_sell_points(self, df: pd.DataFrame, divergence_signals: List[DivergenceSignal],
                                     trends: List[Trend]) -> List[TradingSignal]:
        """
        生成第一类买卖点信号

        第一类买卖点是趋势转折后的第一个买卖点，对应背驰点

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        divergence_signals : List[DivergenceSignal]
            背驰信号列表
        trends : List[Trend]
            趋势列表

        Returns:
        --------
        List[TradingSignal]
            第一类买卖点信号列表
        """
        signals = []

        for divergence in divergence_signals:
            # 检查是否为趋势背驰
            if divergence.divergence_type != DivergenceType.TREND:
                continue

            # 获取信号位置的价格
            if divergence.index >= len(df):
                continue

            signal_price = df.iloc[divergence.index]['close']

            if divergence.direction == DivergenceDirection.BULLISH:
                # 第一类买点：下跌趋势背驰后的买点
                signal = TradingSignal(
                    timestamp=df.iloc[divergence.index]['time'] if 'time' in df.columns else datetime.now(),
                    index=divergence.index,
                    signal_type=SignalType.BUY,
                    point_type=BuySellPointType.FIRST_BUY,
                    price=signal_price,
                    strength=self._calculate_signal_strength(divergence),
                    confidence=min(divergence.strength, 1.0),
                    reason=f"第一类买点：底背驰，背驰强度={divergence.strength:.3f}",
                    related_center=None,  # 需要根据位置查找
                    related_divergence=divergence,
                    stop_loss=signal_price * 0.98,  # 简单止损设置
                    take_profit=signal_price * 1.05,  # 简单止盈设置
                    risk_reward_ratio=self._calculate_risk_reward_ratio(
                        signal_price, signal_price * 0.98, signal_price * 1.05
                    ),
                    additional_info={
                        'divergence_strength': divergence.strength,
                        'divergence_type': divergence.divergence_type.value
                    }
                )

                if signal.confidence >= self.min_signal_confidence:
                    signals.append(signal)

            elif divergence.direction == DivergenceDirection.BEARISH:
                # 第一类卖点：上涨趋势背驰后的卖点
                signal = TradingSignal(
                    timestamp=df.iloc[divergence.index]['time'] if 'time' in df.columns else datetime.now(),
                    index=divergence.index,
                    signal_type=SignalType.SELL,
                    point_type=BuySellPointType.FIRST_SELL,
                    price=signal_price,
                    strength=self._calculate_signal_strength(divergence),
                    confidence=min(divergence.strength, 1.0),
                    reason=f"第一类卖点：顶背驰，背驰强度={divergence.strength:.3f}",
                    related_center=None,
                    related_divergence=divergence,
                    stop_loss=signal_price * 1.02,
                    take_profit=signal_price * 0.95,
                    risk_reward_ratio=self._calculate_risk_reward_ratio(
                        signal_price, signal_price * 1.02, signal_price * 0.95
                    ),
                    additional_info={
                        'divergence_strength': divergence.strength,
                        'divergence_type': divergence.divergence_type.value
                    }
                )

                if signal.confidence >= self.min_signal_confidence:
                    signals.append(signal)

        return signals

    def generate_second_buy_sell_points(self, df: pd.DataFrame, first_signals: List[TradingSignal],
                                      segments: List[Segment]) -> List[TradingSignal]:
        """
        生成第二类买卖点信号

        第二类买卖点是第一类买卖点后的第一次次级别回抽/反弹

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        first_signals : List[TradingSignal]
            第一类买卖点信号列表
        segments : List[Segment]
            线段列表

        Returns:
        --------
        List[TradingSignal]
            第二类买卖点信号列表
        """
        signals = []

        for first_signal in first_signals:
            if first_signal.point_type not in [BuySellPointType.FIRST_BUY, BuySellPointType.FIRST_SELL]:
                continue

            # 寻找第一类买卖点后的第一次次级别调整
            second_signal = self._find_second_point_after_first(df, first_signal, segments)
            if second_signal:
                signals.append(second_signal)

        return signals

    def generate_third_buy_sell_points(self, df: pd.DataFrame, centers: List[Center],
                                     lookback: int = 20) -> List[TradingSignal]:
        """
        生成第三类买卖点信号

        第三类买卖点是中枢破坏确认点

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        centers : List[Center]
            中枢列表
        lookback : int
            向前查看的K线数量

        Returns:
        --------
        List[TradingSignal]
            第三类买卖点信号列表
        """
        signals = []

        for center in centers:
            # 检查是否发生中枢突破
            breakout_signal = self._check_center_breakout(df, center, lookback)
            if breakout_signal:
                signals.append(breakout_signal)

        return signals

    def _calculate_signal_strength(self, divergence: DivergenceSignal) -> SignalStrength:
        """
        计算信号强度

        Parameters:
        -----------
        divergence : DivergenceSignal
            背驰信号

        Returns:
        --------
        SignalStrength
            信号强度
        """
        strength_value = divergence.strength

        if strength_value > 0.7:
            return SignalStrength.VERY_STRONG
        elif strength_value > 0.5:
            return SignalStrength.STRONG
        elif strength_value > 0.3:
            return SignalStrength.MEDIUM
        else:
            return SignalStrength.WEAK

    def _calculate_risk_reward_ratio(self, entry_price: float, stop_loss: float, take_profit: float) -> float:
        """
        计算风险收益比

        Parameters:
        -----------
        entry_price : float
            入场价格
        stop_loss : float
            止损价格
        take_profit : float
            止盈价格

        Returns:
        --------
        float
            风险收益比
        """
        risk = abs(entry_price - stop_loss)
        reward = abs(take_profit - entry_price)

        return reward / risk if risk > 0 else 0

    def _find_second_point_after_first(self, df: pd.DataFrame, first_signal: TradingSignal,
                                     segments: List[Segment]) -> Optional[TradingSignal]:
        """
        寻找第一类买卖点后的第二类买卖点

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        first_signal : TradingSignal
            第一类买卖点信号
        segments : List[Segment]
            线段列表

        Returns:
        --------
        Optional[TradingSignal]
            第二类买卖点信号
        """
        if first_signal.index >= len(df):
            return None

        # 寻找第一类买卖点后的第一次反向调整
        search_start = first_signal.index + 1
        search_end = min(first_signal.index + 50, len(df))  # 限制搜索范围

        if first_signal.signal_type == SignalType.BUY:
            # 寻找买入后的回调低点
            return self._find_second_buy_point(df, first_signal, search_start, search_end)
        else:
            # 寻找卖出后的反弹高点
            return self._find_second_sell_point(df, first_signal, search_start, search_end)

    def _find_second_buy_point(self, df: pd.DataFrame, first_signal: TradingSignal,
                             start_index: int, end_index: int) -> Optional[TradingSignal]:
        """
        寻找第二类买点

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        first_signal : TradingSignal
            第一类买点信号
        start_index, end_index : int
            搜索范围

        Returns:
        --------
        Optional[TradingSignal]
            第二类买点信号
        """
        search_data = df.iloc[start_index:end_index]

        # 寻找回调后的反弹点
        min_low_index = search_data['low'].idxmin()
        min_low_row = search_data.loc[min_low_index]

        # 检查是否在寻找范围内
        if min_low_index - start_index > 30:  # 回调时间过长
            return None

        # 确保回调后有所反弹
        if min_low_index < len(search_data) - 5:
            recovery_data = search_data.loc[min_low_index:min_low_index + 5]
            if recovery_data['high'].max() <= min_low_row['low'] * 1.01:
                return None  # 没有明显反弹

        signal_price = min_low_row['close']

        signal = TradingSignal(
            timestamp=min_low_row['time'] if 'time' in df.columns else datetime.now(),
            index=min_low_index,
            signal_type=SignalType.BUY,
            point_type=BuySellPointType.SECOND_BUY,
            price=signal_price,
            strength=SignalStrength.MEDIUM,
            confidence=0.7,
            reason=f"第二类买点：第一类买点后的回调低点",
            related_center=None,
            related_divergence=None,
            stop_loss=min_low_row['low'] * 0.98,
            take_profit=first_signal.price * 1.05,
            risk_reward_ratio=self._calculate_risk_reward_ratio(
                signal_price, min_low_row['low'] * 0.98, first_signal.price * 1.05
            ),
            additional_info={
                'first_buy_index': first_signal.index,
                'first_buy_price': first_signal.price,
                'pullback_depth': (first_signal.price - min_low_row['low']) / first_signal.price
            }
        )

        return signal

    def _find_second_sell_point(self, df: pd.DataFrame, first_signal: TradingSignal,
                              start_index: int, end_index: int) -> Optional[TradingSignal]:
        """
        寻找第二类卖点

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        first_signal : TradingSignal
            第一类卖点信号
        start_index, end_index : int
            搜索范围

        Returns:
        --------
        Optional[TradingSignal]
            第二类卖点信号
        """
        search_data = df.iloc[start_index:end_index]

        # 寻找反弹后的回落点
        max_high_index = search_data['high'].idxmax()
        max_high_row = search_data.loc[max_high_index]

        # 检查是否在寻找范围内
        if max_high_index - start_index > 30:  # 反弹时间过长
            return None

        # 确保反弹后有所回落
        if max_high_index < len(search_data) - 5:
            decline_data = search_data.loc[max_high_index:max_high_index + 5]
            if decline_data['low'].min() >= max_high_row['high'] * 0.99:
                return None  # 没有明显回落

        signal_price = max_high_row['close']

        signal = TradingSignal(
            timestamp=max_high_row['time'] if 'time' in df.columns else datetime.now(),
            index=max_high_index,
            signal_type=SignalType.SELL,
            point_type=BuySellPointType.SECOND_SELL,
            price=signal_price,
            strength=SignalStrength.MEDIUM,
            confidence=0.7,
            reason=f"第二类卖点：第一类卖点后的反弹高点",
            related_center=None,
            related_divergence=None,
            stop_loss=max_high_row['high'] * 1.02,
            take_profit=first_signal.price * 0.95,
            risk_reward_ratio=self._calculate_risk_reward_ratio(
                signal_price, max_high_row['high'] * 1.02, first_signal.price * 0.95
            ),
            additional_info={
                'first_sell_index': first_signal.index,
                'first_sell_price': first_signal.price,
                'bounce_height': (max_high_row['high'] - first_signal.price) / first_signal.price
            }
        )

        return signal

    def _check_center_breakout(self, df: pd.DataFrame, center: Center, lookback: int) -> Optional[TradingSignal]:
        """
        检查中枢突破，生成第三类买卖点

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        center : Center
            中枢
        lookback : int
            向前查看的K线数量

        Returns:
        --------
        Optional[TradingSignal]
            第三类买卖点信号
        """
        if center.end_index >= len(df):
            return None

        # 获取中枢结束后的K线
        start_check = center.end_index + 1
        end_check = min(center.end_index + lookback + 1, len(df))

        if start_check >= end_check:
            return None

        check_data = df.iloc[start_check:end_check]

        # 检查向上突破
        for i in range(len(check_data)):
            current_row = check_data.iloc[i]
            if current_row['high'] > center.high:
                # 检查是否有回抽确认
                if i + 5 < len(check_data):
                    future_data = check_data.iloc[i:i + 5]
                    if future_data['low'].min() > center.high:  # 回抽不跌破中枢高点
                        return self._create_third_buy_signal(current_row, center, i)

        # 检查向下突破
        for i in range(len(check_data)):
            current_row = check_data.iloc[i]
            if current_row['low'] < center.low:
                # 检查是否有回抽确认
                if i + 5 < len(check_data):
                    future_data = check_data.iloc[i:i + 5]
                    if future_data['high'].max() < center.low:  # 回抽不升破中枢低点
                        return self._create_third_sell_signal(current_row, center, i)

        return None

    def _create_third_buy_signal(self, row: pd.Series, center: Center, offset: int) -> TradingSignal:
        """
        创建第三类买点信号

        Parameters:
        -----------
        row : pd.Series
            K线数据
        center : Center
            中枢
        offset : int
            偏移量

        Returns:
        --------
        TradingSignal
            第三类买点信号
        """
        signal_price = row['close']

        signal = TradingSignal(
            timestamp=row['time'] if 'time' in row else datetime.now(),
            index=row.name,
            signal_type=SignalType.BUY,
            point_type=BuySellPointType.THIRD_BUY,
            price=signal_price,
            strength=self._calculate_third_point_strength(center),
            confidence=0.8,
            reason=f"第三类买点：向上突破中枢{center.high:.2f}并回抽确认",
            related_center=center,
            related_divergence=None,
            stop_loss=center.high * 0.98,
            take_profit=signal_price * 1.06,
            risk_reward_ratio=self._calculate_risk_reward_ratio(
                signal_price, center.high * 0.98, signal_price * 1.06
            ),
            additional_info={
                'center_level': center.level,
                'center_strength': center.strength,
                'breakout_price': row['high'],
                'center_high': center.high,
                'center_low': center.low
            }
        )

        return signal

    def _create_third_sell_signal(self, row: pd.Series, center: Center, offset: int) -> TradingSignal:
        """
        创建第三类卖点信号

        Parameters:
        -----------
        row : pd.Series
            K线数据
        center : Center
            中枢
        offset : int
            偏移量

        Returns:
        --------
        TradingSignal
            第三类卖点信号
        """
        signal_price = row['close']

        signal = TradingSignal(
            timestamp=row['time'] if 'time' in row else datetime.now(),
            index=row.name,
            signal_type=SignalType.SELL,
            point_type=BuySellPointType.THIRD_SELL,
            price=signal_price,
            strength=self._calculate_third_point_strength(center),
            confidence=0.8,
            reason=f"第三类卖点：向下突破中枢{center.low:.2f}并回抽确认",
            related_center=center,
            related_divergence=None,
            stop_loss=center.low * 1.02,
            take_profit=signal_price * 0.94,
            risk_reward_ratio=self._calculate_risk_reward_ratio(
                signal_price, center.low * 1.02, signal_price * 0.94
            ),
            additional_info={
                'center_level': center.level,
                'center_strength': center.strength,
                'breakdown_price': row['low'],
                'center_high': center.high,
                'center_low': center.low
            }
        )

        return signal

    def _calculate_third_point_strength(self, center: Center) -> SignalStrength:
        """
        计算第三类买卖点的信号强度

        Parameters:
        -----------
        center : Center
            中枢

        Returns:
        --------
        SignalStrength
            信号强度
        """
        # 基于中枢强度和历史表现
        if center.strength > 1.5:
            return SignalStrength.STRONG
        elif center.strength > 1.0:
            return SignalStrength.MEDIUM
        else:
            return SignalStrength.WEAK

    def generate_all_signals(self, df: pd.DataFrame, fractals: List[Fractal],
                           strokes: List[Stroke], segments: List[Segment],
                           centers: List[Center], divergence_signals: List[DivergenceSignal],
                           trends: List[Trend]) -> List[TradingSignal]:
        """
        生成所有类型的交易信号

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        fractals : List[Fractal]
            分型列表
        strokes : List[Stroke]
            笔列表
        segments : List[Segment]
            线段列表
        centers : List[Center]
            中枢列表
        divergence_signals : List[DivergenceSignal]
            背驰信号列表
        trends : List[Trend]
            趋势列表

        Returns:
        --------
        List[TradingSignal]
            所有交易信号列表
        """
        all_signals = []

        # 1. 生成第一类买卖点
        first_signals = self.generate_first_buy_sell_points(df, divergence_signals, trends)
        all_signals.extend(first_signals)

        # 2. 生成第二类买卖点
        second_signals = self.generate_second_buy_sell_points(df, first_signals, segments)
        all_signals.extend(second_signals)

        # 3. 生成第三类买卖点
        third_signals = self.generate_third_buy_sell_points(df, centers)
        all_signals.extend(third_signals)

        # 按时间排序
        all_signals.sort(key=lambda x: x.index)

        # 保存信号历史
        self.signal_history.extend(all_signals)
        self.trading_signals = all_signals

        return all_signals

    def get_current_signals(self, current_index: int, lookforward: int = 10) -> List[TradingSignal]:
        """
        获取当前和未来的交易信号

        Parameters:
        -----------
        current_index : int
            当前索引
        lookforward : int
            向前查看的范围

        Returns:
        --------
        List[TradingSignal]
            当前有效的交易信号
        """
        current_signals = []

        for signal in self.trading_signals:
            if current_index <= signal.index <= current_index + lookforward:
                current_signals.append(signal)

        return current_signals

    def filter_signals_by_confidence(self, signals: List[TradingSignal],
                                   min_confidence: float = None) -> List[TradingSignal]:
        """
        根据置信度过滤信号

        Parameters:
        -----------
        signals : List[TradingSignal]
            信号列表
        min_confidence : float
            最小置信度

        Returns:
        --------
        List[TradingSignal]
            过滤后的信号列表
        """
        if min_confidence is None:
            min_confidence = self.min_signal_confidence

        return [s for s in signals if s.confidence >= min_confidence]

    def analyze_signal_performance(self) -> Dict:
        """
        分析信号表现统计

        Returns:
        --------
        Dict
            信号表现统计信息
        """
        if not self.signal_history:
            return {}

        total_signals = len(self.signal_history)
        buy_signals = len([s for s in self.signal_history if s.signal_type == SignalType.BUY])
        sell_signals = len([s for s in self.signal_history if s.signal_type == SignalType.SELL])

        # 按买卖点类型统计
        first_buy = len([s for s in self.signal_history if s.point_type == BuySellPointType.FIRST_BUY])
        second_buy = len([s for s in self.signal_history if s.point_type == BuySellPointType.SECOND_BUY])
        third_buy = len([s for s in self.signal_history if s.point_type == BuySellPointType.THIRD_BUY])

        first_sell = len([s for s in self.signal_history if s.point_type == BuySellPointType.FIRST_SELL])
        second_sell = len([s for s in self.signal_history if s.point_type == BuySellPointType.SECOND_SELL])
        third_sell = len([s for s in self.signal_history if s.point_type == BuySellPointType.THIRD_SELL])

        # 信号强度分布
        strong_signals = len([s for s in self.signal_history if s.strength in [SignalStrength.STRONG, SignalStrength.VERY_STRONG]])

        stats = {
            'total_signals': total_signals,
            'buy_signals': buy_signals,
            'sell_signals': sell_signals,
            'first_buy_points': first_buy,
            'second_buy_points': second_buy,
            'third_buy_points': third_buy,
            'first_sell_points': first_sell,
            'second_sell_points': second_sell,
            'third_sell_points': third_sell,
            'strong_signals': strong_signals,
            'signal_strength_ratio': strong_signals / total_signals if total_signals > 0 else 0,
            'avg_confidence': np.mean([s.confidence for s in self.signal_history])
        }

        return stats