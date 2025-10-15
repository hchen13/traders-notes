"""
分型分析器 - 缠论基础几何结构
Fractal Analyzer - Basic Geometry of Interweaving Theory

实现缠论中的分型、笔的识别和分析
"""

import numpy as np
import pandas as pd
from typing import List, Tuple, Optional
from dataclasses import dataclass
from enum import Enum


class FractalType(Enum):
    """分型类型枚举"""
    TOP = "top"        # 顶分型
    BOTTOM = "bottom"  # 底分型
    NONE = "none"      # 无分型


@dataclass
class Fractal:
    """分型数据结构"""
    index: int          # 分型位置
    fractal_type: FractalType  # 分型类型
    high: float         # 分型高点
    low: float          # 分型低点
    strength: float     # 分型强度


@dataclass
class Stroke:
    """笔数据结构"""
    start_index: int     # 笔的开始位置
    end_index: int       # 笔的结束位置
    start_price: float   # 笔的开始价格
    end_price: float     # 笔的结束价格
    direction: str       # 笔的方向：'up' 或 'down'
    length: float        # 笔的长度
    duration: int        # 笔的持续K线数量


class FractalAnalyzer:
    """
    分型分析器

    实现缠论中分型的识别和笔的构建：
    - 顶分型：第二K线高点是相邻三K线高点中最高的，而低点也是相邻三K线低点中最高的
    - 底分型：第二K线低点是相邻三K线低点中最低的，而高点也是相邻三K线高点中最低的
    """

    def __init__(self):
        self.fractals: List[Fractal] = []
        self.strokes: List[Stroke] = []

    def identify_fractals(self, df: pd.DataFrame) -> List[Fractal]:
        """
        识别K线图中的所有分型

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据，必须包含high, low列

        Returns:
        --------
        List[Fractal]
            识别出的分型列表
        """
        if len(df) < 3:
            return []

        fractals = []

        for i in range(1, len(df) - 1):
            # 获取连续三根K线
            prev_candle = df.iloc[i - 1]
            current_candle = df.iloc[i]
            next_candle = df.iloc[i + 1]

            # 检查顶分型
            if self._is_top_fractal(prev_candle, current_candle, next_candle):
                strength = self._calculate_fractal_strength(df, i, FractalType.TOP)
                fractal = Fractal(
                    index=i,
                    fractal_type=FractalType.TOP,
                    high=current_candle['high'],
                    low=current_candle['low'],
                    strength=strength
                )
                fractals.append(fractal)

            # 检查底分型
            elif self._is_bottom_fractal(prev_candle, current_candle, next_candle):
                strength = self._calculate_fractal_strength(df, i, FractalType.BOTTOM)
                fractal = Fractal(
                    index=i,
                    fractal_type=FractalType.BOTTOM,
                    high=current_candle['high'],
                    low=current_candle['low'],
                    strength=strength
                )
                fractals.append(fractal)

        self.fractals = fractals
        return fractals

    def _is_top_fractal(self, prev: pd.Series, current: pd.Series, next: pd.Series) -> bool:
        """判断是否为顶分型"""
        # 第二K线高点是相邻三K线高点中最高的
        highest_high = max(prev['high'], current['high'], next['high'])
        if current['high'] != highest_high:
            return False

        # 低点也是相邻三K线低点中最高的
        highest_low = max(prev['low'], current['low'], next['low'])
        return current['low'] == highest_low

    def _is_bottom_fractal(self, prev: pd.Series, current: pd.Series, next: pd.Series) -> bool:
        """判断是否为底分型"""
        # 第二K线低点是相邻三K线低点中最低的
        lowest_low = min(prev['low'], current['low'], next['low'])
        if current['low'] != lowest_low:
            return False

        # 高点也是相邻三K线高点中最低的
        lowest_high = min(prev['high'], current['high'], next['high'])
        return current['high'] == lowest_high

    def _calculate_fractal_strength(self, df: pd.DataFrame, index: int, fractal_type: FractalType) -> float:
        """
        计算分型强度

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        index : int
            分型位置
        fractal_type : FractalType
            分型类型

        Returns:
        --------
        float
            分型强度值
        """
        current_candle = df.iloc[index]

        if fractal_type == FractalType.TOP:
            # 顶分型强度：基于实体大小和上影线长度
            body_size = current_candle['open'] - current_candle['close']
            upper_shadow = current_candle['high'] - max(current_candle['open'], current_candle['close'])
            strength = abs(body_size) / (upper_shadow + 0.001) if upper_shadow > 0 else abs(body_size)
        else:
            # 底分型强度：基于实体大小和下影线长度
            body_size = current_candle['close'] - current_candle['open']
            lower_shadow = min(current_candle['open'], current_candle['close']) - current_candle['low']
            strength = abs(body_size) / (lower_shadow + 0.001) if lower_shadow > 0 else abs(body_size)

        # 考虑成交量因素
        if 'volume' in df.columns:
            volume_factor = current_candle['volume'] / df['volume'].mean()
            strength *= min(volume_factor, 3.0)  # 限制成交量影响

        return strength

    def build_strokes(self, df: pd.DataFrame, fractals: List[Fractal]) -> List[Stroke]:
        """
        根据分型构建笔

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        fractals : List[Fractal]
            分型列表

        Returns:
        --------
        List[Stroke]
            构建出的笔列表
        """
        if len(fractals) < 2:
            return []

        strokes = []
        i = 0

        while i < len(fractals) - 1:
            current_fractal = fractals[i]
            next_fractal = fractals[i + 1]

            # 检查是否符合结合律要求（顶底相间）
            if self._can_form_stroke(current_fractal, next_fractal):
                # 创建笔
                stroke = self._create_stroke(df, current_fractal, next_fractal)
                if stroke:
                    strokes.append(stroke)
                    i += 1  # 移动到下一个分型
                else:
                    i += 1  # 跳过无法形成笔的分型组合
            else:
                i += 1

        self.strokes = strokes
        return strokes

    def _can_form_stroke(self, fractal1: Fractal, fractal2: Fractal) -> bool:
        """检查两个分型是否可以形成笔"""
        # 必须是相邻的分型
        if abs(fractal1.index - fractal2.index) <= 1:
            return False

        # 必须是顶底相间
        if fractal1.fractal_type == fractal2.fractal_type:
            return False

        return True

    def _create_stroke(self, df: pd.DataFrame, start_fractal: Fractal, end_fractal: Fractal) -> Optional[Stroke]:
        """创建笔对象"""
        start_candle = df.iloc[start_fractal.index]
        end_candle = df.iloc[end_fractal.index]

        # 确定笔的方向
        if start_fractal.fractal_type == FractalType.BOTTOM and end_fractal.fractal_type == FractalType.TOP:
            direction = 'up'
            start_price = start_fractal.low
            end_price = end_fractal.high
        elif start_fractal.fractal_type == FractalType.TOP and end_fractal.fractal_type == FractalType.BOTTOM:
            direction = 'down'
            start_price = start_fractal.high
            end_price = end_fractal.low
        else:
            return None

        # 计算笔的长度和持续时间
        length = abs(end_price - start_price)
        duration = end_fractal.index - start_fractal.index

        stroke = Stroke(
            start_index=start_fractal.index,
            end_index=end_fractal.index,
            start_price=start_price,
            end_price=end_price,
            direction=direction,
            length=length,
            duration=duration
        )

        return stroke

    def get_fractal_points(self, df: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
        """
        获取所有分型点的坐标，用于绘制

        Returns:
        --------
        Tuple[np.ndarray, np.ndarray]
            (分型位置索引, 分型价格)
        """
        if not self.fractals:
            return np.array([]), np.array([])

        indices = []
        prices = []

        for fractal in self.fractals:
            indices.append(fractal.index)
            if fractal.fractal_type == FractalType.TOP:
                prices.append(fractal.high)
            else:
                prices.append(fractal.low)

        return np.array(indices), np.array(prices)

    def get_stroke_lines(self) -> List[Tuple[int, int, float, float]]:
        """
        获取所有笔的线段数据，用于绘制

        Returns:
        --------
        List[Tuple[int, int, float, float]]
            [(start_index, end_index, start_price, end_price), ...]
        """
        lines = []
        for stroke in self.strokes:
            lines.append((
                stroke.start_index,
                stroke.end_index,
                stroke.start_price,
                stroke.end_price
            ))
        return lines

    def analyze_stroke_statistics(self) -> dict:
        """
        分析笔的统计信息

        Returns:
        --------
        dict
            笔的统计信息
        """
        if not self.strokes:
            return {}

        up_strokes = [s for s in self.strokes if s.direction == 'up']
        down_strokes = [s for s in self.strokes if s.direction == 'down']

        up_lengths = [s.length for s in up_strokes]
        down_lengths = [s.length for s in down_strokes]

        stats = {
            'total_strokes': len(self.strokes),
            'up_strokes_count': len(up_strokes),
            'down_strokes_count': len(down_strokes),
            'avg_stroke_length': np.mean([s.length for s in self.strokes]),
            'avg_up_stroke_length': np.mean(up_lengths) if up_lengths else 0,
            'avg_down_stroke_length': np.mean(down_lengths) if down_lengths else 0,
            'avg_stroke_duration': np.mean([s.duration for s in self.strokes]),
            'max_stroke_length': max([s.length for s in self.strokes]),
            'min_stroke_length': min([s.length for s in self.strokes])
        }

        return stats