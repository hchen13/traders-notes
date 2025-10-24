"""
可视化引擎主类

集成所有可视化组件，提供统一的可视化接口
"""

import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from typing import Dict, List, Optional
from .candlestick_plotter import CandlestickPlotter
from .rsrs_analyzer import RsrsAnalyzer
from .backtest_dashboard import BacktestDashboard
from .interactive_components import InteractiveComponents
from .config import THEME_CONFIG, DEFAULT_LAYOUT, CHINA_HOLIDAYS


class VisualizationEngine:
    """
    可视化引擎主类

    提供完整的可视化功能，包括：
    - ETF K线图表
    - 多ETF对比
    - RSRS择时分析
    - 回测结果仪表盘

    使用示例:
        >>> vis_engine = VisualizationEngine(theme="light")
        >>> fig = vis_engine.create_candlestick_chart(etf_data, "AI ETF")
        >>> fig.show()
    """

    def __init__(self, theme: str = "light"):
        """
        初始化可视化引擎

        Args:
            theme: 主题名称（light或dark）

        Raises:
            ValueError: 当主题不存在时
        """
        if theme not in THEME_CONFIG:
            raise ValueError(f"主题 '{theme}' 不存在，可选: {list(THEME_CONFIG.keys())}")

        self.theme = theme
        self.colors = THEME_CONFIG[theme]["colors"]
        self.template = THEME_CONFIG[theme]["template"]

        # 初始化各个组件
        self.candlestick_plotter = CandlestickPlotter(theme)
        self.rsrs_analyzer = RsrsAnalyzer(theme)
        self.backtest_dashboard = BacktestDashboard(theme)
        self.interactive = InteractiveComponents()

    def create_candlestick_chart(
        self,
        etf_data: pd.DataFrame,
        etf_name: str,
        show_volume: bool = True,
        show_regression: bool = False,
        regression_window: int = 20,
        ma_periods: Optional[List[int]] = None
    ) -> go.Figure:
        """
        创建单个ETF的K线图

        Args:
            etf_data: ETF OHLCV数据，索引为日期
            etf_name: ETF名称
            show_volume: 是否显示成交量
            show_regression: 是否显示动量回归线
            regression_window: 回归计算窗口
            ma_periods: 均线周期列表（如[5, 10, 20]）

        Returns:
            plotly Figure对象
        """
        # 确保数据使用日期索引
        etf_data = self._ensure_datetime_index(etf_data)
        
        # 创建子图
        if show_volume:
            fig = self.candlestick_plotter.create_subplot_figure(with_volume=True)
            row_k, row_v = 1, 2
        else:
            fig = go.Figure()
            row_k, row_v = 1, 1

        # 添加K线
        candlestick = self.candlestick_plotter.create_basic_candlestick(
            etf_data, name=etf_name
        )
        if show_volume:
            fig.add_trace(candlestick, row=row_k, col=1)
        else:
            fig.add_trace(candlestick)

        # 添加均线
        if ma_periods:
            fig = self.candlestick_plotter.add_ma_lines(
                fig, etf_data, periods=ma_periods, row=row_k, col=1
            )

        # 添加回归线
        if show_regression:
            # 对于单ETF图表，如果有subplot（show_volume=True），subplot_index=0（价格图）
            # 如果没有subplot，subplot_index=None
            subplot_idx = 0 if show_volume else None
            fig = self.candlestick_plotter.add_regression_line(
                fig, etf_data, window=regression_window, row=row_k, col=1,
                add_annotation=True, subplot_index=subplot_idx
            )

        # 添加成交量
        if show_volume:
            fig = self.candlestick_plotter.add_volume_bar(
                fig, etf_data, row=row_v, col=1
            )

        # 更新布局
        fig.update_layout(
            title=f'{etf_name} K线图',
            xaxis_title='日期',
            yaxis_title='价格',
            template=self.template,
            **DEFAULT_LAYOUT
        )
        
        # 设置Y轴范围（使数据占据约90%的空间）
        y_range = self._calculate_yaxis_range(etf_data, margin=0.05)
        if y_range:
            if show_volume:
                # 价格子图
                fig.update_yaxes(range=y_range, row=1, col=1)
            else:
                fig.update_yaxes(range=y_range)
        
        # 跳过周末和节假日（不显示非交易日的空白）
        date_range = [etf_data.index.min(), etf_data.index.max()]
        fig.update_xaxes(
            rangebreaks=[
                dict(bounds=["sat", "mon"]),  # 跳过周末
                dict(values=CHINA_HOLIDAYS)  # 跳过中国法定节假日
            ],
            range=date_range  # 设置初始显示范围
        )

        # 添加日期范围选择器和rangeslider
        if show_volume:
            # 有成交量子图时：
            # - 价格图（row=1）显示rangeselector，不显示rangeslider
            # - 成交量图（row=2）显示rangeslider，由于shared_xaxes=True，rangeslider会显示K线缩略图并控制所有subplot
            fig.update_xaxes(
                rangeselector=dict(
                    buttons=list([
                        dict(count=1, label="1M", step="month", stepmode="backward"),
                        dict(count=3, label="3M", step="month", stepmode="backward"),
                        dict(count=6, label="6M", step="month", stepmode="backward"),
                        dict(count=1, label="1Y", step="year", stepmode="backward"),
                        dict(step="all", label="All")
                    ]),
                    bgcolor="rgba(150, 150, 150, 0.1)",
                    activecolor="rgba(100, 100, 100, 0.3)",
                    font=dict(color="black")
                ),
                rangeslider=dict(visible=False),
                row=1, col=1
            )
            # 成交量子图显示rangeslider（显示在最底部）
            fig.update_xaxes(
                rangeslider=dict(
                    visible=True, 
                    range=date_range,
                    thickness=0.05  # 减小rangeslider高度占比
                ),
                row=2, col=1
            )
        else:
            # 没有成交量子图时，使用默认的add_range_selector
            fig = self.interactive.add_range_selector(fig, show_slider=True, date_range=date_range)

        # 启用缩放和平移
        fig = self.interactive.enable_zoom_and_pan(fig)

        return fig

    def create_multi_etf_comparison(
        self,
        etf_data_dict: Dict[str, pd.DataFrame],
        mode: str = "normalized",
        show_regression: bool = False,
        regression_window: int = 20,
        sorting: str = None
    ) -> go.Figure:
        """
        创建多ETF同屏对比图

        Args:
            etf_data_dict: {etf_name: etf_data}字典
            mode: "normalized"（归一化对比）或"grid"（网格布局）
            show_regression: 是否显示动量回归线（仅grid模式支持）
            regression_window: 回归窗口天数（默认20天）
            sorting: 排序方式，仅在grid模式且show_regression=True时有效
                    None: 默认顺序（etf_pool顺序）
                    "desc": 按得分从大到小排列
                    "asc": 按得分从小到大排列

        Returns:
            plotly Figure对象

        Raises:
            ValueError: 当mode不正确时或sorting参数不合法时
        """
        if mode not in ["normalized", "grid"]:
            raise ValueError(f"mode必须是'normalized'或'grid'，当前: {mode}")
        
        if sorting is not None and sorting not in ["asc", "desc"]:
            raise ValueError(f"sorting必须是None、'asc'或'desc'，当前: {sorting}")
        
        if sorting is not None and not show_regression:
            raise ValueError("只有当show_regression=True时才支持排序")

        # 确保所有数据使用日期索引
        etf_data_dict = {
            name: self._ensure_datetime_index(df) 
            for name, df in etf_data_dict.items()
        }
        
        if mode == "normalized":
            return self._create_normalized_comparison(etf_data_dict)
        else:
            return self._create_grid_comparison(
                etf_data_dict,
                show_regression=show_regression,
                regression_window=regression_window,
                sorting=sorting
            )

    def _create_normalized_comparison(
        self,
        etf_data_dict: Dict[str, pd.DataFrame]
    ) -> go.Figure:
        """创建归一化对比图（内部方法）"""
        fig = go.Figure()

        colors = ['#2196F3', '#F44336', '#4CAF50', '#FF9800', '#9C27B0',
                 '#00BCD4', '#FFEB3B', '#795548', '#607D8B']

        for i, (name, data) in enumerate(etf_data_dict.items()):
            # 归一化到100
            normalized = data['close'] / data['close'].iloc[0] * 100

            fig.add_trace(go.Scatter(
                x=data.index,
                y=normalized,
                name=name,
                line=dict(color=colors[i % len(colors)], width=2)
            ))

        fig.update_layout(
            title='多ETF归一化对比（起点=100）',
            xaxis_title='日期',
            yaxis_title='归一化价格',
            template=self.template,
            **DEFAULT_LAYOUT
        )
        
        # 跳过周末和节假日
        # 获取所有ETF数据的日期范围
        all_dates = pd.concat([df.index.to_series() for df in etf_data_dict.values()])
        x_min, x_max = all_dates.min(), all_dates.max()
        date_range = [x_min, x_max]
        
        fig.update_xaxes(
            rangebreaks=[
                dict(bounds=["sat", "mon"]),  # 跳过周末
                dict(values=CHINA_HOLIDAYS)  # 跳过中国法定节假日
            ],
            range=date_range  # 设置初始显示范围
        )

        # 添加交互功能
        fig = self.interactive.add_range_selector(fig, show_slider=True, date_range=date_range)
        fig = self.interactive.enable_zoom_and_pan(fig)

        return fig

    def _create_grid_comparison(
        self,
        etf_data_dict: Dict[str, pd.DataFrame],
        show_regression: bool = False,
        regression_window: int = 20,
        sorting: str = None
    ) -> go.Figure:
        """创建网格布局对比图（内部方法）"""
        
        # 如果需要排序，先计算所有ETF的得分
        if sorting is not None and show_regression:
            etf_scores = {}
            for name, data in etf_data_dict.items():
                # 创建临时figure来计算得分
                temp_fig = go.Figure()
                _, _, _, score = self.candlestick_plotter.add_regression_line(
                    temp_fig, data, window=regression_window, 
                    row=1, col=1, add_annotation=False
                )
                etf_scores[name] = score
            
            # 根据得分排序
            if sorting == "desc":
                sorted_names = sorted(etf_scores.keys(), key=lambda x: etf_scores[x], reverse=True)
            else:  # asc
                sorted_names = sorted(etf_scores.keys(), key=lambda x: etf_scores[x])
            
            # 重新组织etf_data_dict，按排序后的顺序
            etf_data_dict = {name: etf_data_dict[name] for name in sorted_names}
        
        n_etfs = len(etf_data_dict)

        # 计算网格大小
        if n_etfs <= 4:
            rows, cols = 2, 2
        elif n_etfs <= 6:
            rows, cols = 2, 3
        elif n_etfs <= 9:
            rows, cols = 3, 3
        else:
            rows, cols = 4, 3

        # 创建子图（增加垂直间距以容纳标题）
        fig = make_subplots(
            rows=rows, cols=cols,
            subplot_titles=list(etf_data_dict.keys()),
            shared_xaxes=True,
            vertical_spacing=0.12,  # 增加垂直间距，避免标题和slider重叠
            horizontal_spacing=0.08
        )

        # 添加K线到每个子图
        for idx, (name, data) in enumerate(etf_data_dict.items()):
            row = idx // cols + 1
            col = idx % cols + 1

            candlestick = self.candlestick_plotter.create_basic_candlestick(
                data, name=name
            )
            fig.add_trace(candlestick, row=row, col=col)
            
            # 如果启用回归线，为每个子图添加回归线
            if show_regression:
                fig = self.candlestick_plotter.add_regression_line(
                    fig, data, window=regression_window, row=row, col=col,
                    add_annotation=True, subplot_index=idx
                )
            
            # 为每个子图设置合适的Y轴范围（grid模式使用更大的margin避免截断）
            # 使用15%的margin确保所有K线都能完整显示
            y_range = self._calculate_yaxis_range(data, margin=0.15)
            if y_range:
                fig.update_yaxes(range=y_range, row=row, col=col, autorange=False)

        # 更新布局（增加高度以适应更大的垂直间距）
        fig.update_layout(
            title='多ETF网格对比',
            height=350 * rows,  # 增加每行高度，给标题和slider留出更多空间
            template=self.template,
            showlegend=False,
            hovermode='x unified'  # 光标同步
        )
        
        # 跳过周末和节假日
        # 获取所有ETF数据的日期范围
        all_dates = pd.concat([df.index.to_series() for df in etf_data_dict.values()])
        x_min, x_max = all_dates.min(), all_dates.max()
        date_range = [x_min, x_max]
        
        fig.update_xaxes(
            rangebreaks=[
                dict(bounds=["sat", "mon"]),  # 跳过周末
                dict(values=CHINA_HOLIDAYS)  # 跳过中国法定节假日
            ],
            matches='x',  # X轴同步
            range=date_range  # 设置初始显示范围
        )
        
        # 在grid模式下只在最底部的X轴显示slider，避免标题位置混乱
        # 只对最后一行的子图添加slider
        for idx in range(n_etfs):
            row = idx // cols + 1
            col = idx % cols + 1
            
            # 只对最后一行的子图显示slider和日期范围选择器
            if row == rows:
                fig.update_xaxes(
                    rangeselector=dict(
                        buttons=[
                            dict(count=1, label="1M", step="month", stepmode="backward"),
                            dict(count=3, label="3M", step="month", stepmode="backward"),
                            dict(count=6, label="6M", step="month", stepmode="backward"),
                            dict(count=1, label="1Y", step="year", stepmode="backward"),
                            dict(label="All", step="all")
                        ],
                        bgcolor="rgba(150, 150, 150, 0.1)",
                        activecolor="rgba(100, 100, 100, 0.3)",
                        font=dict(color="black")
                    ),
                    rangeslider=dict(visible=True, range=date_range),
                    row=row, col=col
                )
            else:
                # 其他行不显示slider
                fig.update_xaxes(
                    rangeslider=dict(visible=False),
                    row=row, col=col
                )

        return fig

    def create_rsrs_analysis_dashboard(
        self,
        price_data: pd.DataFrame,
        rsrs_scores: pd.Series,
        signals: pd.Series,
        slope_series: pd.Series,
        r2_series: pd.Series,
        threshold: float = 0.7,
        symbol_name: Optional[str] = None
    ) -> go.Figure:
        """
        创建RSRS择时分析仪表盘

        Args:
            price_data: 价格OHLCV数据（ETF或指数）
            rsrs_scores: RSRS得分序列
            signals: 交易信号序列（BUY/SELL/KEEP）
            slope_series: 斜率序列
            r2_series: R²序列
            threshold: 信号阈值
            symbol_name: 标的名称（可选，格式："ETF名称(代码)"）

        Returns:
            多子图组合的Figure对象
        """
        fig = self.rsrs_analyzer.create_rsrs_dashboard(
            price_data=price_data,
            rsrs_scores=rsrs_scores,
            signals=signals,
            slopes=slope_series,
            r2s=r2_series,
            threshold=threshold,
            symbol_name=symbol_name
        )

        # 添加交互功能
        fig = self.interactive.enable_zoom_and_pan(fig)

        return fig

    def create_backtest_dashboard(
        self,
        backtest_result: Dict,
        trades: List[Dict],
        equity_curve: pd.Series,
        benchmark_curve: Optional[pd.Series] = None
    ) -> go.Figure:
        """
        创建回测结果交互式仪表盘

        Args:
            backtest_result: 回测结果字典（包含性能指标）
            trades: 交易记录列表
            equity_curve: 策略净值曲线
            benchmark_curve: 基准指数净值曲线

        Returns:
            多子图组合的Figure对象
        """
        fig = self.backtest_dashboard.create_complete_dashboard(
            backtest_result=backtest_result,
            trades=trades,
            equity_curve=equity_curve,
            benchmark_curve=benchmark_curve
        )

        # 添加交互功能
        fig = self.interactive.enable_zoom_and_pan(fig)
        fig = self.interactive.create_responsive_layout(fig)

        return fig

    def add_momentum_regression_line(
        self,
        fig: go.Figure,
        data: pd.DataFrame,
        window: int = 20
    ) -> go.Figure:
        """
        在K线图上添加动量回归线

        Args:
            fig: 现有Figure对象
            data: OHLCV数据
            window: 回归窗口

        Returns:
            更新后的Figure对象
        """
        fig = self.candlestick_plotter.add_regression_line(
            fig, data, window=window, row=1, col=1
        )
        return fig

    def export_html(
        self,
        fig: go.Figure,
        filename: str,
        include_plotlyjs: str = 'cdn'
    ) -> None:
        """
        导出为独立HTML文件

        Args:
            fig: Figure对象
            filename: 文件名（含路径）
            include_plotlyjs: plotly.js包含方式
                            - 'cdn': 使用CDN（文件小）
                            - True: 完整包含（离线可用）
                            - False: 不包含（需外部加载）
        """
        fig.write_html(
            filename,
            include_plotlyjs=include_plotlyjs,
            config={'displayModeBar': True, 'displaylogo': False}
        )
        print(f"✅ 已导出HTML: {filename}")

    def export_image(
        self,
        fig: go.Figure,
        filename: str,
        format: str = "png",
        width: int = 1920,
        height: int = 1080
    ) -> None:
        """
        导出为静态图片（需要安装kaleido）

        Args:
            fig: Figure对象
            filename: 文件名（含路径）
            format: 图片格式（png/jpeg/pdf/svg）
            width: 图片宽度
            height: 图片高度
        """
        try:
            fig.write_image(
                filename,
                format=format,
                width=width,
                height=height
            )
            print(f"✅ 已导出图片: {filename}")
        except Exception as e:
            print(f"❌ 导出图片失败: {e}")
            print("提示: 需要安装kaleido库: pip install kaleido")

    def create_simple_line_chart(
        self,
        data: pd.Series,
        title: str,
        yaxis_title: str = "值"
    ) -> go.Figure:
        """
        创建简单的折线图

        Args:
            data: 数据序列
            title: 图表标题
            yaxis_title: Y轴标题

        Returns:
            Figure对象
        """
        fig = go.Figure()

        fig.add_trace(go.Scatter(
            x=data.index,
            y=data.values,
            mode='lines',
            line=dict(color='#2196F3', width=2)
        ))

        fig.update_layout(
            title=title,
            xaxis_title='日期',
            yaxis_title=yaxis_title,
            template=self.template,
            **DEFAULT_LAYOUT
        )

        # 获取数据的日期范围
        date_range = [data.index.min(), data.index.max()]
        fig = self.interactive.add_range_selector(fig, date_range=date_range)
        fig = self.interactive.enable_zoom_and_pan(fig)

        return fig

    def _ensure_datetime_index(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        确保DataFrame使用日期作为索引
        
        Args:
            df: 输入DataFrame
            
        Returns:
            使用日期索引的DataFrame
        """
        df = df.copy()
        
        # 如果已经是DatetimeIndex，直接返回
        if isinstance(df.index, pd.DatetimeIndex):
            return df
        
        # 如果有trade_date列，使用它作为索引
        if 'trade_date' in df.columns:
            df['trade_date'] = pd.to_datetime(df['trade_date'], format='%Y%m%d')
            df = df.set_index('trade_date')
            df.index.name = 'date'
        
        return df
    
    def _calculate_yaxis_range(self, df: pd.DataFrame, margin: float = 0.05) -> tuple:
        """
        计算合理的Y轴范围，使数据占据约90%的空间
        
        Args:
            df: 包含OHLC数据的DataFrame
            margin: 上下边距比例（默认5%，总共留出10%空间）
            
        Returns:
            (y_min, y_max) 元组
        """
        # 获取价格范围（考虑最高价和最低价）
        if 'high' in df.columns and 'low' in df.columns:
            data_max = df['high'].max()
            data_min = df['low'].min()
        elif 'close' in df.columns:
            data_max = df['close'].max()
            data_min = df['close'].min()
        else:
            return None
        
        # 处理边界情况：如果数据范围为0或过小，避免除零错误
        data_range = data_max - data_min
        if data_range == 0 or pd.isna(data_range):
            # 如果价格没有变化，使用固定的相对范围
            data_range = abs(data_max) * 0.01 if data_max != 0 else 1.0
        
        # 添加边距（上下各margin%）
        y_min = data_min - data_range * margin
        y_max = data_max + data_range * margin
        
        # 确保y_min不为负（对于价格数据）
        if y_min < 0:
            y_min = 0
        
        return (y_min, y_max)
    
    def get_theme_colors(self) -> Dict[str, str]:
        """
        获取当前主题的颜色配置

        Returns:
            颜色字典
        """
        return self.colors.copy()

    def set_theme(self, theme: str) -> None:
        """
        切换主题

        Args:
            theme: 新主题名称

        Raises:
            ValueError: 当主题不存在时
        """
        if theme not in THEME_CONFIG:
            raise ValueError(f"主题 '{theme}' 不存在，可选: {list(THEME_CONFIG.keys())}")

        self.theme = theme
        self.colors = THEME_CONFIG[theme]["colors"]
        self.template = THEME_CONFIG[theme]["template"]

        # 更新各组件主题
        self.candlestick_plotter = CandlestickPlotter(theme)
        self.rsrs_analyzer = RsrsAnalyzer(theme)
        self.backtest_dashboard = BacktestDashboard(theme)

        print(f"✅ 主题已切换至: {theme}")

