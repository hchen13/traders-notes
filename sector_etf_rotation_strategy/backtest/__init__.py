"""
回测模块

提供完整的ETF轮动策略回测功能
"""

from backtest.backtester import Backtester
from backtest.portfolio import Portfolio
from backtest.data_preparation import DataPreparation
from backtest.scoring import ScoringEngine

__all__ = ['Backtester', 'Portfolio', 'DataPreparation', 'ScoringEngine']

