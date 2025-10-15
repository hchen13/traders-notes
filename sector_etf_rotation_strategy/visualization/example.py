"""
可视化引擎使用示例

演示如何使用VisualizationEngine进行ETF分析和回测结果可视化
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from visualization_engine import VisualizationEngine


def generate_sample_data(days: int = 250) -> pd.DataFrame:
    """
    生成模拟ETF数据（仅用于演示）

    Args:
        days: 数据天数

    Returns:
        包含OHLCV的DataFrame
    """
    dates = pd.date_range(end=datetime.now(), periods=days, freq='D')

    # 模拟价格走势
    np.random.seed(42)
    close_prices = 100 * np.exp(np.cumsum(np.random.randn(days) * 0.02))

    data = pd.DataFrame({
        'open': close_prices * (1 + np.random.randn(days) * 0.01),
        'high': close_prices * (1 + abs(np.random.randn(days)) * 0.02),
        'low': close_prices * (1 - abs(np.random.randn(days)) * 0.02),
        'close': close_prices,
        'volume': np.random.randint(1000000, 10000000, days)
    }, index=dates)

    # 确保high是最高，low是最低
    data['high'] = data[['open', 'close', 'high']].max(axis=1)
    data['low'] = data[['open', 'close', 'low']].min(axis=1)

    return data


def example_1_basic_candlestick():
    """示例1: 基础K线图"""
    print("\n" + "="*60)
    print("示例1: 基础K线图")
    print("="*60)

    vis_engine = VisualizationEngine(theme="light")
    etf_data = generate_sample_data(days=200)

    fig = vis_engine.create_candlestick_chart(
        etf_data=etf_data,
        etf_name="人工智能ETF (159819.SZ)",
        show_volume=True
    )

    vis_engine.export_html(fig, "example_1_candlestick.html")
    print("✅ 已生成: example_1_candlestick.html")


def example_2_candlestick_with_indicators():
    """示例2: K线图 + 均线 + 回归线"""
    print("\n" + "="*60)
    print("示例2: K线图 + 技术指标")
    print("="*60)

    vis_engine = VisualizationEngine(theme="light")
    etf_data = generate_sample_data(days=200)

    fig = vis_engine.create_candlestick_chart(
        etf_data=etf_data,
        etf_name="人工智能ETF (159819.SZ)",
        show_volume=True,
        show_regression=True,
        regression_window=20,
        ma_periods=[5, 10, 20]
    )

    vis_engine.export_html(fig, "example_2_candlestick_indicators.html")
    print("✅ 已生成: example_2_candlestick_indicators.html")


def example_3_multi_etf_comparison():
    """示例3: 多ETF对比"""
    print("\n" + "="*60)
    print("示例3: 多ETF对比")
    print("="*60)

    vis_engine = VisualizationEngine(theme="light")

    # 生成多个ETF数据
    etf_data_dict = {
        "AI ETF": generate_sample_data(days=200),
        "芯片ETF": generate_sample_data(days=200),
        "5G ETF": generate_sample_data(days=200),
        "消费ETF": generate_sample_data(days=200)
    }

    # 归一化对比
    fig1 = vis_engine.create_multi_etf_comparison(
        etf_data_dict=etf_data_dict,
        mode="normalized"
    )
    vis_engine.export_html(fig1, "example_3_multi_normalized.html")
    print("✅ 已生成: example_3_multi_normalized.html")

    # 网格布局
    fig2 = vis_engine.create_multi_etf_comparison(
        etf_data_dict=etf_data_dict,
        mode="grid"
    )
    vis_engine.export_html(fig2, "example_3_multi_grid.html")
    print("✅ 已生成: example_3_multi_grid.html")


def example_4_rsrs_analysis():
    """示例4: RSRS择时分析"""
    print("\n" + "="*60)
    print("示例4: RSRS择时分析")
    print("="*60)

    vis_engine = VisualizationEngine(theme="light")

    # 生成模拟指数数据
    index_data = generate_sample_data(days=600)

    # 生成模拟RSRS数据
    dates = index_data.index[-200:]
    rsrs_scores = pd.Series(
        np.sin(np.linspace(0, 4*np.pi, 200)) + np.random.randn(200) * 0.3,
        index=dates
    )

    # 生成信号
    signals = pd.Series(index=dates, dtype=object)
    signals[rsrs_scores > 0.7] = 'BUY'
    signals[rsrs_scores < -0.7] = 'SELL'
    signals[signals.isna()] = 'KEEP'

    # 斜率和R²
    slopes = pd.Series(np.random.randn(200) * 0.01 + 0.005, index=dates)
    r2s = pd.Series(np.random.rand(200) * 0.3 + 0.6, index=dates)

    fig = vis_engine.create_rsrs_analysis_dashboard(
        index_data=index_data.iloc[-200:],
        rsrs_scores=rsrs_scores,
        signals=signals,
        slope_series=slopes,
        r2_series=r2s,
        threshold=0.7
    )

    vis_engine.export_html(fig, "example_4_rsrs_analysis.html")
    print("✅ 已生成: example_4_rsrs_analysis.html")


def example_5_backtest_dashboard():
    """示例5: 回测结果仪表盘"""
    print("\n" + "="*60)
    print("示例5: 回测结果仪表盘")
    print("="*60)

    vis_engine = VisualizationEngine(theme="light")

    # 模拟回测结果
    backtest_result = {
        'total_return': 9.162,
        'annual_return': 0.5139,
        'sharpe_ratio': 1.46,
        'max_drawdown': -0.28,
        'win_rate': 0.68,
        'profit_loss_ratio': 2.3,
        'total_trades': 45
    }

    # 生成净值曲线
    days = 1200
    dates = pd.date_range(end=datetime.now(), periods=days, freq='D')
    equity_curve = pd.Series(
        100 * np.exp(np.cumsum(np.random.randn(days) * 0.015 + 0.001)),
        index=dates
    )
    benchmark_curve = pd.Series(
        100 * np.exp(np.cumsum(np.random.randn(days) * 0.01)),
        index=dates
    )

    # 生成交易记录
    trades = []
    etf_codes = ['159819.SZ', '515050.SH', '159995.SZ', '159766.SZ']
    start_date = dates[0]

    for i in range(45):
        entry = start_date + timedelta(days=i*25)
        exit_date = entry + timedelta(days=15 + np.random.randint(0, 20))
        trades.append({
            'etf_code': etf_codes[i % len(etf_codes)],
            'entry_date': entry.strftime('%Y-%m-%d'),
            'exit_date': exit_date.strftime('%Y-%m-%d'),
            'return': np.random.randn() * 0.15 + 0.05
        })

    fig = vis_engine.create_backtest_dashboard(
        backtest_result=backtest_result,
        trades=trades,
        equity_curve=equity_curve,
        benchmark_curve=benchmark_curve
    )

    vis_engine.export_html(fig, "example_5_backtest_dashboard.html")
    print("✅ 已生成: example_5_backtest_dashboard.html")


def example_6_theme_comparison():
    """示例6: 主题对比（浅色 vs 深色）"""
    print("\n" + "="*60)
    print("示例6: 主题对比")
    print("="*60)

    etf_data = generate_sample_data(days=200)

    # 浅色主题
    vis_light = VisualizationEngine(theme="light")
    fig_light = vis_light.create_candlestick_chart(
        etf_data=etf_data,
        etf_name="AI ETF - 浅色主题",
        show_volume=True,
        show_regression=True
    )
    vis_light.export_html(fig_light, "example_6_theme_light.html")
    print("✅ 已生成: example_6_theme_light.html")

    # 深色主题
    vis_dark = VisualizationEngine(theme="dark")
    fig_dark = vis_dark.create_candlestick_chart(
        etf_data=etf_data,
        etf_name="AI ETF - 深色主题",
        show_volume=True,
        show_regression=True
    )
    vis_dark.export_html(fig_dark, "example_6_theme_dark.html")
    print("✅ 已生成: example_6_theme_dark.html")


def example_7_individual_components():
    """示例7: 单独使用各个组件"""
    print("\n" + "="*60)
    print("示例7: 单独使用各个组件")
    print("="*60)

    from rsrs_analyzer import RsrsAnalyzer
    from backtest_dashboard import BacktestDashboard

    # 使用RsrsAnalyzer
    rsrs_analyzer = RsrsAnalyzer(theme="light")

    dates = pd.date_range(end=datetime.now(), periods=200, freq='D')
    rsrs_scores = pd.Series(np.sin(np.linspace(0, 4*np.pi, 200)), index=dates)
    signals = pd.Series(['KEEP'] * 200, index=dates)
    signals[rsrs_scores > 0.7] = 'BUY'
    signals[rsrs_scores < -0.7] = 'SELL'

    fig1 = rsrs_analyzer.plot_rsrs_score_with_signals(
        rsrs_scores=rsrs_scores,
        signals=signals,
        threshold=0.7
    )

    VisualizationEngine().export_html(fig1, "example_7_rsrs_signals.html")
    print("✅ 已生成: example_7_rsrs_signals.html")

    # 使用BacktestDashboard
    dashboard = BacktestDashboard(theme="light")

    equity = pd.Series(
        100 * np.exp(np.cumsum(np.random.randn(500) * 0.01 + 0.001)),
        index=pd.date_range(end=datetime.now(), periods=500, freq='D')
    )

    fig2 = dashboard.create_drawdown_chart(equity)

    VisualizationEngine().export_html(fig2, "example_7_drawdown.html")
    print("✅ 已生成: example_7_drawdown.html")


def run_all_examples():
    """运行所有示例"""
    print("\n" + "="*60)
    print("可视化引擎示例程序")
    print("="*60)

    examples = [
        example_1_basic_candlestick,
        example_2_candlestick_with_indicators,
        example_3_multi_etf_comparison,
        example_4_rsrs_analysis,
        example_5_backtest_dashboard,
        example_6_theme_comparison,
        example_7_individual_components
    ]

    for example_func in examples:
        try:
            example_func()
        except Exception as e:
            print(f"❌ {example_func.__name__} 执行失败: {e}")

    print("\n" + "="*60)
    print("✅ 所有示例已完成！")
    print("="*60)
    print("\n请在浏览器中打开生成的HTML文件查看可视化结果。")


if __name__ == "__main__":
    run_all_examples()

