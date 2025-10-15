"""
线段分析器 - 缠论线段理论
Segment Analyzer - Segment Theory of Interweaving Theory

实现缠论中线段的构建和分析，线段是构成中枢的基本元素
"""

import numpy as np
import pandas as pd
from typing import List, Tuple, Optional
from dataclasses import dataclass
from enum import Enum

from .fractals import Stroke


class SegmentDirection(Enum):
    """线段方向枚举"""
    UP = "up"
    DOWN = "down"
    UNKNOWN = "unknown"


@dataclass
class Segment:
    """线段数据结构"""
    start_index: int           # 线段开始位置
    end_index: int             # 线段结束位置
    start_price: float         # 线段开始价格
    end_price: float           # 线段结束价格
    direction: SegmentDirection # 线段方向
    strokes: List[Stroke]      # 构成线段的笔列表
    high: float                # 线段最高点
    low: float                 # 线段最低点
    length: float              # 线段长度
    strength: float            # 线段强度


class SegmentAnalyzer:
    """
    线段分析器

    实现缠论中线段的构建和分析：
    - 线段是至少由三笔组成的价格结构
    - 线段具有明确的方向性
    - 线段的破坏需要满足特定的条件
    - 线段是构成中枢的基本元素
    """

    def __init__(self):
        self.segments: List[Segment] = []
        self.min_strokes_per_segment = 3  # 构成线段的最少笔数

    def build_segments(self, strokes: List[Stroke]) -> List[Segment]:
        """
        根据笔构建线段

        Parameters:
        -----------
        strokes : List[Stroke]
            笔列表

        Returns:
        --------
        List[Segment]
            构建出的线段列表
        """
        if len(strokes) < self.min_strokes_per_segment:
            return []

        segments = []
        current_strokes = []
        segment_start_index = 0

        for i, stroke in enumerate(strokes):
            current_strokes.append(stroke)

            # 检查是否可以形成线段
            if len(current_strokes) >= self.min_strokes_per_segment:
                if self._can_form_segment(current_strokes):
                    # 创建线段
                    segment = self._create_segment(current_strokes, segment_start_index)
                    if segment:
                        segments.append(segment)

                        # 重置，开始新的线段构建
                        segment_start_index = i - 1  # 保留最后两笔用于新线段
                        current_strokes = current_strokes[-2:] if len(current_strokes) > 2 else []

        # 处理剩余的笔
        if len(current_strokes) >= self.min_strokes_per_segment and self._can_form_segment(current_strokes):
            segment = self._create_segment(current_strokes, segment_start_index)
            if segment:
                segments.append(segment)

        self.segments = segments
        return segments

    def _can_form_segment(self, strokes: List[Stroke]) -> bool:
        """
        检查给定的笔列表是否可以形成线段

        Parameters:
        -----------
        strokes : List[Stroke]
            笔列表

        Returns:
        --------
        bool
            是否可以形成线段
        """
        if len(strokes) < self.min_strokes_per_segment:
            return False

        # 检查笔的方向交替性
        for i in range(1, len(strokes)):
            if strokes[i].direction == strokes[i-1].direction:
                return False

        # 检查总体趋势方向
        first_stroke = strokes[0]
        last_stroke = strokes[-1]

        # 线段方向应该与首笔方向一致
        if (first_stroke.direction == 'up' and last_stroke.end_price > first_stroke.start_price) or \
           (first_stroke.direction == 'down' and last_stroke.end_price < first_stroke.start_price):
            return True

        return False

    def _create_segment(self, strokes: List[Stroke], start_index_offset: int = 0) -> Optional[Segment]:
        """
        创建线段对象

        Parameters:
        -----------
        strokes : List[Stroke]
            构成线段的笔列表
        start_index_offset : int
            开始位置偏移

        Returns:
        --------
        Optional[Segment]
            线段对象
        """
        if not strokes:
            return None

        # 确定线段方向
        direction = SegmentDirection.UP if strokes[0].direction == 'up' else SegmentDirection.DOWN

        # 计算线段的起止点和极值
        start_price = strokes[0].start_price
        end_price = strokes[-1].end_price

        all_highs = [max(s.start_price, s.end_price) for s in strokes]
        all_lows = [min(s.start_price, s.end_price) for s in strokes]

        segment_high = max(all_highs)
        segment_low = min(all_lows)

        # 计算线段长度（绝对值）
        length = abs(end_price - start_price)

        # 计算线段强度（基于笔的一致性和幅度）
        strength = self._calculate_segment_strength(strokes)

        segment = Segment(
            start_index=strokes[0].start_index + start_index_offset,
            end_index=strokes[-1].end_index + start_index_offset,
            start_price=start_price,
            end_price=end_price,
            direction=direction,
            strokes=strokes.copy(),
            high=segment_high,
            low=segment_low,
            length=length,
            strength=strength
        )

        return segment

    def _calculate_segment_strength(self, strokes: List[Stroke]) -> float:
        """
        计算线段强度

        Parameters:
        -----------
        strokes : List[Stroke]
            构成线段的笔列表

        Returns:
        --------
        float
            线段强度值
        """
        if not strokes:
            return 0.0

        # 基于笔的长度和一致性计算强度
        stroke_lengths = [s.length for s in strokes]
        avg_length = np.mean(stroke_lengths)

        # 计算笔的方向一致性（线段方向笔应该占主导）
        segment_direction = strokes[0].direction
        same_direction_count = sum(1 for s in strokes if s.direction == segment_direction)
        consistency_ratio = same_direction_count / len(strokes)

        # 强度 = 平均笔长度 * 一致性比率 * 笔数量权重
        strength = avg_length * consistency_ratio * min(len(strokes) / 5.0, 1.5)

        return strength

    def check_segment_break(self, df: pd.DataFrame, segment: Segment, lookback: int = 5) -> Tuple[bool, Optional[int]]:
        """
        检查线段是否被破坏

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        segment : Segment
            要检查的线段
        lookback : int
            向前查看的K线数量

        Returns:
        --------
        Tuple[bool, Optional[int]]
            (是否被破坏, 破坏点索引)
        """
        if segment.end_index >= len(df):
            return False, None

        # 获取线段结束后的K线
        start_check = segment.end_index + 1
        end_check = min(segment.end_index + lookback + 1, len(df))

        if start_check >= end_check:
            return False, None

        check_data = df.iloc[start_check:end_check]

        if segment.direction == SegmentDirection.UP:
            # 上涨线段：寻找向下的破坏
            for i in range(len(check_data)):
                current_price = check_data.iloc[i]['low']
                if current_price < segment.low:
                    return True, start_check + i
        else:
            # 下跌线段：寻找向上的破坏
            for i in range(len(check_data)):
                current_price = check_data.iloc[i]['high']
                if current_price > segment.high:
                    return True, start_check + i

        return False, None

    def get_segment_overlaps(self, segment1: Segment, segment2: Segment) -> float:
        """
        计算两个线段的重叠程度

        Parameters:
        -----------
        segment1, segment2 : Segment
            要比较的两个线段

        Returns:
        --------
        float
            重叠程度（0-1之间的值）
        """
        # 计算两个线段的价格区间
        range1 = (segment1.low, segment1.high)
        range2 = (segment2.low, segment2.high)

        # 计算重叠区间
        overlap_start = max(range1[0], range2[0])
        overlap_end = min(range1[1], range2[1])

        if overlap_start >= overlap_end:
            return 0.0  # 没有重叠

        overlap_length = overlap_end - overlap_start
        total_length = min(range1[1] - range1[0], range2[1] - range2[0])

        return overlap_length / total_length if total_length > 0 else 0.0

    def analyze_segment_relationships(self) -> dict:
        """
        分析线段之间的关系

        Returns:
        --------
        dict
            线段关系分析结果
        """
        if len(self.segments) < 2:
            return {}

        relationships = {
            'total_segments': len(self.segments),
            'up_segments': len([s for s in self.segments if s.direction == SegmentDirection.UP]),
            'down_segments': len([s for s in self.segments if s.direction == SegmentDirection.DOWN]),
            'avg_segment_length': np.mean([s.length for s in self.segments]),
            'avg_segment_strength': np.mean([s.strength for s in self.segments]),
            'segment_overlaps': [],
            'consecutive_same_direction': 0
        }

        # 分析连续同向线段
        for i in range(1, len(self.segments)):
            if self.segments[i].direction == self.segments[i-1].direction:
                relationships['consecutive_same_direction'] += 1

        # 分析线段重叠
        for i in range(len(self.segments) - 1):
            overlap_ratio = self.get_segment_overlaps(
                self.segments[i],
                self.segments[i + 1]
            )
            if overlap_ratio > 0:
                relationships['segment_overlaps'].append({
                    'segment_indices': (i, i + 1),
                    'overlap_ratio': overlap_ratio
                })

        return relationships

    def get_segment_lines(self) -> List[Tuple[int, int, float, float]]:
        """
        获取所有线段的线段数据，用于绘制

        Returns:
        --------
        List[Tuple[int, int, float, float]]
            [(start_index, end_index, start_price, end_price), ...]
        """
        lines = []
        for segment in self.segments:
            lines.append((
                segment.start_index,
                segment.end_index,
                segment.start_price,
                segment.end_price
            ))
        return lines

    def get_current_segment(self, current_index: int) -> Optional[Segment]:
        """
        获取指定索引所在的当前线段

        Parameters:
        -----------
        current_index : int
            当前K线索引

        Returns:
        --------
        Optional[Segment]
            当前线段，如果不在任何线段中返回None
        """
        for segment in self.segments:
            if segment.start_index <= current_index <= segment.end_index:
                return segment
        return None

    def predict_next_segment_direction(self, last_n_segments: int = 3) -> str:
        """
        基于历史线段预测下一个线段的方向

        Parameters:
        -----------
        last_n_segments : int
            考虑的最近线段数量

        Returns:
        --------
        str
            预测的方向：'up', 'down', 'unknown'
        """
        if len(self.segments) < last_n_segments:
            return 'unknown'

        recent_segments = self.segments[-last_n_segments:]
        up_count = len([s for s in recent_segments if s.direction == SegmentDirection.UP])
        down_count = len([s for s in recent_segments if s.direction == SegmentDirection.DOWN])

        if up_count > down_count:
            return 'up'
        elif down_count > up_count:
            return 'down'
        else:
            return 'unknown'