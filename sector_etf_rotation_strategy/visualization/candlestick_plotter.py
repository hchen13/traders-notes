"""
K线图绘制器

专门用于绘制ETF K线图的模块，支持：
- 基础K线图
- 成交量柱状图
- 均线叠加
- 动量回归线
"""

import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from sklearn.linear_model import LinearRegression
from typing import List, Optional
from .config import THEME_CONFIG


class CandlestickPlotter:
    """K线图专用绘制器"""

    def __init__(self, theme: str = "light"):
        """
        初始化K线图绘制器

        Args:
            theme: 主题名称（light或dark）
        """
        self.theme = theme
        self.colors = THEME_CONFIG[theme]["colors"]

    @staticmethod
    def create_basic_candlestick(df: pd.DataFrame, name: str = "K线") -> go.Candlestick:
        """
        创建基础K线图trace

        Args:
            df: OHLC数据，必须包含open, high, low, close列
            name: trace名称

        Returns:
            plotly Candlestick对象
        """
        return go.Candlestick(
            x=df.index,
            open=df['open'],
            high=df['high'],
            low=df['low'],
            close=df['close'],
            name=name,
            increasing_line_color='#26A69A',  # 绿色-上涨
            decreasing_line_color='#EF5350',  # 红色-下跌
            increasing_fillcolor='#26A69A',
            decreasing_fillcolor='#EF5350',
        )

    def add_volume_bar(self, fig: go.Figure, df: pd.DataFrame,
                       row: int = 2, col: int = 1) -> go.Figure:
        """
        添加成交量柱状图

        Args:
            fig: Figure对象
            df: 数据，必须包含close和volume列
            row: 子图行号
            col: 子图列号

        Returns:
            更新后的Figure对象
        """
        # 根据涨跌确定颜色
        colors = [
            self.colors['up'] if close >= open_price else self.colors['down']
            for close, open_price in zip(df['close'], df['open'])
        ]

        fig.add_trace(
            go.Bar(
                x=df.index,
                y=df['volume'],
                name='成交量',
                marker_color=colors,
                opacity=0.5,
                showlegend=False
            ),
            row=row, col=col
        )

        return fig

    def add_ma_lines(self, fig: go.Figure, df: pd.DataFrame,
                     periods: List[int] = [5, 10, 20],
                     row: int = 1, col: int = 1) -> go.Figure:
        """
        添加均线

        Args:
            fig: Figure对象
            df: 数据，必须包含close列
            periods: 均线周期列表
            row: 子图行号
            col: 子图列号

        Returns:
            更新后的Figure对象
        """
        ma_colors = ['#FF6B6B', '#4ECDC4', '#45B7D1']

        for i, period in enumerate(periods):
            ma = df['close'].rolling(window=period).mean()
            color = ma_colors[i % len(ma_colors)]

            fig.add_trace(
                go.Scatter(
                    x=df.index,
                    y=ma,
                    name=f'MA{period}',
                    line=dict(color=color, width=1),
                    opacity=0.7
                ),
                row=row, col=col
            )

        return fig

    def add_regression_line(self, fig: go.Figure, df: pd.DataFrame,
                           window: int = 20,
                           row: int = 1, col: int = 1,
                           add_annotation: bool = True,
                           subplot_index: int = None) -> go.Figure:
        """
        添加动量回归线（只显示最后一天的回归线段，覆盖过去window天）

        Args:
            fig: Figure对象
            df: 数据，必须包含close列
            window: 回归窗口天数
            row: 子图行号
            col: 子图列号
            add_annotation: 是否添加注释框（斜率、R²、得分）
            subplot_index: subplot索引（0-based），用于确定轴引用

        Returns:
            更新后的Figure对象和回归统计信息(slope, r_squared, score)的元组，
            如果不添加注释则只返回Figure
        """
        if len(df) < window:
            return fig

        # 只计算最后一个窗口的回归线
        window_data = df.iloc[-window:]
        x = np.arange(window).reshape(-1, 1)
        y = window_data['close'].values

        # 归一化
        y_normalized = y / y[0]

        # 线性回归
        lr = LinearRegression()
        lr.fit(x, y_normalized)

        slope = lr.coef_[0]
        r_squared = lr.score(x, y_normalized)

        # 只计算起点和终点的回归值（形成一条直线）
        start_point = lr.predict([[0]])[0] * y[0]
        end_point = lr.predict([[window - 1]])[0] * y[0]

        # 根据斜率确定颜色
        color = self.colors['regression_up'] if slope > 0 else self.colors['regression_down']

        # 添加回归线（只显示起点和终点，形成一条直线）
        trace = go.Scatter(
            x=[window_data.index[0], window_data.index[-1]],
            y=[start_point, end_point],
            name=f'回归线({window}日)',
            line=dict(color=color, width=3),
            opacity=0.8,
            mode='lines'
        )
        
        # 检查fig是否有subplot结构
        try:
            fig.add_trace(trace, row=row, col=col)
        except Exception:
            # 如果不是subplot，直接添加
            fig.add_trace(trace)

        # 如果不需要添加注释，直接返回
        if not add_annotation:
            return fig, slope, r_squared, (10000 * slope * r_squared)
        
        # 添加注释（显示斜率和R²）
        score = 10000 * slope * r_squared

        annotation_text = (
            f"斜率: {slope:.4f}<br>"
            f"R²: {r_squared:.2%}<br>"
            f"得分: {score:.2f}"
        )
        
        # 根据主题选择合适的背景色和文字颜色
        if self.theme == 'dark':
            bgcolor = "rgba(50,50,50,0.9)"
            font_color = "white"
        else:
            bgcolor = "rgba(255,255,255,0.9)"
            font_color = "black"

        # 检查是否为subplot（通过检查layout中是否有xaxis2等）
        is_subplot = 'xaxis2' in fig.layout or hasattr(fig, '_grid_ref')
        
        if is_subplot and subplot_index is not None:
            # 在subplot中，需要使用特定子图的domain坐标系
            # Plotly的subplot轴命名：第一个是x/y，后续是x2/y2, x3/y3...
            if subplot_index == 0:
                xref, yref = "x domain", "y domain"
            else:
                xref = f"x{subplot_index + 1} domain"
                yref = f"y{subplot_index + 1} domain"
            
            fig.add_annotation(
                xref=xref, yref=yref,
                x=0.02, y=0.98,
                text=annotation_text,
                showarrow=False,
                bgcolor=bgcolor,
                bordercolor=color,
                borderwidth=2,
                font=dict(size=11, color=font_color),
                xanchor='left',
                yanchor='top'
            )
        else:
            # 不是subplot，使用paper坐标
            fig.add_annotation(
                xref="paper", yref="paper",
                x=0.02, y=0.98,
                text=annotation_text,
                showarrow=False,
                bgcolor=bgcolor,
                bordercolor=color,
                borderwidth=2,
                font=dict(size=11, color=font_color),
                xanchor='left',
                yanchor='top'
            )

        return fig

    def create_subplot_figure(self, with_volume: bool = True) -> go.Figure:
        """
        创建带子图的Figure（K线+成交量）

        Args:
            with_volume: 是否包含成交量子图

        Returns:
            Figure对象
        """
        if with_volume:
            fig = make_subplots(
                rows=2, cols=1,
                shared_xaxes=True,
                vertical_spacing=0.05,
                row_heights=[0.75, 0.25],
                subplot_titles=('价格', '成交量')
            )
        else:
            fig = go.Figure()

        return fig

