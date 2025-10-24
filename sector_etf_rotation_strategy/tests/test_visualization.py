"""
可视化引擎单元测试
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import sys
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from visualization.visualization_engine import VisualizationEngine
from visualization.candlestick_plotter import CandlestickPlotter
from visualization.rsrs_analyzer import RsrsAnalyzer
from visualization.backtest_dashboard import BacktestDashboard


@pytest.fixture
def sample_etf_data():
    """生成样本ETF数据"""
    dates = pd.date_range(end=datetime.now(), periods=100, freq='D')
    np.random.seed(42)

    close_prices = 100 * np.exp(np.cumsum(np.random.randn(100) * 0.02))

    data = pd.DataFrame({
        'open': close_prices * (1 + np.random.randn(100) * 0.01),
        'high': close_prices * (1 + abs(np.random.randn(100)) * 0.02),
        'low': close_prices * (1 - abs(np.random.randn(100)) * 0.02),
        'close': close_prices,
        'volume': np.random.randint(1000000, 10000000, 100)
    }, index=dates)

    # 确保high是最高，low是最低
    data['high'] = data[['open', 'close', 'high']].max(axis=1)
    data['low'] = data[['open', 'close', 'low']].min(axis=1)

    return data


@pytest.fixture
def sample_rsrs_data():
    """生成样本RSRS数据"""
    dates = pd.date_range(end=datetime.now(), periods=100, freq='D')

    rsrs_scores = pd.Series(
        np.sin(np.linspace(0, 4*np.pi, 100)),
        index=dates
    )

    signals = pd.Series(index=dates, dtype=object)
    signals[rsrs_scores > 0.7] = 'BUY'
    signals[rsrs_scores < -0.7] = 'SELL'
    signals[signals.isna()] = 'KEEP'

    slopes = pd.Series(np.random.randn(100) * 0.01, index=dates)
    r2s = pd.Series(np.random.rand(100) * 0.3 + 0.6, index=dates)

    return {
        'scores': rsrs_scores,
        'signals': signals,
        'slopes': slopes,
        'r2s': r2s
    }


@pytest.fixture
def sample_backtest_data():
    """生成样本回测数据"""
    days = 200
    dates = pd.date_range(end=datetime.now(), periods=days, freq='D')

    equity_curve = pd.Series(
        100 * np.exp(np.cumsum(np.random.randn(days) * 0.01 + 0.001)),
        index=dates
    )

    trades = [
        {
            'etf_code': '159819.SZ',
            'entry_date': (datetime.now() - timedelta(days=50)).strftime('%Y-%m-%d'),
            'exit_date': (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d'),
            'return': 0.15
        },
        {
            'etf_code': '515050.SH',
            'entry_date': (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d'),
            'exit_date': (datetime.now() - timedelta(days=10)).strftime('%Y-%m-%d'),
            'return': -0.05
        }
    ]

    backtest_result = {
        'total_return': 1.5,
        'annual_return': 0.35,
        'sharpe_ratio': 1.2,
        'max_drawdown': -0.15,
        'win_rate': 0.65,
        'profit_loss_ratio': 2.0,
        'total_trades': 20
    }

    return {
        'equity_curve': equity_curve,
        'trades': trades,
        'backtest_result': backtest_result
    }


class TestVisualizationEngine:
    """测试VisualizationEngine类"""

    def test_initialization(self):
        """测试初始化"""
        vis_engine = VisualizationEngine(theme="light")
        assert vis_engine.theme == "light"
        assert vis_engine.candlestick_plotter is not None
        assert vis_engine.rsrs_analyzer is not None
        assert vis_engine.backtest_dashboard is not None

    def test_invalid_theme(self):
        """测试无效主题"""
        with pytest.raises(ValueError):
            VisualizationEngine(theme="invalid_theme")

    def test_create_candlestick_chart(self, sample_etf_data):
        """测试创建K线图"""
        vis_engine = VisualizationEngine()
        fig = vis_engine.create_candlestick_chart(
            etf_data=sample_etf_data,
            etf_name="Test ETF",
            show_volume=True
        )

        assert fig is not None
        assert len(fig.data) > 0

    def test_create_candlestick_with_regression(self, sample_etf_data):
        """测试创建带回归线的K线图"""
        vis_engine = VisualizationEngine()
        fig = vis_engine.create_candlestick_chart(
            etf_data=sample_etf_data,
            etf_name="Test ETF",
            show_volume=True,
            show_regression=True,
            regression_window=20
        )

        assert fig is not None
        assert len(fig.data) > 1  # K线 + 回归线

    def test_multi_etf_comparison_normalized(self, sample_etf_data):
        """测试多ETF归一化对比"""
        vis_engine = VisualizationEngine()
        etf_dict = {
            "ETF1": sample_etf_data,
            "ETF2": sample_etf_data.copy(),
            "ETF3": sample_etf_data.copy()
        }

        fig = vis_engine.create_multi_etf_comparison(
            etf_data_dict=etf_dict,
            mode="normalized"
        )

        assert fig is not None
        assert len(fig.data) == 3

    def test_multi_etf_comparison_grid(self, sample_etf_data):
        """测试多ETF网格对比"""
        vis_engine = VisualizationEngine()
        etf_dict = {
            "ETF1": sample_etf_data,
            "ETF2": sample_etf_data.copy()
        }

        fig = vis_engine.create_multi_etf_comparison(
            etf_data_dict=etf_dict,
            mode="grid"
        )

        assert fig is not None

    def test_rsrs_analysis_dashboard(self, sample_etf_data, sample_rsrs_data):
        """测试RSRS分析仪表盘"""
        vis_engine = VisualizationEngine()
        fig = vis_engine.create_rsrs_analysis_dashboard(
            price_data=sample_etf_data,
            rsrs_scores=sample_rsrs_data['scores'],
            signals=sample_rsrs_data['signals'],
            slope_series=sample_rsrs_data['slopes'],
            r2_series=sample_rsrs_data['r2s']
        )

        assert fig is not None

    def test_backtest_dashboard(self, sample_backtest_data):
        """测试回测仪表盘"""
        vis_engine = VisualizationEngine()
        fig = vis_engine.create_backtest_dashboard(
            backtest_result=sample_backtest_data['backtest_result'],
            trades=sample_backtest_data['trades'],
            equity_curve=sample_backtest_data['equity_curve']
        )

        assert fig is not None

    def test_theme_switching(self):
        """测试主题切换"""
        vis_engine = VisualizationEngine(theme="light")
        assert vis_engine.theme == "light"

        vis_engine.set_theme("dark")
        assert vis_engine.theme == "dark"

    def test_get_theme_colors(self):
        """测试获取主题颜色"""
        vis_engine = VisualizationEngine()
        colors = vis_engine.get_theme_colors()

        assert isinstance(colors, dict)
        assert 'up' in colors
        assert 'down' in colors
        assert 'buy' in colors
        assert 'sell' in colors


class TestCandlestickPlotter:
    """测试CandlestickPlotter类"""

    def test_create_basic_candlestick(self, sample_etf_data):
        """测试创建基础K线"""
        plotter = CandlestickPlotter()
        candlestick = plotter.create_basic_candlestick(sample_etf_data)

        assert candlestick is not None
        assert candlestick.type == 'candlestick'

    def test_add_regression_line(self, sample_etf_data):
        """测试添加回归线"""
        import plotly.graph_objects as go

        plotter = CandlestickPlotter()
        fig = go.Figure()
        fig = plotter.add_regression_line(fig, sample_etf_data, window=20)

        assert fig is not None


class TestRsrsAnalyzer:
    """测试RsrsAnalyzer类"""

    def test_plot_rsrs_score(self, sample_rsrs_data):
        """测试绘制RSRS得分"""
        analyzer = RsrsAnalyzer()
        fig = analyzer.plot_rsrs_score_with_signals(
            rsrs_scores=sample_rsrs_data['scores'],
            signals=sample_rsrs_data['signals']
        )

        assert fig is not None
        assert len(fig.data) > 0

    def test_plot_slope_r2_analysis(self, sample_rsrs_data):
        """测试绘制斜率和R²分析"""
        analyzer = RsrsAnalyzer()
        fig = analyzer.plot_slope_r2_analysis(
            slopes=sample_rsrs_data['slopes'],
            r2s=sample_rsrs_data['r2s']
        )

        assert fig is not None

    def test_plot_zscore_distribution(self, sample_rsrs_data):
        """测试绘制Z-score分布"""
        analyzer = RsrsAnalyzer()
        zscore_series = (sample_rsrs_data['slopes'] - sample_rsrs_data['slopes'].mean()) / \
                       sample_rsrs_data['slopes'].std()

        fig = analyzer.plot_zscore_distribution(zscore_series)

        assert fig is not None


class TestBacktestDashboard:
    """测试BacktestDashboard类"""

    def test_create_equity_curve(self, sample_backtest_data):
        """测试创建净值曲线"""
        dashboard = BacktestDashboard()
        fig = dashboard.create_equity_curve(
            equity=sample_backtest_data['equity_curve']
        )

        assert fig is not None

    def test_create_drawdown_chart(self, sample_backtest_data):
        """测试创建回撤图"""
        dashboard = BacktestDashboard()
        fig = dashboard.create_drawdown_chart(
            equity=sample_backtest_data['equity_curve']
        )

        assert fig is not None

    def test_create_trade_timeline(self, sample_backtest_data):
        """测试创建交易时间线"""
        dashboard = BacktestDashboard()
        fig = dashboard.create_trade_timeline(
            trades=sample_backtest_data['trades']
        )

        assert fig is not None

    def test_create_holdings_distribution(self, sample_backtest_data):
        """测试创建持仓分布"""
        dashboard = BacktestDashboard()
        fig = dashboard.create_holdings_distribution(
            trades=sample_backtest_data['trades']
        )

        assert fig is not None


if __name__ == '__main__':
    pytest.main([__file__, '-v'])

