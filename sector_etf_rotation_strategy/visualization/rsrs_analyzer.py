"""
RSRS择时系统可视化分析器

提供RSRS指标的完整可视化分析，包括：
- RSRS得分时间序列
- 交易信号标记
- 斜率和R²分析
- Z-score分布
"""

import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from typing import Dict, Optional
from .config import THEME_CONFIG


class RsrsAnalyzer:
    """RSRS择时系统可视化分析器"""

    def __init__(self, theme: str = "light"):
        """
        初始化RSRS分析器

        Args:
            theme: 主题名称（light或dark）
        """
        self.theme = theme
        self.colors = THEME_CONFIG[theme]["colors"]

    def plot_rsrs_score_with_signals(
        self,
        rsrs_scores: pd.Series,
        signals: pd.Series,
        threshold: float = 0.7
    ) -> go.Figure:
        """
        绘制RSRS得分和交易信号

        Args:
            rsrs_scores: RSRS得分序列
            signals: 交易信号序列（BUY/SELL/KEEP）
            threshold: 信号阈值

        Returns:
            Figure对象
        """
        fig = go.Figure()

        # 添加RSRS得分曲线
        fig.add_trace(go.Scatter(
            x=rsrs_scores.index,
            y=rsrs_scores.values,
            name='RSRS得分',
            line=dict(color='#2196F3', width=2),
            fill='tonexty',
            fillcolor='rgba(33, 150, 243, 0.1)'
        ))

        # 添加阈值线
        fig.add_hline(
            y=threshold, line_dash="dash",
            line_color=self.colors['buy'],
            annotation_text=f"买入线 (+{threshold})",
            annotation_position="right"
        )
        fig.add_hline(
            y=-threshold, line_dash="dash",
            line_color=self.colors['sell'],
            annotation_text=f"卖出线 (-{threshold})",
            annotation_position="right"
        )
        fig.add_hline(
            y=0, line_dash="dot",
            line_color="gray",
            opacity=0.5
        )

        # 添加背景区域
        fig.add_hrect(
            y0=threshold, y1=rsrs_scores.max(),
            fillcolor=self.colors['buy'],
            opacity=0.1,
            line_width=0,
            annotation_text="买入区",
            annotation_position="top left"
        )
        fig.add_hrect(
            y0=-threshold, y1=rsrs_scores.min(),
            fillcolor=self.colors['sell'],
            opacity=0.1,
            line_width=0,
            annotation_text="卖出区",
            annotation_position="bottom left"
        )

        # 添加交易信号标记
        buy_signals = signals[signals == 'BUY']
        sell_signals = signals[signals == 'SELL']

        if len(buy_signals) > 0:
            fig.add_trace(go.Scatter(
                x=buy_signals.index,
                y=rsrs_scores.loc[buy_signals.index],
                mode='markers',
                name='买入信号',
                marker=dict(
                    symbol='triangle-up',
                    size=12,
                    color=self.colors['buy'],
                    line=dict(color='white', width=1)
                )
            ))

        if len(sell_signals) > 0:
            fig.add_trace(go.Scatter(
                x=sell_signals.index,
                y=rsrs_scores.loc[sell_signals.index],
                mode='markers',
                name='卖出信号',
                marker=dict(
                    symbol='triangle-down',
                    size=12,
                    color=self.colors['sell'],
                    line=dict(color='white', width=1)
                )
            ))

        fig.update_layout(
            title='RSRS择时信号分析',
            xaxis_title='日期',
            yaxis_title='RSRS得分',
            hovermode='x unified',
            template=THEME_CONFIG[self.theme]["template"]
        )

        return fig

    def plot_slope_r2_analysis(
        self,
        slopes: pd.Series,
        r2s: pd.Series
    ) -> go.Figure:
        """
        绘制斜率和R²分析（双子图）

        Args:
            slopes: 斜率序列
            r2s: R²序列

        Returns:
            Figure对象
        """
        fig = make_subplots(
            rows=2, cols=1,
            shared_xaxes=True,
            subplot_titles=('回归斜率', 'R²（拟合度）'),
            vertical_spacing=0.1
        )

        # 斜率图
        fig.add_trace(
            go.Scatter(
                x=slopes.index,
                y=slopes.values,
                name='斜率',
                line=dict(color='#FF6B6B', width=2)
            ),
            row=1, col=1
        )

        # 添加斜率零线
        fig.add_hline(
            y=0, line_dash="dot",
            line_color="gray",
            row=1, col=1
        )

        # R²图
        fig.add_trace(
            go.Scatter(
                x=r2s.index,
                y=r2s.values,
                name='R²',
                line=dict(color='#4ECDC4', width=2),
                fill='tozeroy',
                fillcolor='rgba(78, 205, 196, 0.2)'
            ),
            row=2, col=1
        )

        # 添加R²参考线
        fig.add_hline(
            y=0.8, line_dash="dash",
            line_color="green",
            annotation_text="高拟合度",
            row=2, col=1
        )

        fig.update_xaxes(title_text="日期", row=2, col=1)
        fig.update_yaxes(title_text="斜率值", row=1, col=1)
        fig.update_yaxes(title_text="R²值", row=2, col=1)

        fig.update_layout(
            height=600,
            hovermode='x unified',
            template=THEME_CONFIG[self.theme]["template"]
        )

        return fig

    def plot_zscore_distribution(
        self,
        zscore_series: pd.Series,
        current_zscore: Optional[float] = None
    ) -> go.Figure:
        """
        绘制Z-score分布直方图

        Args:
            zscore_series: Z-score序列
            current_zscore: 当前Z-score值（可选，用于标记）

        Returns:
            Figure对象
        """
        fig = go.Figure()

        # 直方图
        fig.add_trace(go.Histogram(
            x=zscore_series.values,
            nbinsx=50,
            name='Z-score分布',
            marker_color='#9C27B0',
            opacity=0.7
        ))

        # 添加正态分布参考线
        mean = zscore_series.mean()
        std = zscore_series.std()

        x_range = np.linspace(zscore_series.min(), zscore_series.max(), 100)
        normal_curve = (1 / (std * np.sqrt(2 * np.pi))) * \
                      np.exp(-0.5 * ((x_range - mean) / std) ** 2)

        # 缩放正态曲线以匹配直方图
        scale_factor = len(zscore_series) * (zscore_series.max() - zscore_series.min()) / 50

        fig.add_trace(go.Scatter(
            x=x_range,
            y=normal_curve * scale_factor,
            name='理论正态分布',
            line=dict(color='red', width=2, dash='dash')
        ))

        # 标记当前值
        if current_zscore is not None:
            fig.add_vline(
                x=current_zscore,
                line_dash="dash",
                line_color="green",
                annotation_text=f"当前值: {current_zscore:.2f}",
                annotation_position="top"
            )

        fig.update_layout(
            title='Z-score分布分析',
            xaxis_title='Z-score值',
            yaxis_title='频数',
            template=THEME_CONFIG[self.theme]["template"],
            showlegend=True
        )

        return fig

    def create_rsrs_dashboard(
        self,
        price_data: pd.DataFrame,
        rsrs_scores: pd.Series,
        signals: pd.Series,
        slopes: pd.Series,
        r2s: pd.Series,
        threshold: float = 0.7,
        symbol_name: Optional[str] = None
    ) -> go.Figure:
        """
        创建完整的RSRS分析仪表盘（增强版3×2布局）

        Args:
            price_data: 价格OHLCV数据（ETF或指数）
            rsrs_scores: RSRS得分序列
            signals: 交易信号序列
            slopes: 斜率序列
            r2s: R²序列
            threshold: 信号阈值
            symbol_name: 标的名称（可选，格式："ETF名称(代码)"）

        Returns:
            Figure对象
        """
        # 确保价格数据有正确的OHLCV列
        required_columns = ['open', 'high', 'low', 'close']
        missing_columns = [col for col in required_columns if col not in price_data.columns]
        if missing_columns:
            raise ValueError(f"price_data缺少必要的OHLCV列: {missing_columns}")

        # 构建动态标题
        title = f"{symbol_name} - RSRS择时系统分析" if symbol_name else "RSRS择时系统分析"

        # 创建3×2子图布局
        fig = make_subplots(
            rows=3, cols=2,
            subplot_titles=(
                'K线图 & RSRS得分', '交易信号统计',
                '回归斜率时间序列', 'R²拟合度时间序列',
                'Z-score时间序列', 'Z-score分布'
            ),
            specs=[
                [{"secondary_y": True}, {"type": "domain"}],  # K线图+RSRS | 饼图
                [{}, {}],  # 斜率 | R²
                [{}, {}]   # Z-score时序 | Z-score分布
            ],
            vertical_spacing=0.08,
            horizontal_spacing=0.1,
            row_heights=[0.35, 0.3, 0.35]
        )

        # 1. K线图（主Y轴）- 完全禁用默认交互功能
        fig.add_trace(
            go.Candlestick(
                x=price_data.index,
                open=price_data['open'],
                high=price_data['high'],
                low=price_data['low'],
                close=price_data['close'],
                name='K线',
                increasing_line_color=self.colors.get('up', '#26A69A'),
                decreasing_line_color=self.colors.get('down', '#EF5350'),
                increasing_fillcolor=self.colors.get('up', '#26A69A'),
                decreasing_fillcolor=self.colors.get('down', '#EF5350')
            ),
            row=1, col=1,
            secondary_y=False
        )

        # RSRS得分（副Y轴）
        fig.add_trace(
            go.Scatter(
                x=rsrs_scores.index,
                y=rsrs_scores.values,
                name='RSRS得分',
                line=dict(color='#2196F3', width=2),
                hovertemplate='日期: %{x}<br>RSRS得分: %{y:.3f}<extra></extra>'
            ),
            row=1, col=1,
            secondary_y=True
        )

        # 添加RSRS阈值区域填充
        # 买入区域 (threshold 到最大值)
        fig.add_hrect(
            y0=threshold,
            y1=rsrs_scores.max(),
            fillcolor=self.colors.get('buy', '#00E676'),
            opacity=0.1,
            line_width=0,
            row=1, col=1,
            secondary_y=True
        )
        # 卖出区域 (最小值到 -threshold)
        fig.add_hrect(
            y0=rsrs_scores.min(),
            y1=-threshold,
            fillcolor=self.colors.get('sell', '#FF1744'),
            opacity=0.1,
            line_width=0,
            row=1, col=1,
            secondary_y=True
        )
        # 中性区域 (-threshold 到 +threshold)
        fig.add_hrect(
            y0=-threshold,
            y1=threshold,
            fillcolor="gray",
            opacity=0.05,
            line_width=0,
            row=1, col=1,
            secondary_y=True
        )
        # 添加阈值线（细线）
        fig.add_hline(
            y=threshold,
            line_dash="dash",
            line_color=self.colors.get('buy', '#00E676'),
            opacity=0.6,
            line_width=1,
            row=1, col=1,
            secondary_y=True
        )
        fig.add_hline(
            y=-threshold,
            line_dash="dash",
            line_color=self.colors.get('sell', '#FF1744'),
            opacity=0.6,
            line_width=1,
            row=1, col=1,
            secondary_y=True
        )
        # 零线
        fig.add_hline(
            y=0,
            line_dash="dot",
            line_color="gray",
            opacity=0.5,
            line_width=1,
            row=1, col=1,
            secondary_y=True
        )

        # 添加交易信号标记
        buy_signals = signals[signals == 'BUY']
        sell_signals = signals[signals == 'SELL']

        if len(buy_signals) > 0:
            # 获取买入信号对应日期的收盘价
            buy_prices = price_data.loc[buy_signals.index, 'close']
            fig.add_trace(
                go.Scatter(
                    x=buy_signals.index,
                    y=buy_prices,
                    mode='markers',
                    name='买入信号',
                    marker=dict(
                        symbol='triangle-up',
                        size=12,
                        color=self.colors.get('buy', '#00E676'),
                        line=dict(color='white', width=2)
                    ),
                    hovertemplate='日期: %{x}<br>买入信号<br>价格: %{y:.3f}<br>RSRS: %{text:.3f}<extra></extra>',
                    text=[f"{rsrs_scores.loc[date]:.3f}" for date in buy_signals.index]
                ),
                row=1, col=1,
                secondary_y=False  # 放在主Y轴（价格轴）
            )

        if len(sell_signals) > 0:
            # 获取卖出信号对应日期的收盘价
            sell_prices = price_data.loc[sell_signals.index, 'close']
            fig.add_trace(
                go.Scatter(
                    x=sell_signals.index,
                    y=sell_prices,
                    mode='markers',
                    name='卖出信号',
                    marker=dict(
                        symbol='triangle-down',
                        size=12,
                        color=self.colors.get('sell', '#FF1744'),
                        line=dict(color='white', width=2)
                    ),
                    hovertemplate='日期: %{x}<br>卖出信号<br>价格: %{y:.3f}<br>RSRS: %{text:.3f}<extra></extra>',
                    text=[f"{rsrs_scores.loc[date]:.3f}" for date in sell_signals.index]
                ),
                row=1, col=1,
                secondary_y=False  # 放在主Y轴（价格轴）
            )

        # 2. 交易信号统计（饼图）
        signal_counts = signals.value_counts()
        fig.add_trace(
            go.Pie(
                labels=signal_counts.index,
                values=signal_counts.values,
                name="信号分布",
                marker=dict(
                    colors=[
                        self.colors.get('buy', '#00E676') if x == 'BUY'
                        else self.colors.get('sell', '#FF1744') if x == 'SELL'
                        else self.colors.get('keep', '#FFA726')
                        for x in signal_counts.index
                    ]
                ),
                hole=0.3,
                hovertemplate='信号类型: %{label}<br>数量: %{value}<br>占比: %{percent}<extra></extra>'
            ),
            row=1, col=2
        )

        # 3. 斜率时间序列
        fig.add_trace(
            go.Scatter(
                x=slopes.index,
                y=slopes.values,
                name='斜率',
                line=dict(color='#FF6B6B', width=1.5),
                hovertemplate='日期: %{x}<br>斜率: %{y:.4f}<extra></extra>'
            ),
            row=2, col=1
        )
        # 斜率零线
        fig.add_shape(
            type="line",
            x0=price_data.index.min(),
            x1=price_data.index.max(),
            y0=0,
            y1=0,
            line=dict(
                color="gray",
                width=1,
                dash="dot"
            ),
            row=2, col=1
        )

        # 4. R²时间序列
        fig.add_trace(
            go.Scatter(
                x=r2s.index,
                y=r2s.values,
                name='R²',
                line=dict(color='#4ECDC4', width=1.5),
                fill='tozeroy',
                fillcolor='rgba(78, 205, 196, 0.2)',
                hovertemplate='日期: %{x}<br>R²: %{y:.3f}<extra></extra>'
            ),
            row=2, col=2
        )
        # R²参考线
        fig.add_shape(
            type="line",
            x0=price_data.index.min(),
            x1=price_data.index.max(),
            y0=0.8,
            y1=0.8,
            line=dict(
                color="green",
                width=1,
                dash="dash"
            ),
            row=2, col=2
        )
        # 添加高拟合度标注
        fig.add_annotation(
            x=price_data.index.max(),
            y=0.8,
            text="高拟合度",
            showarrow=True,
            arrowhead=2,
            arrowsize=1,
            arrowwidth=2,
            arrowcolor="green",
            ax=20,
            ay=-30,
            row=2, col=2
        )

        # 5. Z-score时间序列
        zscore_series = (slopes - slopes.mean()) / slopes.std()
        fig.add_trace(
            go.Scatter(
                x=zscore_series.index,
                y=zscore_series.values,
                name='Z-score',
                line=dict(color='#9C27B0', width=1.5),
                hovertemplate='日期: %{x}<br>Z-score: %{y:.2f}<extra></extra>'
            ),
            row=3, col=1
        )
        # Z-score阈值线
        fig.add_shape(
            type="line",
            x0=zscore_series.index.min(),
            x1=zscore_series.index.max(),
            y0=2,
            y1=2,
            line=dict(
                color="red",
                width=1,
                dash="dash"
            ),
            row=3, col=1
        )
        fig.add_shape(
            type="line",
            x0=zscore_series.index.min(),
            x1=zscore_series.index.max(),
            y0=-2,
            y1=-2,
            line=dict(
                color="red",
                width=1,
                dash="dash"
            ),
            row=3, col=1
        )
        fig.add_shape(
            type="line",
            x0=zscore_series.index.min(),
            x1=zscore_series.index.max(),
            y0=0,
            y1=0,
            line=dict(
                color="gray",
                width=1,
                dash="dot"
            ),
            row=3, col=1
        )
        # 添加标注
        fig.add_annotation(
            x=zscore_series.index.max(),
            y=2,
            text="+2σ",
            showarrow=True,
            arrowhead=2,
            arrowsize=1,
            arrowwidth=2,
            arrowcolor="red",
            ax=20,
            ay=-30,
            row=3, col=1
        )
        fig.add_annotation(
            x=zscore_series.index.max(),
            y=-2,
            text="-2σ",
            showarrow=True,
            arrowhead=2,
            arrowsize=1,
            arrowwidth=2,
            arrowcolor="red",
            ax=20,
            ay=30,
            row=3, col=1
        )

        # 6. Z-score分布直方图
        fig.add_trace(
            go.Histogram(
                x=zscore_series.values,
                nbinsx=30,
                name='Z-score分布',
                marker_color='#9C27B0',
                opacity=0.7,
                hovertemplate='Z-score范围: %{x}<br>频数: %{y}<extra></extra>'
            ),
            row=3, col=2
        )

        # 更新布局 - 禁用交互功能
        fig.update_layout(
            height=1400,
            title_text=title,
            showlegend=True,
            template=THEME_CONFIG[self.theme]["template"],
            hovermode='x unified'
        )

        # 同步时间序列子图的X轴范围，完全禁用所有交互功能
        x_min, x_max = price_data.index.min(), price_data.index.max()

        # 设置时间序列子图的同步X轴（排除饼图位置(1,2)）
        # 完全禁用rangeslider, rangeselector等所有交互组件
        time_series_axes = [
            (1, 1),  # K线图+RSRS
            (2, 1),  # 斜率
            (2, 2),  # R²
            (3, 1)   # Z-score时序
        ]
        for row, col in time_series_axes:
            fig.update_xaxes(
                range=[x_min, x_max],
                row=row,
                col=col,
                rangeslider_visible=False,
                rangeselector_visible=False,
                showspikes=False,
                fixedrange=True
            )

        # Z-score时间序列配置（完全禁用交互功能）
        fig.update_xaxes(
            range=[x_min, x_max],
            row=3, col=1,
            rangeslider_visible=False,
            rangeselector_visible=False,
            showspikes=False,
            fixedrange=True
        )

        # Z-score分布图（直方图）的X轴自适应
        fig.update_xaxes(
            autorange=True,
            row=3, col=2,
            rangeslider_visible=False,
            rangeselector_visible=False,
            showspikes=False,
            fixedrange=True
        )

        # 设置Y轴标题
        fig.update_yaxes(title_text="价格", row=1, col=1, secondary_y=False)
        fig.update_yaxes(title_text="RSRS得分", row=1, col=1, secondary_y=True)
        fig.update_yaxes(title_text="斜率值", row=2, col=1)
        fig.update_yaxes(title_text="R²值", row=2, col=2)
        fig.update_yaxes(title_text="Z-score值", row=3, col=1)
        fig.update_yaxes(title_text="频数", row=3, col=2)

        # 设置K线图Y轴范围（使数据占据约90%的空间）
        if 'high' in price_data.columns and 'low' in price_data.columns:
            price_max = price_data['high'].max()
            price_min = price_data['low'].min()
            price_range = price_max - price_min
            margin = 0.05
            y_min = price_min - price_range * margin
            y_max = price_max + price_range * margin
            if y_min < 0:
                y_min = 0
            fig.update_yaxes(range=[y_min, y_max], row=1, col=1, secondary_y=False)

        return fig

