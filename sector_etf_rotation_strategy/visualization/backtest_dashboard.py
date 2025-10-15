"""
回测结果仪表盘

提供完整的回测结果可视化分析，包括：
- 策略净值曲线对比
- 回撤分析
- 月度/年度收益热力图
- 交易分析
- 持仓分布
"""

import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from typing import Dict, List, Optional
from .config import THEME_CONFIG
import calendar


class BacktestDashboard:
    """回测结果仪表盘"""

    def __init__(self, theme: str = "light"):
        """
        初始化回测仪表盘

        Args:
            theme: 主题名称（light或dark）
        """
        self.theme = theme
        self.colors = THEME_CONFIG[theme]["colors"]

    def create_metrics_cards(self, metrics: Dict) -> str:
        """
        创建指标卡片（HTML格式）

        Args:
            metrics: 指标字典

        Returns:
            HTML字符串
        """
        # 这个方法返回HTML字符串，用于在Plotly中作为annotation显示
        html = f"""
        总收益: {metrics.get('total_return', 0):.2%}<br>
        年化收益: {metrics.get('annual_return', 0):.2%}<br>
        夏普比率: {metrics.get('sharpe_ratio', 0):.2f}<br>
        最大回撤: {metrics.get('max_drawdown', 0):.2%}<br>
        胜率: {metrics.get('win_rate', 0):.2%}<br>
        盈亏比: {metrics.get('profit_loss_ratio', 0):.2f}
        """
        return html

    def create_equity_curve(
        self,
        equity: pd.Series,
        benchmark: Optional[pd.Series] = None
    ) -> go.Figure:
        """
        创建净值曲线对比图

        Args:
            equity: 策略净值序列
            benchmark: 基准净值序列（可选）

        Returns:
            Figure对象
        """
        fig = go.Figure()

        # 策略净值
        fig.add_trace(go.Scatter(
            x=equity.index,
            y=equity.values,
            name='策略净值',
            line=dict(color='#2196F3', width=2),
            fill='tonexty'
        ))

        # 基准净值
        if benchmark is not None:
            fig.add_trace(go.Scatter(
                x=benchmark.index,
                y=benchmark.values,
                name='基准指数',
                line=dict(color='#FF5722', width=2, dash='dash')
            ))

            # 超额收益区域
            if len(equity) == len(benchmark):
                excess = equity - benchmark
                fig.add_trace(go.Scatter(
                    x=equity.index,
                    y=excess.values,
                    name='超额收益',
                    line=dict(color='#4CAF50', width=1),
                    fill='tozeroy',
                    fillcolor='rgba(76, 175, 80, 0.2)',
                    yaxis='y2'
                ))

        # 标记关键点
        max_idx = equity.idxmax()
        min_idx = equity.idxmin()

        fig.add_annotation(
            x=max_idx, y=equity[max_idx],
            text=f"最高点<br>{equity[max_idx]:.2f}",
            showarrow=True,
            arrowhead=2,
            bgcolor="rgba(255,255,255,0.8)"
        )

        fig.update_layout(
            title='策略净值曲线对比',
            xaxis_title='日期',
            yaxis_title='净值',
            yaxis2=dict(
                title='超额收益',
                overlaying='y',
                side='right'
            ) if benchmark is not None else None,
            hovermode='x unified',
            template=THEME_CONFIG[self.theme]["template"]
        )

        return fig

    def create_drawdown_chart(self, equity: pd.Series) -> go.Figure:
        """
        创建回撤曲线图（水下图）

        Args:
            equity: 策略净值序列

        Returns:
            Figure对象
        """
        # 计算回撤
        cummax = equity.cummax()
        drawdown = (equity - cummax) / cummax

        fig = go.Figure()

        # 回撤填充图
        fig.add_trace(go.Scatter(
            x=drawdown.index,
            y=drawdown.values * 100,  # 转换为百分比
            name='回撤',
            fill='tozeroy',
            fillcolor='rgba(244, 67, 54, 0.3)',
            line=dict(color='#F44336', width=2)
        ))

        # 标记最大回撤
        max_dd_idx = drawdown.idxmin()
        max_dd_value = drawdown.min()

        fig.add_annotation(
            x=max_dd_idx,
            y=max_dd_value * 100,
            text=f"最大回撤<br>{max_dd_value:.2%}",
            showarrow=True,
            arrowhead=2,
            bgcolor="rgba(255,255,255,0.8)",
            bordercolor="#F44336"
        )

        fig.update_layout(
            title='回撤分析（水下图）',
            xaxis_title='日期',
            yaxis_title='回撤 (%)',
            hovermode='x unified',
            template=THEME_CONFIG[self.theme]["template"]
        )

        return fig

    def create_monthly_heatmap(self, returns: pd.Series) -> go.Figure:
        """
        创建月度收益热力图

        Args:
            returns: 日收益率序列

        Returns:
            Figure对象
        """
        # 计算月度收益
        monthly_returns = returns.resample('M').apply(lambda x: (1 + x).prod() - 1)

        # 构建数据矩阵（年份 x 月份）
        years = monthly_returns.index.year.unique()
        months = range(1, 13)

        data_matrix = []
        for year in years:
            year_data = []
            for month in months:
                try:
                    value = monthly_returns[
                        (monthly_returns.index.year == year) &
                        (monthly_returns.index.month == month)
                    ].values[0]
                    year_data.append(value * 100)  # 转换为百分比
                except:
                    year_data.append(np.nan)
            data_matrix.append(year_data)

        # 创建热力图
        fig = go.Figure(data=go.Heatmap(
            z=data_matrix,
            x=[calendar.month_abbr[i] for i in months],
            y=[str(y) for y in years],
            colorscale='RdYlGn',
            zmid=0,
            text=np.round(data_matrix, 2),
            texttemplate='%{text}%',
            textfont={"size": 10},
            colorbar=dict(title="收益率 (%)")
        ))

        fig.update_layout(
            title='月度收益热力图',
            xaxis_title='月份',
            yaxis_title='年份',
            template=THEME_CONFIG[self.theme]["template"]
        )

        return fig

    def create_trade_timeline(self, trades: List[Dict]) -> go.Figure:
        """
        创建交易时间线（甘特图风格）

        Args:
            trades: 交易记录列表，每条记录包含：
                   - etf_code: ETF代码
                   - entry_date: 买入日期
                   - exit_date: 卖出日期
                   - return: 收益率

        Returns:
            Figure对象
        """
        if not trades:
            return go.Figure()

        fig = go.Figure()

        # 为每个ETF分配一个Y轴位置
        unique_etfs = list(set(t['etf_code'] for t in trades))
        etf_positions = {etf: i for i, etf in enumerate(unique_etfs)}

        for trade in trades:
            etf = trade['etf_code']
            entry = pd.to_datetime(trade['entry_date'])
            exit_date = pd.to_datetime(trade['exit_date'])
            ret = trade['return']

            # 根据盈亏确定颜色
            color = self.colors['up'] if ret > 0 else self.colors['down']

            fig.add_trace(go.Scatter(
                x=[entry, exit_date],
                y=[etf_positions[etf], etf_positions[etf]],
                mode='lines+markers',
                line=dict(color=color, width=8),
                marker=dict(size=10, color=color),
                name=f"{etf}: {ret:.2%}",
                hovertemplate=f"<b>{etf}</b><br>" +
                             f"买入: {entry.strftime('%Y-%m-%d')}<br>" +
                             f"卖出: {exit_date.strftime('%Y-%m-%d')}<br>" +
                             f"收益: {ret:.2%}<extra></extra>"
            ))

        fig.update_layout(
            title='交易时间线',
            xaxis_title='日期',
            yaxis=dict(
                tickmode='array',
                tickvals=list(etf_positions.values()),
                ticktext=list(etf_positions.keys())
            ),
            hovermode='closest',
            template=THEME_CONFIG[self.theme]["template"],
            showlegend=False
        )

        return fig

    def create_holdings_distribution(self, trades: List[Dict]) -> go.Figure:
        """
        创建持仓分布图（饼图+柱状图）

        Args:
            trades: 交易记录列表

        Returns:
            Figure对象（双子图）
        """
        if not trades:
            return go.Figure()

        # 计算每个ETF的持有天数
        etf_days = {}
        etf_trades = {}

        for trade in trades:
            etf = trade['etf_code']
            entry = pd.to_datetime(trade['entry_date'])
            exit_date = pd.to_datetime(trade['exit_date'])
            days = (exit_date - entry).days

            etf_days[etf] = etf_days.get(etf, 0) + days
            etf_trades[etf] = etf_trades.get(etf, 0) + 1

        # 创建双子图
        fig = make_subplots(
            rows=1, cols=2,
            subplot_titles=('持仓天数分布', '交易次数分布'),
            specs=[[{'type': 'pie'}, {'type': 'bar'}]]
        )

        # 饼图：持仓天数
        fig.add_trace(
            go.Pie(
                labels=list(etf_days.keys()),
                values=list(etf_days.values()),
                hole=0.3
            ),
            row=1, col=1
        )

        # 柱状图：交易次数
        fig.add_trace(
            go.Bar(
                x=list(etf_trades.keys()),
                y=list(etf_trades.values()),
                marker_color='#2196F3'
            ),
            row=1, col=2
        )

        fig.update_layout(
            height=500,
            template=THEME_CONFIG[self.theme]["template"]
        )

        return fig

    def create_waterfall_chart(self, trades: List[Dict]) -> go.Figure:
        """
        创建单笔盈亏瀑布图

        Args:
            trades: 交易记录列表

        Returns:
            Figure对象
        """
        if not trades:
            return go.Figure()

        # 准备数据
        labels = ['起始资金']
        measures = ['absolute']
        values = [100000]  # 假设起始资金10万

        for i, trade in enumerate(trades):
            ret = trade['return']
            profit = values[-1] * ret if measures[-1] != 'total' else values[0] * ret

            labels.append(f"交易{i+1}")
            measures.append('relative')
            values.append(profit)

        # 最终资金
        labels.append('最终资金')
        measures.append('total')
        values.append(sum(values[1:]))

        fig = go.Figure(go.Waterfall(
            x=labels,
            measure=measures,
            y=values,
            text=[f"{v:.0f}" if v != 0 else "" for v in values],
            textposition="outside",
            connector={"line": {"color": "rgb(63, 63, 63)"}},
            increasing={"marker": {"color": self.colors['up']}},
            decreasing={"marker": {"color": self.colors['down']}},
            totals={"marker": {"color": "#2196F3"}}
        ))

        fig.update_layout(
            title='单笔交易盈亏瀑布图',
            xaxis_title='交易序号',
            yaxis_title='金额',
            template=THEME_CONFIG[self.theme]["template"]
        )

        return fig

    def create_complete_dashboard(
        self,
        backtest_result: Dict,
        trades: List[Dict],
        equity_curve: pd.Series,
        benchmark_curve: Optional[pd.Series] = None
    ) -> go.Figure:
        """
        创建完整的回测结果仪表盘

        Args:
            backtest_result: 回测结果字典
            trades: 交易记录列表
            equity_curve: 策略净值曲线
            benchmark_curve: 基准净值曲线（可选）

        Returns:
            Figure对象
        """
        # 创建大型子图布局
        fig = make_subplots(
            rows=3, cols=2,
            subplot_titles=(
                '策略净值 vs 基准', '回撤分析',
                '月度收益热力图', '持仓分布',
                '交易时间线', '年度收益对比'
            ),
            specs=[
                [{}, {}],
                [{"colspan": 2}, None],
                [{}, {}]
            ],
            vertical_spacing=0.1,
            horizontal_spacing=0.1,
            row_heights=[0.3, 0.35, 0.3]
        )

        # 1. 净值曲线
        fig.add_trace(
            go.Scatter(
                x=equity_curve.index,
                y=equity_curve.values,
                name='策略',
                line=dict(color='#2196F3', width=2)
            ),
            row=1, col=1
        )

        if benchmark_curve is not None:
            fig.add_trace(
                go.Scatter(
                    x=benchmark_curve.index,
                    y=benchmark_curve.values,
                    name='基准',
                    line=dict(color='#FF5722', width=2, dash='dash')
                ),
                row=1, col=1
            )

        # 2. 回撤
        cummax = equity_curve.cummax()
        drawdown = (equity_curve - cummax) / cummax * 100

        fig.add_trace(
            go.Scatter(
                x=drawdown.index,
                y=drawdown.values,
                name='回撤',
                fill='tozeroy',
                fillcolor='rgba(244, 67, 54, 0.3)',
                line=dict(color='#F44336', width=2)
            ),
            row=1, col=2
        )

        # 3. 持仓分布（不使用饼图，使用柱状图代替）
        if trades:
            etf_days = {}
            for trade in trades:
                etf = trade['etf_code']
                days = (pd.to_datetime(trade['exit_date']) -
                       pd.to_datetime(trade['entry_date'])).days
                etf_days[etf] = etf_days.get(etf, 0) + days

            # 使用柱状图代替饼图（因为subplot不支持domain类型）
            fig.add_trace(
                go.Bar(
                    x=list(etf_days.keys()),
                    y=list(etf_days.values()),
                    name='持仓天数',
                    marker_color='#2196F3'
                ),
                row=1, col=2
            )

        # 4. 年度收益对比
        yearly_returns = equity_curve.resample('YE').last().pct_change().dropna()
        fig.add_trace(
            go.Bar(
                x=[str(d.year) for d in yearly_returns.index],
                y=yearly_returns.values * 100,
                marker_color=['#4CAF50' if v > 0 else '#F44336'
                            for v in yearly_returns.values],
                name='年度收益'
            ),
            row=3, col=2
        )

        # 更新布局
        fig.update_layout(
            height=1400,
            title_text=f"回测报告总览 | 总收益: {backtest_result.get('total_return', 0):.2%} | " +
                      f"夏普: {backtest_result.get('sharpe_ratio', 0):.2f} | " +
                      f"最大回撤: {backtest_result.get('max_drawdown', 0):.2%}",
            template=THEME_CONFIG[self.theme]["template"],
            showlegend=True
        )

        return fig

