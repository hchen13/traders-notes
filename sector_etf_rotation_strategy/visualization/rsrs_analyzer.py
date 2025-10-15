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
        index_data: pd.DataFrame,
        rsrs_scores: pd.Series,
        signals: pd.Series,
        slopes: pd.Series,
        r2s: pd.Series,
        threshold: float = 0.7
    ) -> go.Figure:
        """
        创建完整的RSRS分析仪表盘（4子图布局）

        Args:
            index_data: 指数OHLC数据
            rsrs_scores: RSRS得分序列
            signals: 交易信号序列
            slopes: 斜率序列
            r2s: R²序列
            threshold: 信号阈值

        Returns:
            Figure对象
        """
        fig = make_subplots(
            rows=3, cols=2,
            subplot_titles=(
                '标的价格 & RSRS得分', '交易信号统计',
                '回归斜率', 'R²拟合度',
                'Z-score分布', '均线状态'
            ),
            specs=[
                [{"secondary_y": True}, {"type": "domain"}],  # 饼图需要domain类型
                [{}, {}],
                [{}, {}]
            ],
            vertical_spacing=0.08,
            horizontal_spacing=0.1,
            row_heights=[0.35, 0.3, 0.3]
        )

        # 1. 标的价格（主Y轴）
        fig.add_trace(
            go.Scatter(
                x=index_data.index,
                y=index_data['close'],
                name='标的价格',
                line=dict(color='#424242', width=1.5)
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
                line=dict(color='#2196F3', width=2)
            ),
            row=1, col=1,
            secondary_y=True
        )

        # 2. 交易信号统计（饼图）
        signal_counts = signals.value_counts()
        fig.add_trace(
            go.Pie(
                labels=signal_counts.index,
                values=signal_counts.values,
                marker=dict(
                    colors=[
                        self.colors['buy'] if x == 'BUY'
                        else self.colors['sell'] if x == 'SELL'
                        else self.colors['keep']
                        for x in signal_counts.index
                    ]
                ),
                hole=0.3
            ),
            row=1, col=2
        )

        # 3. 斜率
        fig.add_trace(
            go.Scatter(
                x=slopes.index,
                y=slopes.values,
                name='斜率',
                line=dict(color='#FF6B6B', width=1.5)
            ),
            row=2, col=1
        )

        # 4. R²
        fig.add_trace(
            go.Scatter(
                x=r2s.index,
                y=r2s.values,
                name='R²',
                line=dict(color='#4ECDC4', width=1.5),
                fill='tozeroy',
                fillcolor='rgba(78, 205, 196, 0.2)'
            ),
            row=2, col=2
        )

        # 5. Z-score分布
        zscore_series = (slopes - slopes.mean()) / slopes.std()
        fig.add_trace(
            go.Histogram(
                x=zscore_series.values,
                nbinsx=30,
                name='Z-score',
                marker_color='#9C27B0',
                opacity=0.7
            ),
            row=3, col=1
        )

        # 6. 20日均线状态
        ma20 = index_data['close'].rolling(window=20).mean()
        fig.add_trace(
            go.Scatter(
                x=index_data.index,
                y=index_data['close'],
                name='收盘价',
                line=dict(color='#424242', width=1)
            ),
            row=3, col=2
        )
        fig.add_trace(
            go.Scatter(
                x=ma20.index,
                y=ma20.values,
                name='MA20',
                line=dict(color='#FF9800', width=2)
            ),
            row=3, col=2
        )

        # 更新布局
        fig.update_layout(
            height=1200,
            title_text="RSRS择时系统完整分析",
            showlegend=True,
            template=THEME_CONFIG[self.theme]["template"],
            hovermode='x unified'  # 启用光标联动
        )
        
        # 同步时间序列子图的X轴范围，并设置初始显示范围
        x_min, x_max = index_data.index.min(), index_data.index.max()
        
        fig.update_xaxes(matches='x', range=[x_min, x_max], row=1, col=1)
        fig.update_xaxes(matches='x', range=[x_min, x_max], row=2, col=1)
        fig.update_xaxes(matches='x', range=[x_min, x_max], row=2, col=2)
        fig.update_xaxes(matches='x', range=[x_min, x_max], row=3, col=2)
        
        # Z-score分布图（直方图）的X轴自适应
        fig.update_xaxes(autorange=True, row=3, col=1)
        
        # 设置价格Y轴范围（使数据占据约90%的空间）
        if 'close' in index_data.columns:
            price_max = index_data['close'].max()
            price_min = index_data['close'].min()
            price_range = price_max - price_min
            margin = 0.05
            y_min = price_min - price_range * margin
            y_max = price_max + price_range * margin
            fig.update_yaxes(range=[y_min, y_max], row=1, col=1, secondary_y=False)

        return fig

