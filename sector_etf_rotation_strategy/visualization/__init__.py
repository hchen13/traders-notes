"""
可视化引擎模块

基于Plotly构建的交互式可视化仪表盘，支持：
- ETF K线图表展示（单个/多个同屏对比）
- 动量回归线可视化
- RSRS择时系统分析图表
- 回测结果交互式仪表盘

使用示例：
    >>> from sector_etf_rotation_strategy.visualization import VisualizationEngine
    >>> vis_engine = VisualizationEngine(theme="light")
    >>> fig = vis_engine.create_candlestick_chart(etf_data, "AI ETF")
    >>> fig.show()
"""

from .visualization_engine import VisualizationEngine
from .candlestick_plotter import CandlestickPlotter
from .rsrs_analyzer import RsrsAnalyzer
from .backtest_dashboard import BacktestDashboard
from .interactive_components import InteractiveComponents

__all__ = [
    'VisualizationEngine',
    'CandlestickPlotter',
    'RsrsAnalyzer',
    'BacktestDashboard',
    'InteractiveComponents'
]

