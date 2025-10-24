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
from scipy import stats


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

    def create_win_loss_comparison(self, trades: List[Dict]) -> go.Figure:
        """
        创建胜负对比双饼图
        
        Args:
            trades: 交易记录列表，包含买入和卖出记录
        
        Returns:
            Figure对象（双饼图）
        """
        if not trades:
            return go.Figure()
        
        # 匹配买卖对，计算每笔交易的盈亏
        buy_trades = {}  # {etf_code: [(date, price, quantity), ...]}
        trade_results = []  # [(profit/loss, amount), ...]
        
        for trade in trades:
            etf_code = trade['etf_code']
            action = trade['action']
            price = trade['price']
            quantity = trade['quantity']
            date = trade['date']
            
            if action == 'BUY':
                # 记录买入
                if etf_code not in buy_trades:
                    buy_trades[etf_code] = []
                buy_trades[etf_code].append({
                    'date': date,
                    'price': price,
                    'quantity': quantity
                })
            elif action == 'SELL':
                # 卖出时匹配买入记录
                if etf_code in buy_trades and buy_trades[etf_code]:
                    buy_record = buy_trades[etf_code].pop(0)  # FIFO匹配
                    buy_price = buy_record['price']
                    sell_price = price
                    amount = quantity * buy_price
                    profit_loss = (sell_price - buy_price) * quantity
                    
                    trade_results.append({
                        'profit_loss': profit_loss,
                        'amount': amount
                    })
        
        # 统计盈利和亏损
        win_count = sum(1 for t in trade_results if t['profit_loss'] > 0)
        loss_count = sum(1 for t in trade_results if t['profit_loss'] <= 0)
        
        win_amount = sum(t['profit_loss'] for t in trade_results if t['profit_loss'] > 0)
        loss_amount = abs(sum(t['profit_loss'] for t in trade_results if t['profit_loss'] <= 0))
        
        # 创建双饼图
        fig = make_subplots(
            rows=1, cols=2,
            subplot_titles=('交易次数对比', '盈亏金额对比'),
            specs=[[{'type': 'pie'}, {'type': 'pie'}]]
        )
        
        # 左图：交易次数
        fig.add_trace(
            go.Pie(
                labels=['盈利', '亏损'],
                values=[win_count, loss_count],
                marker=dict(colors=['#4CAF50', '#F44336']),
                hole=0.4,
                textinfo='label+percent+value',
                texttemplate='%{label}<br>%{percent}<br>(%{value}次)',
                name='交易次数'
            ),
            row=1, col=1
        )
        
        # 右图：盈亏金额
        fig.add_trace(
            go.Pie(
                labels=['盈利金额', '亏损金额'],
                values=[win_amount, loss_amount],
                marker=dict(colors=['#66BB6A', '#EF5350']),
                hole=0.4,
                textinfo='label+percent+value',
                texttemplate='%{label}<br>%{percent}<br>(¥%{value:.0f})',
                name='盈亏金额'
            ),
            row=1, col=2
        )
        
        fig.update_layout(
            height=400,
            template=THEME_CONFIG[self.theme]["template"],
            showlegend=False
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

    def create_trade_pnl_analysis(self, trades: List[Dict]) -> go.Figure:
        """
        创建单笔交易PnL分析

        Args:
            trades: 交易记录列表

        Returns:
            Figure对象（包含PnL直方图、散点图、ETF贡献度）
        """
        from analytics.trades import TradeAnalyzer
        
        if not trades:
            return go.Figure()
        
        analyzer = TradeAnalyzer(trades)
        
        # 创建3x2子图
        fig = make_subplots(
            rows=2, cols=2,
            subplot_titles=('单笔PnL分布', 'PnL vs 持仓天数', 'ETF累计PnL', '连续赢亏统计'),
            specs=[[{}, {}], [{}, {}]]
        )
        
        # 获取配对后的交易
        matched_trades = analyzer.matched_trades
        
        if matched_trades:
            # 1. PnL分布直方图
            pnls = [t['profit_loss'] for t in matched_trades]
            
            fig.add_trace(
                go.Histogram(
                    x=pnls,
                    name='PnL分布',
                    nbinsx=30,
                    marker_color=['#4CAF50' if p > 0 else '#F44336' for p in pnls],
                    showlegend=False
                ),
                row=1, col=1
            )
            
            # 2. PnL vs 持仓天数散点图
            hold_days = [t['hold_days'] for t in matched_trades]
            colors = ['#4CAF50' if p > 0 else '#F44336' for p in pnls]
            
            fig.add_trace(
                go.Scatter(
                    x=hold_days,
                    y=pnls,
                    mode='markers',
                    marker=dict(
                        size=6,
                        color=colors,
                        opacity=0.6,
                        line=dict(width=0.5, color='white')
                    ),
                    text=[f"ETF: {t['etf_code']}<br>PnL: ¥{t['profit_loss']:.2f}<br>Days: {t['hold_days']}" 
                          for t in matched_trades],
                    hovertemplate='%{text}<extra></extra>',
                    showlegend=False,
                    name='交易'
                ),
                row=1, col=2
            )
            
            # 添加参考线（0）
            fig.add_hline(y=0, line_dash="dash", line_color="gray", row=1, col=2)
            
            # 3. ETF累计PnL
            etf_stats = analyzer.etf_stats()
            etf_codes = list(etf_stats.keys())
            etf_pnls = [etf_stats[code]['total_pl'] for code in etf_codes]
            etf_colors = ['#4CAF50' if p > 0 else '#F44336' for p in etf_pnls]
            
            fig.add_trace(
                go.Bar(
                    x=etf_codes,
                    y=etf_pnls,
                    marker_color=etf_colors,
                    text=[f"¥{p:.0f}" for p in etf_pnls],
                    textposition='auto',
                    showlegend=False,
                    name='ETF PnL'
                ),
                row=2, col=1
            )
            
            # 4. 连续赢亏统计卡片
            stats = analyzer.get_all_stats()
            
            stats_text = f"""
            <b>连续赢亏统计</b><br><br>
            最大连续赢: {int(stats['Max_Consecutive_Wins'])}次<br>
            最大连续亏: {int(stats['Max_Consecutive_Losses'])}次<br><br>
            <b>交易质量指标</b><br><br>
            最佳交易: ¥{analyzer.best_trade().get('profit_loss', 0):.2f}<br>
            最差交易: ¥{analyzer.worst_trade().get('profit_loss', 0):.2f}<br>
            平均交易: ¥{stats['Expectancy']:.2f}<br><br>
            <b>持仓时间</b><br><br>
            平均: {stats['Average_Hold_Days']:.0f}天<br>
            中位数: {stats['Median_Hold_Days']:.0f}天<br>
            范围: {int(stats['Min_Hold_Days'])}-{int(stats['Max_Hold_Days'])}天
            """
            
            fig.add_annotation(
                text=stats_text,
                xref="paper", yref="paper",
                x=0.5, y=0.35,
                showarrow=False,
                xanchor='center',
                yanchor='top',
                bgcolor='rgba(240, 240, 240, 0.9)',
                bordercolor='#2196F3',
                borderwidth=1,
                borderpad=10,
                font=dict(size=11, family='monospace'),
                row=2, col=2
            )
        
        # 更新坐标轴
        fig.update_xaxes(title_text='PnL (¥)', row=1, col=1)
        fig.update_xaxes(title_text='持仓天数', row=1, col=2)
        fig.update_xaxes(title_text='ETF代码', row=2, col=1)
        
        fig.update_yaxes(title_text='频数', row=1, col=1)
        fig.update_yaxes(title_text='PnL (¥)', row=1, col=2)
        fig.update_yaxes(title_text='累计PnL (¥)', row=2, col=1)
        
        fig.update_layout(
            height=800,
            template=THEME_CONFIG[self.theme]["template"],
            showlegend=False
        )
        
        return fig

    def create_risk_decomposition(self, equity_curve: pd.Series, 
                                 benchmark_curve: Optional[pd.Series] = None) -> go.Figure:
        """
        创建风险分解表格（Beta/Alpha/R²/信息比率）

        Args:
            equity_curve: 策略净值序列
            benchmark_curve: 基准净值序列

        Returns:
            Figure对象
        """
        from analytics.metrics import PerformanceMetrics
        
        pm = PerformanceMetrics(equity_curve, benchmark_curve)
        
        # 准备数据
        rows_data = []
        rows_data.append(['风险因子分解', ''])
        rows_data.append(['Beta（市场敏感度）', f"{pm.beta():.4f}"])
        rows_data.append(['Alpha（超额收益）', f"{pm.alpha()*100:.2f}%"])
        rows_data.append(['R²（拟合度）', f"{pm.r_squared():.4f}"])
        rows_data.append(['', ''])
        rows_data.append(['主动管理指标', ''])
        rows_data.append(['信息比率', f"{pm.information_ratio():.4f}"])
        rows_data.append(['跟踪误差', f"{pm.tracking_error()*100:.2f}%"])
        rows_data.append(['', ''])
        rows_data.append(['风险统计', ''])
        rows_data.append(['VaR (95%)', f"{pm.value_at_risk(0.95)*100:.2f}%"])
        rows_data.append(['VaR (99%)', f"{pm.value_at_risk(0.99)*100:.2f}%"])
        rows_data.append(['ES (95%)', f"{pm.expected_shortfall(0.95)*100:.2f}%"])
        rows_data.append(['ES (99%)', f"{pm.expected_shortfall(0.99)*100:.2f}%"])
        
        # 创建表格
        fig = go.Figure(data=[go.Table(
            header=dict(
                values=['<b>指标</b>', '<b>数值</b>'],
                fill_color='#FF9800',
                align='center',
                font=dict(color='white', size=12)
            ),
            cells=dict(
                values=[[row[0] for row in rows_data],
                        [row[1] for row in rows_data]],
                fill_color=[['#fff9c4' if i % 2 == 0 else '#fffde7' for i in range(len(rows_data))]]*2,
                align=['left', 'center'],
                font=dict(size=11),
                height=25
            )
        )])
        
        fig.update_layout(
            height=500,
            template=THEME_CONFIG[self.theme]["template"],
            margin=dict(l=0, r=0, t=20, b=0)
        )
        
        return fig

    def create_monthly_performance_heatmap(self, equity_curve: pd.Series) -> go.Figure:
        """
        创建月份与周几表现分析

        Args:
            equity_curve: 策略净值序列

        Returns:
            Figure对象（双热力图）
        """
        daily_returns = equity_curve.pct_change().dropna()
        
        # 创建1x2子图
        fig = make_subplots(
            rows=1, cols=2,
            subplot_titles=('按月份表现热力图', '按周几表现'),
            specs=[[{"type": "heatmap"}, {}]]
        )
        
        # 1. 月份热力图（年份 x 月份）
        try:
            monthly_returns = daily_returns.resample('ME').apply(lambda x: (1 + x).prod() - 1)
            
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
                        year_data.append(value * 100)
                    except:
                        year_data.append(np.nan)
                data_matrix.append(year_data)
            
            fig.add_trace(
                go.Heatmap(
                    z=data_matrix,
                    x=[calendar.month_abbr[i] for i in months],
                    y=[str(y) for y in years],
                    colorscale='RdYlGn',
                    zmid=0,
                    text=np.round(data_matrix, 2),
                    texttemplate='%{text}%',
                    textfont={"size": 10},
                    colorbar=dict(title="收益率 (%)", x=0.46),
                    showlegend=False
                ),
                row=1, col=1
            )
        except Exception as e:
            pass
        
        # 2. 按周几表现（0=Monday, 6=Sunday）
        try:
            daily_returns_df = pd.DataFrame({
                'returns': daily_returns.values,
                'weekday': daily_returns.index.weekday
            })
            
            weekday_returns = daily_returns_df.groupby('weekday')['returns'].agg([
                ('mean', 'mean'),
                ('count', 'count')
            ]) * 100
            
            weekday_names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
            
            fig.add_trace(
                go.Bar(
                    x=weekday_names,
                    y=weekday_returns['mean'].values[:5],
                    marker_color=['#4CAF50' if x > 0 else '#F44336' for x in weekday_returns['mean'].values[:5]],
                    text=[f"{x:.2f}%" for x in weekday_returns['mean'].values[:5]],
                    textposition='auto',
                    showlegend=False,
                    name='平均收益'
                ),
                row=1, col=2
            )
            
            fig.update_yaxes(title_text='平均收益率 (%)', row=1, col=2)
            fig.update_xaxes(title_text='周几', row=1, col=2)
        except Exception as e:
            pass
        
        fig.update_layout(
            height=400,
            template=THEME_CONFIG[self.theme]["template"],
            showlegend=False
        )
        
        return fig

    def create_returns_distribution(self, equity_curve: pd.Series) -> go.Figure:
        """
        创建日收益分布图（直方图+KDE+QQ图）

        Args:
            equity_curve: 策略净值序列

        Returns:
            Figure对象
        """
        daily_returns = equity_curve.pct_change().dropna() * 100  # 转换为百分比
        
        # 创建2x2子图
        fig = make_subplots(
            rows=2, cols=2,
            subplot_titles=('日收益分布', '核密度估计', 'QQ图', '累积分布'),
            specs=[[{}, {}], [{}, {}]]
        )
        
        # 1. 直方图
        fig.add_trace(
            go.Histogram(
                x=daily_returns.values,
                name='日收益',
                nbinsx=50,
                marker_color='#2196F3',
                opacity=0.7,
                showlegend=False
            ),
            row=1, col=1
        )
        
        # 2. KDE（核密度估计）
        from scipy.stats import gaussian_kde
        kde = gaussian_kde(daily_returns.values)
        x_range = np.linspace(daily_returns.min(), daily_returns.max(), 200)
        
        fig.add_trace(
            go.Scatter(
                x=x_range,
                y=kde(x_range),
                name='KDE',
                line=dict(color='#FF5722', width=2),
                showlegend=False
            ),
            row=1, col=2
        )
        
        # 3. QQ图
        quantiles = stats.probplot(daily_returns.values, dist="norm")
        
        fig.add_trace(
            go.Scatter(
                x=quantiles[0][0],
                y=quantiles[0][1],
                mode='markers',
                name='QQ Plot',
                marker=dict(color='#4CAF50', size=4),
                showlegend=False
            ),
            row=2, col=1
        )
        
        # 添加QQ参考线
        slope = (quantiles[0][1].max() - quantiles[0][1].min()) / (quantiles[0][0].max() - quantiles[0][0].min())
        intercept = quantiles[0][1].mean() - slope * quantiles[0][0].mean()
        x_line = np.array([quantiles[0][0].min(), quantiles[0][0].max()])
        y_line = slope * x_line + intercept
        
        fig.add_trace(
            go.Scatter(
                x=x_line,
                y=y_line,
                mode='lines',
                name='参考线',
                line=dict(color='#F44336', width=1, dash='dash'),
                showlegend=False
            ),
            row=2, col=1
        )
        
        # 4. 累积分布
        sorted_returns = np.sort(daily_returns.values)
        cumulative = np.arange(1, len(sorted_returns) + 1) / len(sorted_returns)
        
        fig.add_trace(
            go.Scatter(
                x=sorted_returns,
                y=cumulative,
                name='CDF',
                line=dict(color='#9C27B0', width=2),
                showlegend=False
            ),
            row=2, col=2
        )
        
        # 更新坐标轴
        fig.update_xaxes(title_text='日收益 (%)', row=1, col=1)
        fig.update_xaxes(title_text='日收益 (%)', row=1, col=2)
        fig.update_xaxes(title_text='理论分位数', row=2, col=1)
        fig.update_xaxes(title_text='日收益 (%)', row=2, col=2)
        
        fig.update_yaxes(title_text='频数', row=1, col=1)
        fig.update_yaxes(title_text='密度', row=1, col=2)
        fig.update_yaxes(title_text='样本分位数', row=2, col=1)
        fig.update_yaxes(title_text='累积概率', row=2, col=2)
        
        fig.update_layout(
            height=800,
            template=THEME_CONFIG[self.theme]["template"],
            showlegend=False
        )
        
        return fig

    def calculate_performance_metrics(self, equity_curve: pd.Series,
                                    benchmark_curve: Optional[pd.Series] = None) -> Dict:
        """
        计算策略性能指标

        Args:
            equity_curve: 策略净值序列
            benchmark_curve: 基准净值序列（可选）

        Returns:
            性能指标字典
        """
        # 计算日收益率
        returns = equity_curve.pct_change().dropna()

        # 计算年化收益率
        trading_days = len(returns)
        years = trading_days / 252  # 假设一年252个交易日
        total_return = (equity_curve.iloc[-1] / equity_curve.iloc[0]) - 1
        annual_return = (1 + total_return) ** (1/years) - 1

        # 计算夏普比率（假设无风险利率为3%）
        risk_free_rate = 0.03
        excess_returns = returns - risk_free_rate/252
        sharpe_ratio = np.sqrt(252) * excess_returns.mean() / excess_returns.std() if excess_returns.std() > 0 else 0

        # 计算最大回撤
        cummax = equity_curve.cummax()
        drawdown = (equity_curve - cummax) / cummax
        max_drawdown = drawdown.min()

        # 计算胜率和盈亏比
        positive_returns = returns[returns > 0]
        negative_returns = returns[returns < 0]
        win_rate = len(positive_returns) / len(returns) if len(returns) > 0 else 0

        avg_win = positive_returns.mean() if len(positive_returns) > 0 else 0
        avg_loss = abs(negative_returns.mean()) if len(negative_returns) > 0 else 1
        profit_loss_ratio = avg_win / avg_loss if avg_loss > 0 else 0

        return {
            'total_return': total_return * 100,  # 转换为百分比
            'annual_return': annual_return * 100,
            'sharpe_ratio': sharpe_ratio,
            'max_drawdown': abs(max_drawdown) * 100,  # 转换为正数百分比
            'win_rate': win_rate * 100,
            'profit_loss_ratio': profit_loss_ratio
        }

    def create_metrics_table(self, metrics: Dict, trade_stats: Optional[Dict] = None) -> go.Figure:
        """
        创建指标对比表格

        Args:
            metrics: 性能指标字典
            trade_stats: 交易统计字典

        Returns:
            Figure对象
        """
        rows_data = []
        
        # 收益指标
        rows_data.append(['收益指标', '', '', ''])
        rows_data.append(['CAGR', f"{metrics.get('CAGR', 0)*100:.2f}%", 'Alpha', f"{metrics.get('Alpha', 0)*100:.2f}%"])
        rows_data.append(['Total Return', f"{metrics.get('Total_Return', 0)*100:.2f}%", 'Beta', f"{metrics.get('Beta', 0):.4f}"])
        rows_data.append(['年化波动率', f"{metrics.get('Annual_Volatility', 0)*100:.2f}%", 'R²', f"{metrics.get('R_Squared', 0):.4f}"])
        
        # 风险指标
        rows_data.append(['风险指标', '', '', ''])
        rows_data.append(['最大回撤', f"{metrics.get('Max_Drawdown', 0)*100:.2f}%", 'VaR (95%)', f"{metrics.get('VaR_95', 0)*100:.2f}%"])
        rows_data.append(['平均回撤', f"{metrics.get('Average_Drawdown', 0)*100:.2f}%", 'ES (95%)', f"{metrics.get('ES_95', 0)*100:.2f}%"])
        rows_data.append(['下行波动率', f"{metrics.get('Annual_Downside_Vol', 0)*100:.2f}%", '偏度', f"{metrics.get('Skewness', 0):.4f}"])
        
        # 风险调整收益
        rows_data.append(['风险调整收益', '', '', ''])
        rows_data.append(['Sharpe Ratio', f"{metrics.get('Sharpe_Ratio', 0):.4f}", 'Sortino Ratio', f"{metrics.get('Sortino_Ratio', 0):.4f}"])
        rows_data.append(['Calmar Ratio', f"{metrics.get('Calmar_Ratio', 0):.4f}", 'Martin Ratio', f"{metrics.get('Martin_Ratio', 0):.4f}"])
        rows_data.append(['Omega Ratio', f"{metrics.get('Omega_Ratio', 0):.4f}", 'Info Ratio', f"{metrics.get('Information_Ratio', 0):.4f}"])
        
        # 基准比较
        rows_data.append(['基准比较', '', '', ''])
        rows_data.append(['跟踪误差', f"{metrics.get('Tracking_Error', 0)*100:.2f}%", '', ''])
        
        # 交易统计
        if trade_stats:
            rows_data.append(['交易统计', '', '', ''])
            rows_data.append(['总交易数', f"{int(trade_stats.get('Total_Trades', 0))}", '胜率', f"{trade_stats.get('Win_Rate', 0)*100:.2f}%"])
            rows_data.append(['利润因子', f"{trade_stats.get('Profit_Factor', 0):.4f}", '盈亏比', f"{trade_stats.get('Payoff_Ratio', 0):.4f}"])
            rows_data.append(['期望值', f"¥{trade_stats.get('Expectancy', 0):.2f}", '平均持仓天数', f"{trade_stats.get('Average_Hold_Days', 0):.0f}"])
        
        # 创建表格
        fig = go.Figure(data=[go.Table(
            header=dict(
                values=['<b>指标</b>', '<b>数值</b>', '<b>指标</b>', '<b>数值</b>'],
                fill_color='#2196F3',
                align='center',
                font=dict(color='white', size=12)
            ),
            cells=dict(
                values=[[row[0] for row in rows_data],
                        [row[1] for row in rows_data],
                        [row[2] for row in rows_data],
                        [row[3] for row in rows_data]],
                fill_color=[['#f0f0f0' if i % 2 == 0 else '#ffffff' for i in range(len(rows_data))]]*4,
                align='center',
                font=dict(size=11),
                height=25
            )
        )])
        
        fig.update_layout(
            height=600,
            template=THEME_CONFIG[self.theme]["template"],
            margin=dict(l=0, r=0, t=20, b=0)
        )
        
        return fig

    def create_rolling_metrics(self, equity_curve: pd.Series, 
                              benchmark_curve: Optional[pd.Series] = None) -> go.Figure:
        """
        创建滚动指标图表（12个月回滚）

        Args:
            equity_curve: 策略净值序列
            benchmark_curve: 基准净值序列（可选）

        Returns:
            Figure对象
        """
        from analytics.metrics import PerformanceMetrics
        
        pm = PerformanceMetrics(equity_curve, benchmark_curve)
        
        # 创建3行1列的子图
        fig = make_subplots(
            rows=3, cols=1,
            subplot_titles=('滚动12个月年化收益率', '滚动12个月波动率', '滚动12个月Sharpe比率'),
            vertical_spacing=0.10
        )
        
        # 计算滚动指标
        rolling_cagr = pm.rolling_cagr(window=252)
        rolling_vol = pm.rolling_volatility(window=252)
        rolling_sharpe = pm.rolling_sharpe_ratio(window=252)
        
        # 添加数据
        fig.add_trace(
            go.Scatter(
                x=rolling_cagr.index,
                y=rolling_cagr.values * 100,
                name='滚动年化收益',
                line=dict(color='#2196F3', width=1.5),
                fill='tozeroy',
                fillcolor='rgba(33, 150, 243, 0.2)'
            ),
            row=1, col=1
        )
        
        fig.add_trace(
            go.Scatter(
                x=rolling_vol.index,
                y=rolling_vol.values * 100,
                name='滚动波动率',
                line=dict(color='#FF9800', width=1.5),
                fill='tozeroy',
                fillcolor='rgba(255, 152, 0, 0.2)'
            ),
            row=2, col=1
        )
        
        fig.add_trace(
            go.Scatter(
                x=rolling_sharpe.index,
                y=rolling_sharpe.values,
                name='滚动Sharpe比率',
                line=dict(color='#4CAF50', width=1.5),
                fill='tozeroy',
                fillcolor='rgba(76, 175, 80, 0.2)'
            ),
            row=3, col=1
        )
        
        # 更新坐标轴
        fig.update_yaxes(title_text='年化收益 (%)', row=1, col=1)
        fig.update_yaxes(title_text='波动率 (%)', row=2, col=1)
        fig.update_yaxes(title_text='Sharpe比率', row=3, col=1)
        fig.update_xaxes(title_text='日期', row=3, col=1)
        
        fig.update_layout(
            height=900,
            template=THEME_CONFIG[self.theme]["template"],
            hovermode='x unified',
            showlegend=False
        )
        
        return fig

    def create_complete_dashboard(
        self,
        backtest_result: Dict,
        trades: List[Dict],
        equity_curve: pd.Series,
        benchmark_curve: Optional[pd.Series] = None,
        positions_by_day: Optional[List[Dict]] = None,
        risk_free_rate: float = 0.03,
        performance_metrics: Optional[Dict] = None,
        trade_stats: Optional[Dict] = None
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
        # 重新计算性能指标
        performance_metrics = self.calculate_performance_metrics(equity_curve, benchmark_curve)

        # 更新backtest_result
        backtest_result.update(performance_metrics)

        # 创建大型子图布局（4行2列）
        fig = make_subplots(
            rows=4, cols=2,
            subplot_titles=(
                '策略净值 vs 基准', '回撤分析',
                '月度收益热力图', '交易次数分布',
                '交易时间线', '年度收益对比',
                '胜负对比（交易次数）', '胜负对比（盈亏金额）'
            ),
            specs=[
                [{}, {}],
                [{"type": "heatmap"}, {"type": "pie"}],
                [{}, {}],
                [{"type": "pie"}, {"type": "pie"}]
            ],
            vertical_spacing=0.06,
            horizontal_spacing=0.10,
            row_heights=[0.20, 0.30, 0.25, 0.25]
        )

        # 1. 净值曲线
        fig.add_trace(
            go.Scatter(
                x=equity_curve.index,
                y=equity_curve.values,
                name='策略净值',
                line=dict(color='#2196F3', width=2)
            ),
            row=1, col=1
        )

        if benchmark_curve is not None:
            fig.add_trace(
                go.Scatter(
                    x=benchmark_curve.index,
                    y=benchmark_curve.values,
                    name='基准指数',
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
                line=dict(color='#F44336', width=2),
                showlegend=False
            ),
            row=1, col=2
        )

        # 3. 月度收益热力图
        try:
            returns = equity_curve.pct_change().dropna()
            monthly_returns = returns.resample('ME').apply(lambda x: (1 + x).prod() - 1)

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
                        year_data.append(value * 100)
                    except:
                        year_data.append(np.nan)
                data_matrix.append(year_data)

            # 添加热力图 - 不使用showlegend避免在右侧显示
            heatmap = go.Heatmap(
                z=data_matrix,
                x=[calendar.month_abbr[i] for i in months],
                y=[str(y) for y in years],
                colorscale='RdYlGn',
                zmid=0,
                text=np.round(data_matrix, 2),
                texttemplate='%{text}%',
                textfont={"size": 10},
                colorbar=dict(
                    title="收益率 (%)",
                    x=0.5,  # 将colorbar放置在热力图下方
                    y=-0.15,
                    orientation="h",
                    len=0.6
                ),
                name='月度收益',
                showlegend=False  # 不显示在legend中
            )

            fig.add_trace(heatmap, row=2, col=1)

        except Exception as e:
            print(f"创建月度热力图失败: {e}")
            pass

        # 4. 交易次数分布（饼图）
        if trades:
            # 统计每个ETF的交易次数（只统计买入次数）
            etf_trade_counts = {}
            for trade in trades:
                etf = trade['etf_code']
                if trade['action'] == 'BUY':
                    etf_trade_counts[etf] = etf_trade_counts.get(etf, 0) + 1
            
            if etf_trade_counts:
                # 交易次数占比饼图
                fig.add_trace(
                    go.Pie(
                        labels=list(etf_trade_counts.keys()),
                        values=list(etf_trade_counts.values()),
                        hole=0.4,
                        textinfo='label+percent+value',
                        texttemplate='%{label}<br>%{percent}<br>(%{value}次)',
                        marker=dict(
                            colors=['#2196F3', '#4CAF50', '#FF9800', '#9C27B0', 
                                   '#F44336', '#00BCD4', '#FFEB3B', '#795548',
                                   '#E91E63', '#607D8B'][:len(etf_trade_counts)]
                        ),
                        showlegend=False
                    ),
                    row=2, col=2
                )

        # 5. 交易时间线（简化版）
        if trades:
            etf_names = list(set(trade['etf_code'] for trade in trades))
            etf_positions = {etf: i for i, etf in enumerate(etf_names)}

            buy_points = []
            sell_points = []

            for trade in trades[:50]:  # 显示更多交易点
                etf = trade['etf_code']
                try:
                    trade_date = pd.to_datetime(trade['date'])
                    if trade['action'] == 'BUY':
                        buy_points.append((trade_date, etf_positions[etf], etf))
                    else:
                        sell_points.append((trade_date, etf_positions[etf], etf))
                except:
                    continue

            # 买入点
            if buy_points:
                buy_dates, buy_positions, buy_etfs = zip(*buy_points)
                fig.add_trace(
                    go.Scatter(
                        x=buy_dates,
                        y=buy_positions,
                        mode='markers',
                        marker=dict(
                            size=10,
                            color='#4CAF50',
                            symbol='triangle-up'
                        ),
                        name='买入',
                        showlegend=True,
                        hovertemplate='ETF: %{customdata[0]}<br>日期: %{x}<extra></extra>',
                        customdata=[[etf] for etf in buy_etfs]
                    ),
                    row=3, col=1
                )

            # 卖出点
            if sell_points:
                sell_dates, sell_positions, sell_etfs = zip(*sell_points)
                fig.add_trace(
                    go.Scatter(
                        x=sell_dates,
                        y=sell_positions,
                        mode='markers',
                        marker=dict(
                            size=10,
                            color='#F44336',
                            symbol='triangle-down'
                        ),
                        name='卖出',
                        showlegend=True,
                        hovertemplate='ETF: %{customdata[0]}<br>日期: %{x}<extra></extra>',
                        customdata=[[etf] for etf in sell_etfs]
                    ),
                    row=3, col=1
                )

            # 更新交易时间线坐标轴
            fig.update_xaxes(title_text="交易日期", row=3, col=1)
            fig.update_yaxes(
                title_text="ETF代码",
                tickmode='array',
                tickvals=list(etf_positions.values()),
                ticktext=list(etf_positions.keys()),
                row=3, col=1
            )

        # 6. 年度收益对比
        try:
            yearly_returns = equity_curve.resample('YE').last().pct_change().dropna()
            if len(yearly_returns) > 0:
                years = [str(d.year) for d in yearly_returns.index]
                returns_pct = yearly_returns.values * 100
                colors = ['#4CAF50' if v > 0 else '#F44336' for v in returns_pct]

                fig.add_trace(
                    go.Bar(
                        x=years,
                        y=returns_pct,
                        marker_color=colors,
                        name='年度收益',
                        text=[f'{v:.1f}%' for v in returns_pct],
                        textposition='auto'
                    ),
                    row=3, col=2
                )

                # 更新年度收益坐标轴
                fig.update_xaxes(title_text="年份", row=3, col=2)
                fig.update_yaxes(title_text="年度收益率 (%)", row=3, col=2)

        except Exception as e:
            print(f"创建年度收益对比失败: {e}")

        # 7. 胜负对比（第4行）
        if trades:
            # 匹配买卖对，计算每笔交易的盈亏
            buy_trades = {}
            trade_results = []
            
            for trade in trades:
                etf_code = trade['etf_code']
                action = trade['action']
                price = trade['price']
                quantity = trade['quantity']
                
                if action == 'BUY':
                    if etf_code not in buy_trades:
                        buy_trades[etf_code] = []
                    buy_trades[etf_code].append({
                        'price': price,
                        'quantity': quantity
                    })
                elif action == 'SELL':
                    if etf_code in buy_trades and buy_trades[etf_code]:
                        buy_record = buy_trades[etf_code].pop(0)
                        profit_loss = (price - buy_record['price']) * quantity
                        trade_results.append(profit_loss)
            
            # 统计盈利和亏损
            win_count = sum(1 for p in trade_results if p > 0)
            loss_count = sum(1 for p in trade_results if p <= 0)
            win_amount = sum(p for p in trade_results if p > 0)
            loss_amount = abs(sum(p for p in trade_results if p <= 0))
            
            # 交易次数对比（左图）
            if win_count > 0 or loss_count > 0:
                fig.add_trace(
                    go.Pie(
                        labels=['盈利', '亏损'],
                        values=[win_count, loss_count],
                        marker=dict(colors=['#4CAF50', '#F44336']),
                        hole=0.4,
                        textinfo='label+percent+value',
                        texttemplate='%{label}<br>%{percent}<br>(%{value}次)',
                        showlegend=False
                    ),
                    row=4, col=1
                )
            
            # 盈亏金额对比（右图）
            if win_amount > 0 or loss_amount > 0:
                fig.add_trace(
                    go.Pie(
                        labels=['盈利金额', '亏损金额'],
                        values=[win_amount, loss_amount],
                        marker=dict(colors=['#66BB6A', '#EF5350']),
                        hole=0.4,
                        textinfo='label+percent+value',
                        texttemplate='%{label}<br>%{percent}<br>(¥%{value:.0f})',
                        showlegend=False
                    ),
                    row=4, col=2
                )

        # 更新整体布局
        fig.update_layout(
            height=2200,
            title_text=f"ETF轮动策略回测报告 | 总收益: {backtest_result.get('total_return', 0):.2f}% | " +
                      f"夏普比率: {backtest_result.get('sharpe_ratio', 0):.2f} | " +
                      f"最大回撤: {backtest_result.get('max_drawdown', 0):.2f}%",
            template=THEME_CONFIG[self.theme]["template"],
            showlegend=True,
            legend=dict(
                x=1.02,
                y=1,
                bgcolor="rgba(255,255,255,0.8)",
                bordercolor="black",
                borderwidth=1
            ),
            margin=dict(l=50, r=50, t=80, b=80)
        )

        # 更新所有子图的坐标轴标题
        fig.update_xaxes(title_text="日期", row=1, col=1)
        fig.update_yaxes(title_text="净值", row=1, col=1)

        fig.update_xaxes(title_text="日期", row=1, col=2)
        fig.update_yaxes(title_text="回撤 (%)", row=1, col=2)

        return fig

    def create_advanced_report(self, equity_curve: pd.Series, 
                              benchmark_curve: Optional[pd.Series] = None,
                              trades: Optional[List[Dict]] = None,
                              performance_metrics: Optional[Dict] = None) -> Dict[str, go.Figure]:
        """
        创建完整的高级分析报告，包含所有增强的可视化

        Args:
            equity_curve: 策略净值序列
            benchmark_curve: 基准净值序列（可选）
            trades: 交易记录列表（可选）
            performance_metrics: 性能指标字典（可选）

        Returns:
            包含各种图表的字典
        """
        report = {}
        
        # 1. 指标总览表
        if performance_metrics:
            report['metrics_table'] = self.create_metrics_table(performance_metrics)
        
        # 2. 滚动指标
        report['rolling_metrics'] = self.create_rolling_metrics(equity_curve, benchmark_curve)
        
        # 3. 收益分布分析
        report['returns_distribution'] = self.create_returns_distribution(equity_curve)
        
        # 4. 交易PnL分析
        if trades:
            report['trade_pnl'] = self.create_trade_pnl_analysis(trades)
        
        # 5. 月份与周几表现
        report['monthly_performance'] = self.create_monthly_performance_heatmap(equity_curve)
        
        # 6. 风险分解
        report['risk_decomposition'] = self.create_risk_decomposition(equity_curve, benchmark_curve)
        
        return report


    def create_complete_analysis_page(self, 
                                     backtest_result: Dict,
                                     trades: List[Dict],
                                     equity_curve: pd.Series,
                                     benchmark_curve: Optional[pd.Series] = None,
                                     positions_by_day: Optional[List[Dict]] = None,
                                     risk_free_rate: float = 0.03,
                                     performance_metrics: Optional[Dict] = None,
                                     trade_stats: Optional[Dict] = None,
                                     output_file: str = 'backtest_complete_report.html') -> str:
        """
        生成包含所有分析的单页面HTML报告

        Args:
            backtest_result: 回测结果字典
            trades: 交易记录列表
            equity_curve: 策略净值曲线
            benchmark_curve: 基准净值曲线（可选）
            positions_by_day: 每日持仓记录（可选）
            risk_free_rate: 无风险收益率
            performance_metrics: 性能指标字典（可选）
            trade_stats: 交易统计字典（可选）
            output_file: 输出HTML文件名

        Returns:
            生成的HTML文件路径
        """
        import plotly.io as pio
        from pathlib import Path
        
        print("📊 正在生成完整分析页面...")
        
        # 1. 主仪表盘
        print("  ✓ 生成主仪表盘...")
        main_dashboard = self.create_complete_dashboard(
            backtest_result=backtest_result,
            trades=trades,
            equity_curve=equity_curve,
            benchmark_curve=benchmark_curve,
            positions_by_day=positions_by_day,
            risk_free_rate=risk_free_rate,
            performance_metrics=performance_metrics,
            trade_stats=trade_stats
        )
        
        # 2. 生成高级分析报告
        print("  ✓ 生成高级分析报告...")
        advanced_report = self.create_advanced_report(
            equity_curve=equity_curve,
            benchmark_curve=benchmark_curve,
            trades=trades,
            performance_metrics=performance_metrics
        )
        
        # 3. 组合所有图表为HTML
        html_parts = []
        
        # 添加页面标题和样式
        html_header = """
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <title>ETF轮动策略回测完整分析报告</title>
            <style>
                body {
                    font-family: 'Segoe UI', Arial, sans-serif;
                    margin: 0;
                    padding: 20px;
                    background: #f5f5f5;
                }
                .report-header {
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    color: white;
                    padding: 30px;
                    border-radius: 10px;
                    margin-bottom: 30px;
                    box-shadow: 0 4px 6px rgba(0,0,0,0.1);
                }
                .report-header h1 {
                    margin: 0 0 10px 0;
                    font-size: 2.5em;
                }
                .report-header p {
                    margin: 5px 0;
                    font-size: 1.1em;
                    opacity: 0.9;
                }
                .section {
                    background: white;
                    padding: 20px;
                    margin-bottom: 30px;
                    border-radius: 10px;
                    box-shadow: 0 2px 4px rgba(0,0,0,0.1);
                }
                .section-title {
                    font-size: 1.8em;
                    color: #333;
                    margin: 0 0 20px 0;
                    padding-bottom: 10px;
                    border-bottom: 3px solid #667eea;
                }
                .metrics-summary {
                    display: grid;
                    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
                    gap: 15px;
                    margin: 20px 0;
                }
                .metric-card {
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    color: white;
                    padding: 20px;
                    border-radius: 8px;
                    text-align: center;
                }
                .metric-card .label {
                    font-size: 0.9em;
                    opacity: 0.9;
                    margin-bottom: 5px;
                }
                .metric-card .value {
                    font-size: 1.8em;
                    font-weight: bold;
                }
            </style>
        </head>
        <body>
        """
        
        html_parts.append(html_header)
        
        # 添加报告头部
        if performance_metrics:
            cagr = performance_metrics.get('CAGR', 0) * 100
            sharpe = performance_metrics.get('Sharpe_Ratio', 0)
            max_dd = abs(performance_metrics.get('Max_Drawdown', 0)) * 100
            
            html_parts.append(f"""
            <div class="report-header">
                <h1>🎯 ETF轮动策略回测完整分析报告</h1>
                <p>生成时间: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            </div>
            
            <div class="metrics-summary">
                <div class="metric-card">
                    <div class="label">年化收益率 (CAGR)</div>
                    <div class="value">{cagr:.2f}%</div>
                </div>
                <div class="metric-card">
                    <div class="label">夏普比率</div>
                    <div class="value">{sharpe:.4f}</div>
                </div>
                <div class="metric-card">
                    <div class="label">最大回撤</div>
                    <div class="value">{max_dd:.2f}%</div>
                </div>
                <div class="metric-card">
                    <div class="label">总交易数</div>
                    <div class="value">{trade_stats.get('Total_Trades', 0) if trade_stats else 0}</div>
                </div>
                <div class="metric-card">
                    <div class="label">胜率</div>
                    <div class="value">{trade_stats.get('Win_Rate', 0)*100:.2f}%</div>
                </div>
                <div class="metric-card">
                    <div class="label">利润因子</div>
                    <div class="value">{trade_stats.get('Profit_Factor', 0):.4f}</div>
                </div>
            </div>
            """)
        
        # 4. 主仪表盘
        print("  ✓ 添加主仪表盘...")
        html_parts.append('<div class="section">')
        html_parts.append('<h2 class="section-title">📈 主仪表盘</h2>')
        html_parts.append(pio.to_html(main_dashboard, include_plotlyjs='cdn', div_id='main_dashboard'))
        html_parts.append('</div>')
        
        # 5. 指标总览表
        if 'metrics_table' in advanced_report:
            print("  ✓ 添加指标总览表...")
            html_parts.append('<div class="section">')
            html_parts.append('<h2 class="section-title">📊 详细指标总览</h2>')
            html_parts.append(pio.to_html(advanced_report['metrics_table'], include_plotlyjs=False, div_id='metrics_table'))
            html_parts.append('</div>')
        
        # 6. 滚动指标分析
        if 'rolling_metrics' in advanced_report:
            print("  ✓ 添加滚动指标分析...")
            html_parts.append('<div class="section">')
            html_parts.append('<h2 class="section-title">📉 滚动指标分析（12个月窗口）</h2>')
            html_parts.append(pio.to_html(advanced_report['rolling_metrics'], include_plotlyjs=False, div_id='rolling_metrics'))
            html_parts.append('</div>')
        
        # 7. 收益分布分析
        if 'returns_distribution' in advanced_report:
            print("  ✓ 添加收益分布分析...")
            html_parts.append('<div class="section">')
            html_parts.append('<h2 class="section-title">📊 收益分布分析</h2>')
            html_parts.append('<p>包含直方图、核密度估计（KDE）、QQ图和累积分布函数，用于评估收益的统计特性和尾部风险。</p>')
            html_parts.append(pio.to_html(advanced_report['returns_distribution'], include_plotlyjs=False, div_id='returns_dist'))
            html_parts.append('</div>')
        
        # 8. 交易PnL分析
        if 'trade_pnl' in advanced_report:
            print("  ✓ 添加交易PnL分析...")
            html_parts.append('<div class="section">')
            html_parts.append('<h2 class="section-title">💰 交易盈亏分析</h2>')
            html_parts.append('<p>展示单笔交易盈亏分布、持仓时间影响、各ETF贡献度等。</p>')
            html_parts.append(pio.to_html(advanced_report['trade_pnl'], include_plotlyjs=False, div_id='trade_pnl'))
            html_parts.append('</div>')
        
        # 9. 月份与周几表现
        if 'monthly_performance' in advanced_report:
            print("  ✓ 添加季节性分析...")
            html_parts.append('<div class="section">')
            html_parts.append('<h2 class="section-title">📅 季节性与周内效应分析</h2>')
            html_parts.append('<p>识别月份和周几的表现模式。</p>')
            html_parts.append(pio.to_html(advanced_report['monthly_performance'], include_plotlyjs=False, div_id='monthly_perf'))
            html_parts.append('</div>')
        
        # 10. 风险分解
        if 'risk_decomposition' in advanced_report:
            print("  ✓ 添加风险分解分析...")
            html_parts.append('<div class="section">')
            html_parts.append('<h2 class="section-title">⚠️ 风险分解分析</h2>')
            html_parts.append('<p>包含Beta、Alpha、R²、信息比率、跟踪误差和VaR/ES风险度量。</p>')
            html_parts.append(pio.to_html(advanced_report['risk_decomposition'], include_plotlyjs=False, div_id='risk_decomp'))
            html_parts.append('</div>')
        
        # 结束HTML
        html_parts.append("""
        <div class="section" style="text-align: center; color: #666;">
            <p>© 2025 ETF轮动策略回测系统 | 所有指标仅供参考</p>
        </div>
        </body>
        </html>
        """)
        
        # 写入文件
        html_content = '\n'.join(html_parts)
        output_path = Path(output_file)
        output_path.write_text(html_content, encoding='utf-8')
        
        abs_path = output_path.absolute()
        print(f"\n✅ 完整分析报告已生成: {abs_path}")
        print(f"   文件大小: {output_path.stat().st_size / 1024:.1f} KB")
        
        return str(abs_path)
