"""
缠论策略使用示例
Interweaving Theory Strategy Usage Example

演示如何使用缠论策略进行市场分析和交易决策
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import yfinance as yf
import matplotlib.pyplot as plt
from typing import Dict, List

from .strategy import InterweavingStrategy, StrategyConfig
from .signals import TradingSignal


def load_sample_data(symbol: str = "AAPL", period: str = "1y") -> pd.DataFrame:
    """
    加载示例数据

    Parameters:
    -----------
    symbol : str
        股票代码
    period : str
        数据周期

    Returns:
    --------
    pd.DataFrame
        K线数据
    """
    try:
        # 使用yfinance下载实时数据
        stock = yf.Ticker(symbol)
        df = stock.history(period=period)

        # 重置索引并将日期转为列
        df.reset_index(inplace=True)
        df.rename(columns={'Date': 'time'}, inplace=True)

        # 确保数据格式正确
        df['time'] = pd.to_datetime(df['time'])
        df = df.sort_values('time').reset_index(drop=True)

        return df

    except Exception as e:
        print(f"无法下载实时数据，使用模拟数据: {str(e)}")
        return generate_mock_data()


def generate_mock_data(n_days: int = 252) -> pd.DataFrame:
    """
    生成模拟K线数据

    Parameters:
    -----------
    n_days : int
        生成天数

    Returns:
    --------
    pd.DataFrame
        模拟K线数据
    """
    np.random.seed(42)

    # 生成时间序列
    start_date = datetime.now() - timedelta(days=n_days)
    dates = pd.date_range(start=start_date, periods=n_days, freq='D')

    # 生成价格数据（带趋势的随机游走）
    returns = np.random.normal(0.001, 0.02, n_days)
    prices = [100.0]  # 初始价格

    for ret in returns[1:]:
        prices.append(prices[-1] * (1 + ret))

    prices = np.array(prices)

    # 生成OHLC数据
    high_noise = np.random.uniform(0, 0.02, n_days)
    low_noise = np.random.uniform(0, 0.02, n_days)
    open_noise = np.random.uniform(-0.01, 0.01, n_days)

    opens = prices * (1 + open_noise)
    highs = prices * (1 + high_noise)
    lows = prices * (1 - low_noise)
    volumes = np.random.randint(1000000, 10000000, n_days)

    df = pd.DataFrame({
        'time': dates,
        'open': opens,
        'high': highs,
        'low': lows,
        'close': prices,
        'volume': volumes
    })

    return df


def analyze_single_symbol(symbol: str = "AAPL") -> Dict:
    """
    分析单个股票的缠论信号

    Parameters:
    -----------
    symbol : str
        股票代码

    Returns:
    --------
    Dict
        分析结果
    """
    print(f"开始分析 {symbol}...")

    # 1. 加载数据
    df = load_sample_data(symbol)
    print(f"加载了 {len(df)} 天的数据")

    # 2. 初始化策略
    config = StrategyConfig(
        min_signal_confidence=0.6,
        default_stop_loss_pct=0.02,
        default_take_profit_pct=0.05
    )
    strategy = InterweavingStrategy(config)

    # 3. 执行分析
    result = strategy.analyze(df)
    print(f"分析完成，当前价格: {result.current_price:.2f}")

    # 4. 获取交易决策
    decision = strategy.get_trading_decision(df)
    print(f"交易决策: {decision}")

    # 5. 显示分析摘要
    print("\n=== 分析摘要 ===")
    print(f"市场阶段: {result.market_phase}")
    print(f"分型数量: {len(result.fractals)}")
    print(f"笔数量: {len(result.strokes)}")
    print(f"线段数量: {len(result.segments)}")
    print(f"中枢数量: {len(result.centers)}")
    print(f"趋势数量: {len(result.trends)}")
    print(f"背驰信号: {len(result.divergences)}")
    print(f"交易信号: {len(result.signals)}")

    # 6. 显示交易信号详情
    if result.signals:
        print("\n=== 交易信号详情 ===")
        for i, signal in enumerate(result.signals[:5]):  # 显示前5个信号
            print(f"{i+1}. {signal.signal_type.value} - {signal.point_type.value}")
            print(f"   价格: {signal.price:.2f}")
            print(f"   置信度: {signal.confidence:.2f}")
            print(f"   原因: {signal.reason}")
            if signal.stop_loss:
                print(f"   止损: {signal.stop_loss:.2f}")
            if signal.take_profit:
                print(f"   止盈: {signal.take_profit:.2f}")
            print()

    # 7. 返回完整结果
    return {
        'data': df,
        'analysis_result': result,
        'trading_decision': decision,
        'strategy_summary': strategy.get_strategy_summary()
    }


def backtest_strategy(symbol: str = "AAPL", period: str = "2y") -> Dict:
    """
    回测缠论策略

    Parameters:
    -----------
    symbol : str
        股票代码
    period : str
        回测周期

    Returns:
    --------
    Dict
        回测结果
    """
    print(f"开始回测 {symbol}，周期 {period}...")

    # 1. 加载数据
    df = load_sample_data(symbol, period)
    print(f"加载了 {len(df)} 天的数据")

    # 2. 初始化策略
    config = StrategyConfig(
        min_signal_confidence=0.7,  # 回测使用更高置信度
        max_signals_per_bar=1        # 回测时每根K线最多一个信号
    )
    strategy = InterweavingStrategy(config)

    # 3. 执行回测
    backtest_result = strategy.backtest(df, initial_capital=100000.0)

    # 4. 显示回测结果
    print("\n=== 回测结果 ===")
    print(f"总交易次数: {backtest_result['total_trades']}")
    print(f"盈利交易次数: {backtest_result['winning_trades']}")
    print(f"总收益率: {backtest_result['total_return']:.2%}")
    print(f"最大回撤: {backtest_result['max_drawdown']:.2%}")
    print(f"最终资金: {backtest_result['final_capital']:.2f}")

    if backtest_result['total_trades'] > 0:
        win_rate = backtest_result['winning_trades'] / backtest_result['total_trades']
        print(f"胜率: {win_rate:.2%}")

    return backtest_result


def visualize_analysis(df: pd.DataFrame, result: 'StrategyResult', symbol: str = "Symbol"):
    """
    可视化分析结果

    Parameters:
    -----------
    df : pd.DataFrame
        K线数据
    result : StrategyResult
        分析结果
    symbol : str
        股票代码
    """
    fig, axes = plt.subplots(3, 1, figsize=(15, 12))
    fig.suptitle(f'{symbol} 缠论分析结果', fontsize=16)

    # 1. 价格图和分型
    ax1 = axes[0]
    ax1.plot(df.index, df['close'], label='收盘价', color='black', linewidth=1)

    # 绘制分型点
    if result.fractals:
        fractal_indices = [f.index for f in result.fractals]
        fractal_prices = []
        for f in result.fractals:
            if f.fractal_type.value == 'top':
                fractal_prices.append(f.high)
            else:
                fractal_prices.append(f.low)

        ax1.scatter(fractal_indices, fractal_prices, color='red', s=30, alpha=0.7, label='分型')

    # 绘制笔
    for stroke in result.strokes:
        ax1.plot([stroke.start_index, stroke.end_index],
                [stroke.start_price, stroke.end_price],
                'b--', alpha=0.6, linewidth=1)

    # 绘制中枢
    for center in result.centers:
        ax1.axhspan(center.low, center.high, alpha=0.2, color='yellow', label='中枢' if center == result.centers[0] else "")

    ax1.set_title('价格走势与分型、笔、中枢')
    ax1.legend()
    ax1.grid(True, alpha=0.3)

    # 2. 信号图
    ax2 = axes[1]
    ax2.plot(df.index, df['close'], label='收盘价', color='black', linewidth=1)

    # 绘制交易信号
    buy_signals = [s for s in result.signals if s.signal_type.value == 'buy']
    sell_signals = [s for s in result.signals if s.signal_type.value == 'sell']

    if buy_signals:
        buy_indices = [s.index for s in buy_signals]
        buy_prices = [s.price for s in buy_signals]
        ax2.scatter(buy_indices, buy_prices, color='green', s=100, marker='^', label='买入信号', alpha=0.8)

    if sell_signals:
        sell_indices = [s.index for s in sell_signals]
        sell_prices = [s.price for s in sell_signals]
        ax2.scatter(sell_indices, sell_prices, color='red', s=100, marker='v', label='卖出信号', alpha=0.8)

    ax2.set_title('交易信号')
    ax2.legend()
    ax2.grid(True, alpha=0.3)

    # 3. 成交量图
    ax3 = axes[2]
    ax3.bar(df.index, df['volume'], color='blue', alpha=0.6)
    ax3.set_title('成交量')
    ax3.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.show()


def run_comprehensive_analysis():
    """运行综合分析示例"""
    print("=== 缠论策略综合分析示例 ===\n")

    # 分析多个股票
    symbols = ["AAPL", "MSFT", "GOOGL"]
    results = {}

    for symbol in symbols:
        try:
            print(f"\n{'='*50}")
            result = analyze_single_symbol(symbol)
            results[symbol] = result

            # 可视化（仅第一个股票）
            if symbol == symbols[0]:
                visualize_analysis(result['data'], result['analysis_result'], symbol)

        except Exception as e:
            print(f"分析 {symbol} 时出错: {str(e)}")
            continue

    # 回测示例
    print(f"\n{'='*50}")
    print("回测示例:")
    try:
        backtest_result = backtest_strategy("AAPL", "1y")
    except Exception as e:
        print(f"回测时出错: {str(e)}")

    print("\n分析完成！")


if __name__ == "__main__":
    # 运行示例
    run_comprehensive_analysis()