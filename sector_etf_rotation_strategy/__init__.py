"""
行业ETF轮动策略

基于斜率动量和RSRS择时的量化策略
参考：《Claude Code 开发100个量化策略：行业ETF轮动策略（五年10倍）》
"""

__version__ = '1.0.0'
__author__ = 'ETF Strategy Team'

# 数据模块
from .data.tushare_loader import TushareLoader
from .data.index_data_helper import IndexDataHelper

# 核心模块
from .core.momentum_scorer import MomentumScorer
from .core.rsrs_scorer import RsrsScorer
from .core.etf_pool_manager import EtfPoolManager

# 策略模块
from .strategy.strategy_runner import StrategyRunner
from .strategy.signal_generator import SignalGenerator

# 回测模块
from .backtest.backtester import Backtester

# 可视化模块
from .visualization.visualization_engine import VisualizationEngine

# 工具模块
from .utils.cache_manager import CacheManager

__all__ = [
    # 数据
    'TushareLoader',
    'IndexDataHelper',
    
    # 核心
    'MomentumScorer',
    'RsrsScorer',
    'EtfPoolManager',
    
    # 策略
    'StrategyRunner',
    'SignalGenerator',
    
    # 回测
    'Backtester',
    
    # 可视化
    'VisualizationEngine',
    
    # 工具
    'CacheManager',
]

