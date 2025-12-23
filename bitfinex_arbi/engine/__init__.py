"""
Bitfinex 套利策略引擎模块

提供价格数据管理和策略计算功能
"""

from .price_engine import PriceFeed, PriceFeedQueue
from .strategy_engine import StrategyEngine, compute_indicators, compute_crossover, driven_by_reference

__all__ = ['PriceFeed', 'PriceFeedQueue', 'StrategyEngine', 'compute_indicators', 'compute_crossover', 'driven_by_reference']