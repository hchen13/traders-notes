"""
走势中枢分析器 - 缠论中枢理论
Center Analyzer - Center Theory of Interweaving Theory

实现缠论中走势中枢的识别、分析和级别处理
"""

import numpy as np
import pandas as pd
from typing import List, Tuple, Optional, Dict
from dataclasses import dataclass
from enum import Enum

from .segments import Segment


class CenterType(Enum):
    """中枢类型枚举"""
    CONSOLIDATION = "consolidation"  # 盘整中枢
    TREND = "trend"                 # 趋势中枢
    EXTENSION = "extension"         # 扩展中枢


class TrendType(Enum):
    """趋势类型枚举"""
    UP = "up"          # 上涨趋势
    DOWN = "down"      # 下跌趋势
    CONSOLIDATION = "consolidation"  # 盘整


@dataclass
class Center:
    """走势中枢数据结构"""
    start_index: int           # 中枢开始位置
    end_index: int             # 中枢结束位置
    high: float                # 中枢高点 ZG
    low: float                 # 中枢低点 ZD
    center_price: float        # 中枢中心价格
    segments: List[Segment]    # 构成中枢的线段列表
    center_type: CenterType    # 中枢类型
    level: int                 # 中枢级别
    strength: float            # 中枢强度
    breakout_price: Optional[float] = None  # 突破价格


@dataclass
class Trend:
    """趋势数据结构"""
    start_index: int           # 趋势开始位置
    end_index: int             # 趋势结束位置
    trend_type: TrendType      # 趋势类型
    centers: List[Center]      # 趋势中的中枢列表
    segments: List[Segment]    # 趋势中的线段列表
    length: float              # 趋势长度
    duration: int              # 趋势持续时间


