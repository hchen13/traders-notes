"""
交互式控制组件

提供各种交互控制组件，包括：
- 日期范围选择器
- 下拉菜单
- 参数调整滑块
- 开关按钮组
"""

import plotly.graph_objects as go
from typing import List, Dict, Tuple
from .config import RANGE_SELECTOR_BUTTONS


class InteractiveComponents:
    """交互式组件管理器"""

    @staticmethod
    def add_range_selector(
        fig: go.Figure,
        periods: List[str] = None,
        show_slider: bool = True,
        date_range: List = None
    ) -> go.Figure:
        """
        添加日期范围选择器

        Args:
            fig: Figure对象
            periods: 时间段列表（如['1M', '3M', '6M', '1Y', 'All']）
            show_slider: 是否显示范围滑块
            date_range: 日期范围 [min_date, max_date]，用于设置slider范围

        Returns:
            更新后的Figure对象
        """
        buttons = RANGE_SELECTOR_BUTTONS if periods is None else [
            dict(count=int(p[:-1]) if p != 'All' else None,
                 label=p,
                 step=p[-1].lower() if p != 'All' else 'all',
                 stepmode='backward' if p != 'All' else None)
            for p in periods
        ]

        # 构建rangeslider配置
        if show_slider:
            if date_range:
                # 设置rangeslider的范围为数据实际范围，避免显示过大的范围
                rangeslider_config = dict(
                    visible=True,
                    range=date_range  # rangeslider使用数据的实际范围
                )
            else:
                rangeslider_config = dict(visible=True)
        else:
            rangeslider_config = None

        fig.update_xaxes(
            rangeselector=dict(
                buttons=buttons,
                bgcolor="rgba(150, 150, 150, 0.1)",
                activecolor="rgba(100, 100, 100, 0.3)",
                font=dict(color="black")
            ),
            rangeslider=rangeslider_config
        )

        return fig

    @staticmethod
    def add_dropdown_menu(
        fig: go.Figure,
        options: List[Dict],
        button_label: str = "选择选项",
        x: float = 0.1,
        y: float = 1.15
    ) -> go.Figure:
        """
        添加下拉菜单

        Args:
            fig: Figure对象
            options: 选项列表，每个选项是字典：
                    {'label': '显示名称', 'visible': [True, False, ...]}
            button_label: 按钮标签
            x: X位置（0-1）
            y: Y位置（相对于图表）

        Returns:
            更新后的Figure对象
        """
        buttons = []
        for opt in options:
            buttons.append(dict(
                label=opt['label'],
                method='update',
                args=[{'visible': opt['visible']}]
            ))

        fig.update_layout(
            updatemenus=[
                dict(
                    buttons=buttons,
                    direction="down",
                    pad={"r": 10, "t": 10},
                    showactive=True,
                    x=x,
                    xanchor="left",
                    y=y,
                    yanchor="top",
                    bgcolor="rgba(255, 255, 255, 0.9)",
                    bordercolor="#BCCCDC",
                    borderwidth=2
                )
            ]
        )

        return fig

    @staticmethod
    def add_slider(
        fig: go.Figure,
        param_name: str,
        range_values: Tuple[int, int, int],  # (min, max, step)
        initial_value: int,
        x: float = 0.1,
        y: float = 0
    ) -> go.Figure:
        """
        添加参数调整滑块

        Args:
            fig: Figure对象
            param_name: 参数名称
            range_values: (最小值, 最大值, 步长)
            initial_value: 初始值
            x: X位置（0-1）
            y: Y位置（相对于图表）

        Returns:
            更新后的Figure对象
        """
        min_val, max_val, step = range_values

        steps = []
        for value in range(min_val, max_val + 1, step):
            step_dict = dict(
                method="update",
                args=[{param_name: value}],
                label=str(value)
            )
            steps.append(step_dict)

        sliders = [dict(
            active=(initial_value - min_val) // step,
            yanchor="top",
            y=y,
            xanchor="left",
            x=x,
            currentvalue=dict(
                prefix=f"{param_name}: ",
                visible=True,
                xanchor="right"
            ),
            transition=dict(duration=300, easing="cubic-in-out"),
            pad=dict(b=10, t=50),
            len=0.9,
            steps=steps
        )]

        fig.update_layout(sliders=sliders)

        return fig

    @staticmethod
    def add_toggle_buttons(
        fig: go.Figure,
        button_configs: List[Dict],
        direction: str = "left",
        x: float = 0.1,
        y: float = 1.15
    ) -> go.Figure:
        """
        添加开关按钮组

        Args:
            fig: Figure对象
            button_configs: 按钮配置列表，每个配置包含：
                          {'label': '按钮名', 'visible': [True, False, ...]}
            direction: 按钮排列方向（'left', 'right', 'up', 'down'）
            x: X位置（0-1）
            y: Y位置（相对于图表）

        Returns:
            更新后的Figure对象
        """
        buttons = []
        for config in button_configs:
            buttons.append(dict(
                label=config['label'],
                method='update',
                args=[{'visible': config['visible']}]
            ))

        fig.update_layout(
            updatemenus=[
                dict(
                    type="buttons",
                    direction=direction,
                    buttons=buttons,
                    pad={"r": 10, "t": 10},
                    showactive=True,
                    x=x,
                    xanchor="left",
                    y=y,
                    yanchor="top",
                    bgcolor="rgba(255, 255, 255, 0.9)",
                    bordercolor="#BCCCDC",
                    borderwidth=2
                )
            ]
        )

        return fig

    @staticmethod
    def add_hover_template(
        trace: go.Scatter,
        template: str
    ) -> go.Scatter:
        """
        为trace添加自定义hover模板

        Args:
            trace: Scatter trace对象
            template: hover模板字符串

        Returns:
            更新后的trace
        """
        trace.hovertemplate = template
        return trace

    @staticmethod
    def enable_zoom_and_pan(fig: go.Figure) -> go.Figure:
        """
        启用缩放和平移功能

        Args:
            fig: Figure对象

        Returns:
            更新后的Figure对象
        """
        fig.update_layout(
            dragmode='zoom',
            hovermode='x unified'
        )

        fig.update_xaxes(
            fixedrange=False,
            showspikes=True,
            spikemode='across',
            spikesnap='cursor',
            showline=True,
            showgrid=True
        )

        fig.update_yaxes(
            fixedrange=False,
            showspikes=True,
            spikemode='across',
            spikesnap='cursor',
            showline=True,
            showgrid=True
        )

        return fig

    @staticmethod
    def add_annotation_box(
        fig: go.Figure,
        text: str,
        x: float = 0.02,
        y: float = 0.98,
        bgcolor: str = "rgba(255,255,255,0.8)",
        bordercolor: str = "black"
    ) -> go.Figure:
        """
        添加注释文本框

        Args:
            fig: Figure对象
            text: 注释文本（支持HTML）
            x: X位置（0-1，paper坐标）
            y: Y位置（0-1，paper坐标）
            bgcolor: 背景颜色
            bordercolor: 边框颜色

        Returns:
            更新后的Figure对象
        """
        fig.add_annotation(
            xref="paper", yref="paper",
            x=x, y=y,
            text=text,
            showarrow=False,
            bgcolor=bgcolor,
            bordercolor=bordercolor,
            borderwidth=2,
            font=dict(size=10),
            align="left",
            xanchor="left",
            yanchor="top"
        )

        return fig

    @staticmethod
    def create_responsive_layout(fig: go.Figure) -> go.Figure:
        """
        创建响应式布局（移动端友好）

        Args:
            fig: Figure对象

        Returns:
            更新后的Figure对象
        """
        fig.update_layout(
            autosize=True,
            margin=dict(l=50, r=50, t=80, b=50, pad=4),
            paper_bgcolor="white",
            plot_bgcolor="white",
            font=dict(size=12)
        )

        return fig