class CenterAnalyzer:
    """
    走势中枢分析器

    实现缠论中走势中枢的识别和分析：
    - 某级别走势类型中，被至少三个连续次级别走势类型所重叠的部分
    - 中枢是缠论的核心概念，是判断走势完成度的基础
    - 支持不同级别的中枢分析
    """

    def __init__(self):
        self.centers: List[Center] = []
        self.trends: List[Trend] = []
        self.min_segments_for_center = 3  # 构成中枢的最少线段数

    def identify_centers(self, segments: List[Segment]) -> List[Center]:
        """
        识别走势中枢

        Parameters:
        -----------
        segments : List[Segment]
            线段列表

        Returns:
        --------
        List[Center]
            识别出的中枢列表
        """
        if len(segments) < self.min_segments_for_center:
            return []

        centers = []
        i = 0

        while i <= len(segments) - self.min_segments_for_center:
            # 尝试从当前位置构建中枢
            center = self._build_center_at_position(segments, i)
            if center:
                centers.append(center)
                # 跳过已用于构建中枢的线段
                i += max(len(center.segments), 2)
            else:
                i += 1

        self.centers = centers
        return centers

    def _build_center_at_position(self, segments: List[Segment], start_index: int) -> Optional[Center]:
        """
        在指定位置尝试构建中枢

        Parameters:
        -----------
        segments : List[Segment]
            线段列表
        start_index : int
            开始位置

        Returns:
        --------
        Optional[Center]
            构建的中枢，如果无法构建返回None
        """
        if start_index + self.min_segments_for_center > len(segments):
            return None

        # 取连续的三个或更多线段
        candidate_segments = segments[start_index:start_index + self.min_segments_for_center]

        # 计算重叠区间
        overlap_range = self._calculate_overlap_range(candidate_segments)
        if not overlap_range:
            return None

        # 尝试扩展中枢，包含更多重叠的线段
        extended_segments, extended_range = self._extend_center(
            segments, start_index + self.min_segments_for_center,
            candidate_segments, overlap_range
        )

        # 创建中枢对象
        center = self._create_center(extended_segments, extended_range)
        return center

    def _calculate_overlap_range(self, segments: List[Segment]) -> Optional[Tuple[float, float]]:
        """
        计算多个线段的重叠区间

        Parameters:
        -----------
        segments : List[Segment]
            线段列表

        Returns:
        --------
        Optional[Tuple[float, float]]
            重叠区间 (low, high)，如果没有重叠返回None
        """
        if not segments:
            return None

        # 计算所有线段的最高点和最低点
        all_highs = [s.high for s in segments]
        all_lows = [s.low for s in segments]

        # 重叠区间的下限是所有低点中的最大值
        overlap_low = max(all_lows)
        # 重叠区间的上限是所有高点中的最小值
        overlap_high = min(all_highs)

        if overlap_low >= overlap_high:
            return None

        return (overlap_low, overlap_high)

    def _extend_center(self, all_segments: List[Segment], start_index: int,
                      current_segments: List[Segment], current_range: Tuple[float, float]) -> Tuple[List[Segment], Tuple[float, float]]:
        """
        尝试扩展中枢，包含更多重叠的线段

        Parameters:
        -----------
        all_segments : List[Segment]
            所有线段列表
        start_index : int
            开始检查的位置
        current_segments : List[Segment]
            当前已包含的线段
        current_range : Tuple[float, float]
            当前重叠区间

        Returns:
        --------
        Tuple[List[Segment], Tuple[float, float]]
            (扩展后的线段列表, 扩展后的重叠区间)
        """
        extended_segments = current_segments.copy()
        extended_range = current_range

        for i in range(start_index, len(all_segments)):
            segment = all_segments[i]

            # 检查当前线段是否与重叠区间有重叠
            if self._segment_overlaps_with_range(segment, extended_range):
                extended_segments.append(segment)
                # 重新计算重叠区间
                new_range = self._calculate_overlap_range(extended_segments)
                if new_range:
                    extended_range = new_range
                else:
                    # 如果失去重叠，移除当前线段并停止扩展
                    extended_segments.pop()
                    break
            else:
                break

        return extended_segments, extended_range

    def _segment_overlaps_with_range(self, segment: Segment, price_range: Tuple[float, float]) -> bool:
        """
        检查线段是否与价格区间重叠

        Parameters:
        -----------
        segment : Segment
            线段
        price_range : Tuple[float, float]
            价格区间 (low, high)

        Returns:
        --------
        bool
            是否重叠
        """
        segment_range = (segment.low, segment.high)

        # 计算重叠
        overlap_start = max(segment_range[0], price_range[0])
        overlap_end = min(segment_range[1], price_range[1])

        return overlap_start < overlap_end

    def _create_center(self, segments: List[Segment], price_range: Tuple[float, float]) -> Center:
        """
        创建中枢对象

        Parameters:
        -----------
        segments : List[Segment]
            构成中枢的线段列表
        price_range : Tuple[float, float]
            中枢价格区间

        Returns:
        --------
        Center
            中枢对象
        """
        # 计算中枢的起止位置
        start_index = min(s.start_index for s in segments)
        end_index = max(s.end_index for s in segments)

        # 中枢高点ZG和低点ZD
        zg = price_range[1]  # 中枢高点
        zd = price_range[0]  # 中枢低点

        # 中枢中心价格
        center_price = (zg + zd) / 2

        # 确定中枢类型
        center_type = self._determine_center_type(segments)

        # 计算中枢强度
        strength = self._calculate_center_strength(segments, price_range)

        center = Center(
            start_index=start_index,
            end_index=end_index,
            high=zg,
            low=zd,
            center_price=center_price,
            segments=segments,
            center_type=center_type,
            level=1,  # 默认级别，后续可以调整
            strength=strength
        )

        return center

    def _determine_center_type(self, segments: List[Segment]) -> CenterType:
        """
        确定中枢类型

        Parameters:
        -----------
        segments : List[Segment]
            构成中枢的线段列表

        Returns:
        --------
        CenterType
            中枢类型
        """
        if len(segments) == 3:
            return CenterType.CONSOLIDATION

        # 分析线段的方向模式
        up_count = len([s for s in segments if s.direction.value == 'up'])
        down_count = len([s for s in segments if s.direction.value == 'down'])

        # 如果有明显的方向偏好，可能是趋势中枢
        if abs(up_count - down_count) > len(segments) * 0.3:
            return CenterType.TREND

        # 否则认为是扩展中枢
        return CenterType.EXTENSION

    def _calculate_center_strength(self, segments: List[Segment], price_range: Tuple[float, float]) -> float:
        """
        计算中枢强度

        Parameters:
        -----------
        segments : List[Segment]
            构成中枢的线段列表
        price_range : Tuple[float, float]
            中枢价格区间

        Returns:
        --------
        float
            中枢强度值
        """
        if not segments or not price_range:
            return 0.0

        # 基于以下因素计算强度：
        # 1. 构成中枢的线段数量
        segment_count_factor = min(len(segments) / 3.0, 2.0)

        # 2. 价格区间的紧密度
        range_width = price_range[1] - price_range[0]
        avg_segment_length = np.mean([s.length for s in segments])
        tightness_factor = 1.0 / (1.0 + range_width / (avg_segment_length + 0.001))

        # 3. 线段的平衡性
        up_segments = len([s for s in segments if s.direction.value == 'up'])
        down_segments = len([s for s in segments if s.direction.value == 'down'])
        balance_factor = 1.0 - abs(up_segments - down_segments) / len(segments)

        # 综合强度
        strength = segment_count_factor * tightness_factor * balance_factor

        return strength

    def identify_trends(self, segments: List[Segment], centers: List[Center]) -> List[Trend]:
        """
        基于中枢识别趋势

        Parameters:
        -----------
        segments : List[Segment]
            线段列表
        centers : List[Center]
            中枢列表

        Returns:
        --------
        List[Trend]
            识别出的趋势列表
        """
        if not centers:
            return []

        trends = []

        # 按中枢位置分组
        center_groups = self._group_centers_by_trend(centers)

        for group in center_groups:
            trend = self._create_trend_from_centers(group, segments)
            if trend:
                trends.append(trend)

        self.trends = trends
        return trends

    def _group_centers_by_trend(self, centers: List[Center]) -> List[List[Center]]:
        """
        将中枢按趋势分组

        Parameters:
        -----------
        centers : List[Center]
            中枢列表

        Returns:
        --------
        List[List[Center]]
            分组后的中枢列表
        """
        if not centers:
            return []

        groups = []
        current_group = [centers[0]]

        for i in range(1, len(centers)):
            current_center = centers[i]
            prev_center = current_group[-1]

            # 检查是否属于同一趋势
            if self._centers_in_same_trend(prev_center, current_center):
                current_group.append(current_center)
            else:
                groups.append(current_group)
                current_group = [current_center]

        groups.append(current_group)
        return groups

    def _centers_in_same_trend(self, center1: Center, center2: Center) -> bool:
        """
        判断两个中枢是否属于同一趋势

        Parameters:
        -----------
        center1, center2 : Center
            要比较的两个中枢

        Returns:
        --------
        bool
            是否属于同一趋势
        """
        # 简单的判断：中枢之间不应该有大幅重叠
        # 更复杂的判断可以基于线段的连接关系

        # 检查中枢高度关系
        if center2.center_price > center1.center_price:
            # 上涨趋势：后一个中枢应该高于前一个
            return center2.low > center1.high
        else:
            # 下跌趋势：后一个中枢应该低于前一个
            return center2.high < center1.low

    def _create_trend_from_centers(self, centers: List[Center], all_segments: List[Segment]) -> Optional[Trend]:
        """
        根据中枢组创建趋势

        Parameters:
        -----------
        centers : List[Center]
            中枢组
        all_segments : List[Segment]
            所有线段列表

        Returns:
        --------
        Optional[Trend]
            趋势对象
        """
        if not centers:
            return None

        # 确定趋势类型
        if len(centers) == 1:
            trend_type = TrendType.CONSOLIDATION
        else:
            first_center = centers[0]
            last_center = centers[-1]

            if last_center.center_price > first_center.center_price:
                trend_type = TrendType.UP
            else:
                trend_type = TrendType.DOWN

        # 获取趋势涉及的线段
        trend_segments = self._get_segments_in_trend(centers, all_segments)

        # 计算趋势长度和持续时间
        if trend_segments:
            start_price = trend_segments[0].start_price
            end_price = trend_segments[-1].end_price
            length = abs(end_price - start_price)
            duration = trend_segments[-1].end_index - trend_segments[0].start_index
        else:
            length = 0
            duration = 0

        trend = Trend(
            start_index=centers[0].start_index,
            end_index=centers[-1].end_index,
            trend_type=trend_type,
            centers=centers,
            segments=trend_segments,
            length=length,
            duration=duration
        )

        return trend

    def _get_segments_in_trend(self, centers: List[Center], all_segments: List[Segment]) -> List[Segment]:
        """
        获取趋势中的所有线段

        Parameters:
        -----------
        centers : List[Center]
            趋势中的中枢列表
        all_segments : List[Segment]
            所有线段列表

        Returns:
        --------
        List[Segment]
            趋势中的线段列表
        """
        if not centers:
            return []

        start_index = centers[0].start_index
        end_index = centers[-1].end_index

        trend_segments = []
        for segment in all_segments:
            if start_index <= segment.start_index and segment.end_index <= end_index:
                trend_segments.append(segment)

        return trend_segments

    def check_center_breakout(self, df: pd.DataFrame, center: Center, lookback: int = 10) -> Tuple[bool, str, Optional[float]]:
        """
        检查中枢突破

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        center : Center
            要检查的中枢
        lookback : int
            向前查看的K线数量

        Returns:
        --------
        Tuple[bool, str, Optional[float]]
            (是否突破, 突破方向, 突破价格)
        """
        if center.end_index >= len(df):
            return False, "unknown", None

        # 获取中枢结束后的K线
        start_check = center.end_index + 1
        end_check = min(center.end_index + lookback + 1, len(df))

        if start_check >= end_check:
            return False, "unknown", None

        check_data = df.iloc[start_check:end_check]

        # 检查向上突破
        for i in range(len(check_data)):
            if check_data.iloc[i]['high'] > center.high:
                return True, "up", check_data.iloc[i]['high']

        # 检查向下突破
        for i in range(len(check_data)):
            if check_data.iloc[i]['low'] < center.low:
                return True, "down", check_data.iloc[i]['low']

        return False, "unknown", None

    def get_current_center(self, current_index: int) -> Optional[Center]:
        """
        获取指定索引所在的中枢

        Parameters:
        -----------
        current_index : int
            当前索引

        Returns:
        --------
        Optional[Center]
            当前中枢
        """
        for center in self.centers:
            if center.start_index <= current_index <= center.end_index:
                return center
        return None

    def analyze_center_relationships(self) -> Dict:
        """
        分析中枢之间的关系

        Returns:
        --------
        Dict
            中枢关系分析结果
        """
        if len(self.centers) < 2:
            return {}

        relationships = {
            'total_centers': len(self.centers),
            'consolidation_centers': len([c for c in self.centers if c.center_type == CenterType.CONSOLIDATION]),
            'trend_centers': len([c for c in self.centers if c.center_type == CenterType.TREND]),
            'extension_centers': len([c for c in self.centers if c.center_type == CenterType.EXTENSION]),
            'avg_center_strength': np.mean([c.strength for c in self.centers]),
            'center_gaps': [],
            'overlapping_centers': []
        }

        # 分析中枢间距
        for i in range(len(self.centers) - 1):
            gap = self.centers[i + 1].start_index - self.centers[i].end_index
            relationships['center_gaps'].append(gap)

        # 分析重叠中枢
        for i in range(len(self.centers) - 1):
            center1 = self.centers[i]
            center2 = self.centers[i + 1]

            # 检查价格区间重叠
            overlap_low = max(center1.low, center2.low)
            overlap_high = min(center1.high, center2.high)

            if overlap_low < overlap_high:
                relationships['overlapping_centers'].append({
                    'centers': (i, i + 1),
                    'overlap_range': (overlap_low, overlap_high),
                    'overlap_width': overlap_high - overlap_low
                })

        return relationships