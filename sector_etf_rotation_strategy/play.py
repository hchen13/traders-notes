import os
import numpy as np
import pandas as pd
from data.tushare_loader import TushareLoader
from core.etf_pool_manager import EtfPoolManager
from core.momentum_scorer import MomentumScorer
from core.rsrs_scorer import RsrsScorer
from dotenv import load_dotenv
from datetime import datetime
import logging

# 可视化模块
from visualization.backtest_dashboard import BacktestDashboard

# 分析模块
from analytics.metrics import PerformanceMetrics
from analytics.trades import TradeAnalyzer

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)
env_path = os.path.join(os.path.dirname(__file__), ".env")
load_dotenv(override=True, dotenv_path=env_path)

class Portfolio:
    """
    极简ETF投资组合管理类

    基于次日成交机制的回测系统：
    - 信号当天标记，次日执行
    - 支持多ETF同时持仓
    - 资金等分管理
    """

    def __init__(self, initial_cash=100000, commission_rate=0.0005):
        """
        初始化投资组合

        Args:
            initial_cash: 初始资金，默认10万
            commission_rate: 交易手续费率，默认万分之5
        """
        self.initial_cash = initial_cash
        self.commission_rate = commission_rate

        # 当前持仓 {etf_code: {'quantity': int, 'avg_price': float}}
        self.positions = {}

        # 待买入订单 [{'etf_code': str, 'quantity': int, 'order_date': str}]
        self.pending_buy_orders = []

        # 待卖出订单 [{'etf_code': str, 'quantity': int, 'order_date': str}]
        self.pending_sell_orders = []

        # 可用现金
        self.available_cash = initial_cash

        # 交易历史记录
        self.trade_history = []
        self._current_equity = self.initial_cash  # 缓存当前总资产

        # 历史数据收集（用于可视化）
        self.daily_equity = []      # 每日净值序列
        self.daily_positions = []   # 每日持仓记录
        self.daily_cash = []       # 每日现金记录
        self.performance_dates = [] # 交易日期列表

    def update_equity(self, current_prices):
        """更新总资产（需要外部提供当前价格）"""
        positions_value = 0
        for etf_code, position in self.positions.items():
            if etf_code in current_prices:
                current_price = current_prices[etf_code]
                positions_value += current_price * position['quantity']
        total_equity = self.available_cash + positions_value
        self._current_equity = total_equity
        return total_equity

    @property
    def equity(self):
        """总资产（返回最新计算的值）"""
        return self._current_equity

    @property
    def upl(self):
        """未实现盈亏（需要价格数据）"""
        return 0

    @property
    def current_positions(self):
        """当前持仓信息"""
        return self.positions.copy()

    def get_equity_series(self):
        """获取净值序列"""
        return pd.Series(self.daily_equity, index=pd.to_datetime(self.performance_dates))

    def get_trades_for_analysis(self):
        """获取交易记录，转换为可视化引擎所需的格式"""
        trades = []
        for trade in self.trade_history:
            # 转换字段名以匹配可视化引擎的期望
            converted_trade = {
                'date': trade['date'],
                'etf_code': trade['etf_code'],
                'action': trade['action'],
                'quantity': trade['quantity'],
                'price': trade['price'],
                'amount': trade['amount'],
                'commission': trade['commission'],
                'entry_date': trade['date'],   # 添加entry_date字段
                'exit_date': trade['date']      # 添加exit_date字段
            }
            trades.append(converted_trade)
        return trades

    def get_daily_positions(self):
        """获取每日持仓记录"""
        return self.daily_positions.copy()

    def open_positions(self, etf_code, quantity, order_date):
        """
        标记买入订单（次日执行）

        Args:
            etf_code: ETF代码
            quantity: 买入数量
            order_date: 订单日期
        """
        # 检查是否已经持有该ETF（避免重复买入）
        if etf_code not in self.positions:
            # 检查是否已经有待买入订单
            existing_order = next((order for order in self.pending_buy_orders
                                 if order['etf_code'] == etf_code), None)
            if not existing_order:
                self.pending_buy_orders.append({
                    'etf_code': etf_code,
                    'quantity': quantity,
                    'order_date': order_date
                })

    def update_position_status(self, signals_dict, current_date):
        """
        检查持仓ETF信号，标记卖出订单

        Args:
            signals_dict: 当日信号字典 {etf_code: signal}
            current_date: 当前日期
        """
        for etf_code in list(self.positions.keys()):
            if etf_code in signals_dict:
                signal = signals_dict[etf_code]
                if signal == 'SELL':
                    # 标记全部卖出
                    quantity = self.positions[etf_code]['quantity']
                    self.pending_sell_orders.append({
                        'etf_code': etf_code,
                        'quantity': quantity,
                        'order_date': current_date
                    })

    def update_market_status(self, kline_dict, current_date):
        """
        根据当日市场数据执行挂单，并更新总资产

        Args:
            kline_dict: 当日K线数据 {etf_code: ohlc_data}
            current_date: 当前日期
        """
        # 执行买入订单
        executed_orders = []
        for order in self.pending_buy_orders:
            etf_code = order['etf_code']
            if etf_code in kline_dict:
                open_price = kline_dict[etf_code]['open'].iloc[0]  # 假设是单日数据
                quantity = order['quantity']
                trade_amount = open_price * quantity
                commission = trade_amount * self.commission_rate
                total_cost = trade_amount + commission

                if total_cost <= self.available_cash:
                    # 执行买入
                    self.positions[etf_code] = {
                        'quantity': quantity,
                        'avg_price': open_price
                    }
                    self.available_cash -= total_cost

                    self.trade_history.append({
                        'date': current_date,
                        'etf_code': etf_code,
                        'action': 'BUY',
                        'quantity': quantity,
                        'price': open_price,
                        'amount': trade_amount,
                        'commission': commission
                    })
                    executed_orders.append(order)

        # 执行卖出订单
        for order in self.pending_sell_orders:
            etf_code = order['etf_code']
            if etf_code in kline_dict and etf_code in self.positions:
                open_price = kline_dict[etf_code]['open'].iloc[0]
                quantity = order['quantity']
                trade_amount = open_price * quantity
                commission = trade_amount * self.commission_rate
                net_proceeds = trade_amount - commission

                # 执行卖出
                del self.positions[etf_code]
                self.available_cash += net_proceeds

                self.trade_history.append({
                    'date': current_date,
                    'etf_code': etf_code,
                    'action': 'SELL',
                    'quantity': quantity,
                    'price': open_price,
                    'amount': trade_amount,
                    'commission': commission
                })
                executed_orders.append(order)

        # 移除已执行的订单
        for order in executed_orders:
            if order in self.pending_buy_orders:
                self.pending_buy_orders.remove(order)
            if order in self.pending_sell_orders:
                self.pending_sell_orders.remove(order)

        # 更新总资产（基于当日收盘价）
        current_prices = {}
        for etf_code, ohlc_data in kline_dict.items():
            if not ohlc_data.empty:
                current_prices[etf_code] = ohlc_data.iloc[0]['close']  # 使用收盘价
        self._current_equity = self.update_equity(current_prices)


# 初始化组件
loader = TushareLoader()

# 获取当前文件所在目录的路径
current_dir = os.path.dirname(os.path.abspath(__file__))
config_file = os.path.join(current_dir, "etf_pool.csv")

etf_pool_manager = EtfPoolManager(loader, config_file=config_file)

# 回测参数
top_k = 2
momentum_threshold = 20
momentum_window = rsrs_window = 20
rsrs_threshold = 0.7
rsrs_ma_window = 20
rsrs_ma_diff_days = 5
zscore_window = 600

# Portfolio回测参数
initial_cash = 100000  # 10万初始资金
commission_rate = 0.0005  # 万分之5手续费

# 初始化打分器
momentum_scorer = MomentumScorer(window_days=momentum_window, min_data_days=momentum_window + 5)
rsrs_scorer = RsrsScorer(
    rsrs_window=rsrs_window, 
    ma_window=momentum_window, 
    ma_diff_days=rsrs_ma_diff_days, 
    threshold=rsrs_threshold,
    zscore_window=zscore_window
)


def load_all_etf_data(start_date: str, end_date: str) -> tuple:
    """
    加载所有ETF的K线数据

    Args:
        start_date: 开始日期 (YYYYMMDD)
        end_date: 结束日期 (YYYYMMDD)

    Returns:
        tuple: (kline_dict, etf_info_dict)
    """
    print("开始加载ETF池中所有ETF的K线数据...")
    print(f"时间范围: {start_date} - {end_date}")
    print("=" * 60)

    kline_dict = {}
    etf_info_dict = {}

    for etf in etf_pool_manager.pool:
        etf_code = etf['etf_code']
        etf_name = etf['etf_name']

        print(f"正在加载 {etf_name}({etf_code})...")

        try:
            candlesticks = loader.load_etf_daily(etf_code, start_date, end_date)

            if candlesticks is None or candlesticks.empty:
                print(f"  ⚠️  {etf_code}: 无数据，跳过")
                continue

            kline_dict[etf_code] = candlesticks
            etf_info_dict[etf_code] = {
                'name': etf_name,
                'list_date': etf.get('list_date', ''),
                'data_count': len(candlesticks)
            }

            first_date = candlesticks['trade_date'].iloc[0]
            last_date = candlesticks['trade_date'].iloc[-1]
            print(f"  ✅ {etf_code}: 成功加载 {len(candlesticks)} 条记录")
            print(f"     数据范围: {first_date} - {last_date}")

        except Exception as e:
            print(f"  ❌ {etf_code}: 加载失败 - {e}")
            continue

    print("=" * 60)
    print(f"成功加载 {len(kline_dict)} 个ETF的数据")

    return kline_dict, etf_info_dict


def align_etf_data_by_latest_start(kline_dict: dict, etf_info_dict: dict, verbose: bool = True) -> tuple:
    """
    按最晚上市日期对齐所有ETF数据

    Args:
        kline_dict: 原始K线数据字典
        etf_info_dict: ETF信息字典
        verbose: 是否显示详细信息

    Returns:
        tuple: (aligned_kline_dict, alignment_date)
    """
    if verbose:
        print("\n正在分析数据对齐基准...")

    # 找到每个ETF最早的交易日期
    etf_earliest_dates = {}
    for etf_code, df in kline_dict.items():
        earliest_date = df['trade_date'].min()
        etf_earliest_dates[etf_code] = earliest_date
        if verbose:
            print(f"  {etf_code}({etf_info_dict[etf_code]['name']}): 最早日期 {earliest_date}")

    # 找到最晚的最早日期（即最晚上市的ETF）
    alignment_date = max(etf_earliest_dates.values())
    latest_etf = max(etf_earliest_dates, key=etf_earliest_dates.get)

    if verbose:
        print(f"\n📅 数据对齐基准日期: {alignment_date}")
        print(f"📈 最晚上市的ETF: {latest_etf}({etf_info_dict[latest_etf]['name']})")
        print("\n正在对齐数据...")

    # 对齐数据
    aligned_kline_dict = {}
    for etf_code, df in kline_dict.items():
        aligned_df = df[df['trade_date'] >= alignment_date].copy()
        aligned_kline_dict[etf_code] = aligned_df

        if verbose:
            original_count = len(df)
            aligned_count = len(aligned_df)
            removed_count = original_count - aligned_count

            print(f"  {etf_code}: {original_count} -> {aligned_count} 条记录")
            if removed_count > 0:
                print(f"    (移除了 {removed_count} 条早期数据)")

    return aligned_kline_dict, alignment_date


def analyze_data_consistency(aligned_kline_dict: dict, etf_info_dict: dict, alignment_date: str) -> tuple:
    """
    分析数据一致性，检查缺失的交易日并补充数据

    Args:
        aligned_kline_dict: 对齐后的K线数据
        etf_info_dict: ETF信息字典
        alignment_date: 对齐基准日期

    Returns:
        tuple: (final_kline_dict, final_data_count)
    """
    print("\n" + "=" * 60)
    print("数据对齐完成！")
    print("=" * 60)

    all_lengths = [len(df) for df in aligned_kline_dict.values()]
    final_data_count = all_lengths[0] if all_lengths else 0

    print(f"对齐后数据量: {final_data_count} 条记录")
    print(f"对齐基准日期: {alignment_date}")
    print(f"成功对齐的ETF数量: {len(aligned_kline_dict)}")

    print("\n各ETF数据统计:")
    for etf_code, df in aligned_kline_dict.items():
        etf_name = etf_info_dict[etf_code]['name']
        count = len(df)
        status = "✅" if count == final_data_count else "⚠️"
        print(f"  {status} {etf_code}({etf_name}): {count} 条记录")

    # 检查数据长度一致性
    if len(set(all_lengths)) == 1:
        print("\n✅ 所有ETF数据长度一致，对齐成功！")
        final_kline_dict = aligned_kline_dict
    else:
        print("\n⚠️  警告：ETF数据长度不一致，正在分析缺失数据...")
        missing_etfs = _find_missing_trading_days(aligned_kline_dict, all_lengths)

        # 补充缺失的数据
        if missing_etfs:
            final_kline_dict = _fill_missing_trading_days(aligned_kline_dict, missing_etfs)

            # 重新计算数据统计
            final_lengths = [len(df) for df in final_kline_dict.values()]
            final_data_count = final_lengths[0] if final_lengths else 0

            print("\n📊 数据补充后的最终统计:")
            for etf_code, df in final_kline_dict.items():
                etf_name = etf_info_dict[etf_code]['name']
                count = len(df)
                status = "✅" if count == final_data_count else "❌"
                print(f"  {status} {etf_code}({etf_name}): {count} 条记录")
        else:
            final_kline_dict = aligned_kline_dict

    print(f"\n📊 最终K线数据已准备完成")
    print(f"📅 共 {final_data_count} 个交易日")
    print(f"📈 包含 {len(final_kline_dict)} 个ETF")

    return final_kline_dict, final_data_count


def _find_missing_trading_days(aligned_kline_dict: dict, all_lengths: list):
    """
    找出缺失的交易日（内部函数）
    """
    print("\n🔍 分析数据缺失的交易日:")

    # 获取正常长度的ETF作为参考
    reference_etf = None
    reference_dates = None
    max_length = max(all_lengths)

    for etf_code, df in aligned_kline_dict.items():
        if len(df) == max_length:
            reference_etf = etf_code
            reference_dates = set(df['trade_date'].tolist())
            break

    print(f"  参考ETF: {reference_etf} ({max_length}条记录)")

    # 检查所有ETF的缺失情况
    missing_etfs = {}
    for etf_code, df in aligned_kline_dict.items():
        if len(df) < max_length:
            etf_dates = set(df['trade_date'].tolist())
            missing_dates = reference_dates - etf_dates
            if missing_dates:
                missing_etfs[etf_code] = sorted(missing_dates)

    # 报告缺失情况
    if missing_etfs:
        print(f"\n❌ 发现 {len(missing_etfs)} 个ETF存在数据缺失:")
        for etf_code, missing_dates in missing_etfs.items():
            print(f"  {etf_code}: 缺失 {len(missing_dates)} 个交易日")
            for date in missing_dates:
                print(f"    {date}")
            print()
    else:
        print("\n✅ 所有ETF数据完整，无缺失交易日")

    return missing_etfs


def _fill_missing_trading_days(aligned_kline_dict: dict, missing_etfs: dict):
    """
    补充缺失的交易日数据为NaN

    Args:
        aligned_kline_dict: 对齐后的K线数据字典
        missing_etfs: 缺失的ETF及其缺失日期字典

    Returns:
        dict: 补充数据后的K线数据字典
    """
    if not missing_etfs:
        return aligned_kline_dict

    print("\n🔧 正在补充缺失的交易日数据...")

    # 获取参考ETF的所有日期
    reference_dates = None
    for etf_code, df in aligned_kline_dict.items():
        if etf_code not in missing_etfs:  # 找到一个完整的ETF作为参考
            reference_dates = sorted(df['trade_date'].tolist())
            break

    if not reference_dates:
        print("❌ 无法找到完整的参考ETF")
        return aligned_kline_dict

    filled_kline_dict = {}

    for etf_code, df in aligned_kline_dict.items():
        if etf_code in missing_etfs:
            # 需要补充数据的ETF
            print(f"  补充 {etf_code} 的数据...")

            missing_dates = missing_etfs[etf_code]
            existing_df = df.copy()

            # 创建缺失日期的NaN行
            missing_rows = []
            for missing_date in missing_dates:
                # 获取相邻日期的数据结构
                nan_row = {'trade_date': missing_date}
                for col in existing_df.columns:
                    if col != 'trade_date':
                        nan_row[col] = np.nan
                missing_rows.append(nan_row)

            # 添加缺失的行
            missing_df = pd.DataFrame(missing_rows)
            filled_df = pd.concat([existing_df, missing_df], ignore_index=True)

            # 按trade_date排序
            filled_df = filled_df.sort_values('trade_date').reset_index(drop=True)

            print(f"    补充了 {len(missing_dates)} 条记录")
            filled_kline_dict[etf_code] = filled_df

        else:
            # 完整的ETF，直接使用原数据
            filled_kline_dict[etf_code] = df.copy()

    print("✅ 缺失数据补充完成")
    return filled_kline_dict


def calculate_momentum_series(close_prices: pd.Series, window_days: int = 20, min_data_days: int = 25) -> pd.Series:
    """
    计算动量打分的时间序列

    使用滚动窗口计算每个交易日的动量得分

    Args:
        close_prices: 收盘价序列
        window_days: 动量计算窗口天数
        min_data_days: 最小数据要求

    Returns:
        pd.Series: 动量得分序列
    """
    momentum_scores = []

    for i in range(len(close_prices)):
        if i < min_data_days - 1:  # 数据不足，填充NaN
            momentum_scores.append(np.nan)
        else:
            # 取当前日期之前的数据进行计算
            current_data = close_prices.iloc[:i+1]  # 从开始到当前日期

            try:
                # 使用现有动量打分器计算
                score = momentum_scorer.calculate_momentum_score(current_data)
                momentum_scores.append(score)
            except ValueError:
                momentum_scores.append(np.nan)

    return pd.Series(momentum_scores, index=close_prices.index)


def calculate_etf_scores(final_kline_dict: dict, etf_info_dict: dict) -> tuple:
    """
    为所有ETF计算动量和RSRS打分

    Args:
        final_kline_dict: 最终的K线数据字典
        etf_info_dict: ETF信息字典

    Returns:
        tuple: (momentum_scores_dict, rsrs_scores_dict)
    """
    print("\n" + "=" * 60)
    print("开始计算ETF动量和RSRS打分...")
    print("=" * 60)

    momentum_scores_dict = {}
    rsrs_scores_dict = {}
    signals_dict = {}

    for etf_code, df in final_kline_dict.items():
        etf_name = etf_info_dict[etf_code]['name']
        print(f"\n正在计算 {etf_name}({etf_code}) 的打分...")

        try:
            # 1. 计算动量打分序列
            print("  📈 计算动量打分序列...")
            momentum_score_series = calculate_momentum_series(df['close'])
            momentum_scores_dict[etf_code] = momentum_score_series
            valid_momentum = momentum_score_series.notna().sum()
            print(f"    ✅ 动量打分完成: {valid_momentum}/{len(momentum_score_series)} 个有效数据点")

            # 2. 计算RSRS打分序列
            print("  📊 计算RSRS打分序列...")
            rsrs_result = rsrs_scorer.calculate_rsrs_score(df['high'], df['low'])
            rsrs_scores_dict[etf_code] = rsrs_result['rsrs_scores']
            valid_rsrs = rsrs_result['rsrs_scores'].notna().sum()
            print(f"    ✅ RSRS打分完成: {valid_rsrs}/{len(rsrs_result['rsrs_scores'])} 个有效数据点")

            # 3. 生成信号序列
            print("  📊 生成信号序列...")
            signals = rsrs_scorer.generate_signals(rsrs_scores_dict[etf_code], df['close'])
            signals_dict[etf_code] = signals
            valid_signals = signals.notna().sum()
            print(f"    ✅ 信号生成完成: {valid_signals}/{len(signals)} 个有效数据点")

            # 显示最近的一些分数作为预览
            if not momentum_score_series.empty and valid_momentum > 0:
                latest_momentum = momentum_score_series.dropna().iloc[-1]
                print(f"    最新动量得分: {latest_momentum:.2f}")

            if not rsrs_result['rsrs_scores'].empty and valid_rsrs > 0:
                latest_rsrs = rsrs_result['rsrs_scores'].dropna().iloc[-1]
                print(f"    最新RSRS得分: {latest_rsrs:.4f}")

        except Exception as e:
            print(f"    ❌ 计算{etf_code}打分时出错: {e}")
            # 创建空的Series以保持数据结构一致
            momentum_scores_dict[etf_code] = pd.Series(dtype='float64')
            rsrs_scores_dict[etf_code] = pd.Series(dtype='float64')
            signals_dict[etf_code] = pd.Series(dtype='str')

    print("\n" + "=" * 60)
    print("ETF打分计算完成！")
    print("=" * 60)

    # 统计信息
    momentum_count = sum(1 for scores in momentum_scores_dict.values() if not scores.empty)
    rsrs_count = sum(1 for scores in rsrs_scores_dict.values() if not scores.empty)
    signals_count = sum(1 for signals in signals_dict.values() if not signals.empty)

    print(f"✅ 动量打分完成: {momentum_count}/{len(final_kline_dict)} 个ETF")
    print(f"✅ RSRS打分完成: {rsrs_count}/{len(final_kline_dict)} 个ETF")
    print(f"✅ 信号生成完成: {signals_count}/{len(final_kline_dict)} 个ETF")
    return momentum_scores_dict, rsrs_scores_dict, signals_dict


def main():
    """
    回测数据准备第一步：加载所有ETF数据并按trade_date对齐
    """
    print("🚀 main函数开始执行...")
    start_date = "20100101"
    end_date = datetime.now().strftime("%Y%m%d")
    skip_days = 100

    # 1. 加载所有ETF数据
    print("📊 开始加载ETF数据...")
    kline_dict, etf_info_dict = load_all_etf_data(start_date, end_date)
    print(f"📈 加载完成，共加载 {len(kline_dict)} 个ETF的数据")

    if not kline_dict:
        print("❌ 没有成功加载任何ETF数据，程序退出")
        return

    # 2. 按最晚上市日期对齐数据
    aligned_kline_dict, alignment_date = align_etf_data_by_latest_start(kline_dict, etf_info_dict)

    # 3. 分析数据一致性并补充缺失数据
    final_kline_dict, final_data_count = analyze_data_consistency(aligned_kline_dict, etf_info_dict, alignment_date)

    # 4. 计算动量和RSRS打分
    momentum_scores_dict, rsrs_scores_dict, signals_dict = calculate_etf_scores(final_kline_dict, etf_info_dict)

    # 5. 逐日进行回测
    portfolio = Portfolio(initial_cash=initial_cash, commission_rate=commission_rate)

    _first_etf = list(final_kline_dict.keys())[0]
    list_of_dates = final_kline_dict[_first_etf]['trade_date'].tolist()
    total_days = len(list_of_dates)
    backtest_start_date = list_of_dates[skip_days]
    backtest_end_date = list_of_dates[-1]

    # 缓存基准数据
    print("\n" + "=" * 60)
    print("正在缓存基准数据...")
    try:
        benchmark_info = loader.get_benchmark_info()
        print(f"使用基准指数: {benchmark_info['name']}")
        # 缓存基准数据（使用整个数据范围）
        loader.get_benchmark_daily(list_of_dates[0], list_of_dates[-1], caching=True)
        print("✅ 基准数据缓存成功")
    except Exception as e:
        print(f"⚠️ 基准数据缓存失败: {e}")

    print("\n" + "=" * 60)
    print(f"开始ETF轮动策略回测")
    print(f"初始资金: {initial_cash:,}元")
    print(f"最大持仓: {top_k}个ETF")
    print(f"回测日期范围: {backtest_start_date} - {backtest_end_date}")
    print(f"交易手续费: {commission_rate*10000:.1f}bp")
    print("=" * 60)

    for i in range(skip_days, total_days):
        current_date = list_of_dates[i]

        # 第一步：执行当日挂单（基于昨日信号标记的买卖操作）
        current_day_klines = {}
        for etf_code in final_kline_dict.keys():
            etf_data = final_kline_dict[etf_code]
            if i < len(etf_data):
                current_day_klines[etf_code] = etf_data.iloc[[i]]  # 单日数据

        if current_day_klines:
            portfolio.update_market_status(current_day_klines, current_date)

        # 第二步：检查当日信号，为明日操作做标记
        performance_list = []
        daily_signals = {}

        for etf in etf_pool_manager.pool:
            etf_code = etf['etf_code']
            momentum_score = momentum_scores_dict[etf_code].iloc[i]
            rsrs_score = rsrs_scores_dict[etf_code].iloc[i]
            signal = signals_dict[etf_code].iloc[i]

            daily_signals[etf_code] = signal

            if momentum_score >= momentum_threshold:
                performance = {
                    'etf_code': etf_code,
                    'etf_name': etf['etf_name'],
                    'momentum_score': momentum_score,
                    'rsrs_score': rsrs_score,
                    'signal': signal
                }
                performance_list.append(performance)

        # 第三步：按动量排序，处理买入信号
        if len(performance_list):
            performance_list.sort(key=lambda x: x['momentum_score'], reverse=True)

            # 取前top_k个BUY信号的ETF
            buy_candidates = [p for p in performance_list[:top_k] if p['signal'] == 'BUY']

            # 计算每个ETF的买入金额
            max_etf_count = len(etf_pool_manager.pool)
            buy_amount_per_etf = portfolio.equity / max_etf_count

            for candidate in buy_candidates:
                etf_code = candidate['etf_code']
                etf_data = final_kline_dict[etf_code]

                # 预估明日开盘价（使用今日close价作为参考）
                if i < len(etf_data) - 1:  # 确保有明日数据
                    estimated_open = etf_data.iloc[i]['close']  # 简化处理，实际应该用明日open
                    quantity = int(buy_amount_per_etf / estimated_open / 100) * 100  # 按100股整数倍

                    if quantity > 0:
                        portfolio.open_positions(etf_code, quantity, current_date)

        # 第四步：检查持仓ETF的卖出信号
        portfolio.update_position_status(daily_signals, current_date)

        # 收集当日数据用于可视化
        portfolio.performance_dates.append(current_date)
        portfolio.daily_cash.append(portfolio.available_cash)
        portfolio.daily_equity.append(portfolio.equity)

        # 记录持仓快照（深拷贝避免后续修改影响）
        daily_positions_snapshot = {}
        for etf_code, position in portfolio.positions.items():
            daily_positions_snapshot[etf_code] = position.copy()
        portfolio.daily_positions.append(daily_positions_snapshot)

        # 第五步：显示当日状态（可选）
        if i % 60 == 0:  # 每60天显示一次状态
            print(f"{current_date}: 现金 {portfolio.available_cash:,.0f}元, "
                  f"持仓 {len(portfolio.positions)}个ETF, "
                  f"总资产 {portfolio.equity:,.0f}元")

    # 回测结束，生成可视化报告
    print("\n" + "=" * 60)
    print("正在生成可视化报告...")

    # 6. 获取交易数据（需要在try块之前定义，避免异常时变量未定义）
    equity_series = portfolio.get_equity_series()
    trades_for_analysis = portfolio.get_trades_for_analysis()

    try:
        # 7. 从缓存加载benchmark数据
        benchmark_data = {}
        if portfolio.performance_dates:
            # portfolio.performance_dates包含YYYYMMDD格式的字符串日期
            start_date = portfolio.performance_dates[0]  # 已经是YYYYMMDD格式
            end_date = portfolio.performance_dates[-1]   # 已经是YYYYMMDD格式
            try:
                # 从缓存加载benchmark数据
                benchmark_df = loader.load_benchmark_daily(start_date, end_date)
                if not benchmark_df.empty:
                    # 将benchmark数据转换为字典，键为datetime对象
                    for _, row in benchmark_df.iterrows():
                        # 将YYYYMMDD字符串转换为datetime
                        trade_date = pd.to_datetime(row['trade_date'], format='%Y%m%d')
                        benchmark_data[trade_date] = row['close']
            except Exception as e:
                print(f"⚠️ 加载benchmark数据失败: {e}")

        # 10. 生成可视化报告

        # 基础统计
        final_equity = portfolio.equity
        total_return = final_equity - portfolio.initial_cash
        total_return_rate = (final_equity / portfolio.initial_cash - 1) * 100

        # 创建dashboard实例以计算性能指标
        dashboard = BacktestDashboard(theme="light")
        performance_metrics = dashboard.calculate_performance_metrics(equity_series)

        backtest_result = {
            'total_return': performance_metrics['total_return'],
            'annual_return': performance_metrics['annual_return'],
            'sharpe_ratio': performance_metrics['sharpe_ratio'],
            'max_drawdown': performance_metrics['max_drawdown'],
            'win_rate': performance_metrics['win_rate'],
            'profit_loss_ratio': performance_metrics['profit_loss_ratio'],
            'total_trades': len(trades_for_analysis)
        }

        # 9. 生成完整报告
        benchmark_series = None
        if benchmark_data:
            # benchmark_data的键已经是datetime对象
            benchmark_series = pd.Series(
                list(benchmark_data.values()),
                index=list(benchmark_data.keys())
            )
            # 排序以确保顺序正确
            benchmark_series = benchmark_series.sort_index()
            
            # 归一化处理：将基准调整到与策略相同的起始点
            if not equity_series.empty and not benchmark_series.empty:
                # 对齐到相同的日期范围
                common_dates = equity_series.index.intersection(benchmark_series.index)
                if len(common_dates) > 0:
                    equity_aligned = equity_series.loc[common_dates]
                    benchmark_aligned = benchmark_series.loc[common_dates]
                    # 基准初始值设为策略初始值
                    benchmark_aligned = benchmark_aligned * (equity_aligned.iloc[0] / benchmark_aligned.iloc[0])
                    benchmark_series = benchmark_aligned

        print(f"📈 计算高级性能指标...")
        
        # 8. 计算详细的性能指标
        performance_metrics_obj = PerformanceMetrics(
            equity_series, 
            benchmark_series, 
            risk_free_rate=0.03
        )
        performance_metrics_dict = performance_metrics_obj.get_all_metrics()
        
        print(f"   ✅ 性能指标计算完成")
        print(f"      CAGR: {performance_metrics_dict['CAGR']*100:.2f}%")
        print(f"      Sharpe Ratio: {performance_metrics_dict['Sharpe_Ratio']:.4f}")
        print(f"      Max Drawdown: {performance_metrics_dict['Max_Drawdown']*100:.2f}%")
        
        # 9. 计算交易统计
        print(f"📊 计算交易统计...")
        trade_analyzer = TradeAnalyzer(trades_for_analysis)
        trade_stats_dict = trade_analyzer.get_all_stats()
        
        print(f"   ✅ 交易统计完成")
        print(f"      总交易对: {int(trade_stats_dict['Total_Trades'])}")
        print(f"      胜率: {trade_stats_dict['Win_Rate']*100:.2f}%")
        print(f"      利润因子: {trade_stats_dict['Profit_Factor']:.4f}")

        print(f"📈 生成可视化报告...")
        fig = dashboard.create_complete_dashboard(
            backtest_result=backtest_result,
            trades=trades_for_analysis,
            equity_curve=equity_series,
            benchmark_curve=benchmark_series,
            positions_by_day=portfolio.get_daily_positions(),
            risk_free_rate=0.03,
            performance_metrics=performance_metrics_dict,
            trade_stats=trade_stats_dict
        )

        # 10. 显示报告
        print("\n" + "=" * 60)
        print("ETF轮动策略回测完成！")
        print("=" * 60)

        # 基础统计
        print(f"📊 基础统计:")
        print(f"   初始资金: {portfolio.initial_cash:,.0f}元")
        print(f"   最终总资产: {final_equity:,.0f}元")
        print(f"   总收益: {total_return:,.0f}元")
        print(f"   总收益率: {total_return_rate:.2f}%")
        print(f"   交易次数: {len(trades_for_analysis)}次")

        # 可视化报告 - 生成完整的单页面报告
        print("\n📊 生成完整分析报告（单页面）...")
        
        try:
            # 生成包含所有分析的单页面HTML报告
            report_path = dashboard.create_complete_analysis_page(
                backtest_result=backtest_result,
                trades=trades_for_analysis,
                equity_curve=equity_series,
                benchmark_curve=benchmark_series,
                positions_by_day=portfolio.get_daily_positions(),
                risk_free_rate=0.03,
                performance_metrics=performance_metrics_dict,
                trade_stats=trade_stats_dict,
                output_file='sector_etf_rotation_strategy/backtest_complete_report.html'
            )
            
            print("\n✅ 完整分析报告已生成，包含以下内容：")
            print("   1. 主仪表盘（净值曲线、回撤、热力图、交易分析等）")
            print("   2. 详细指标总览表（30+专业指标）")
            print("   3. 滚动指标时间序列（12月年化收益、波动率、Sharpe）")
            print("   4. 收益分布分析（直方图、KDE、QQ图、CDF）")
            print("   5. 交易PnL分析（单笔分布、PnL vs 持仓天数、ETF贡献）")
            print("   6. 月份与周几表现热力图")
            print("   7. 风险分解表（Beta、Alpha、R²、信息比率、VaR/ES）")
            
            # 自动在浏览器中打开报告
            import webbrowser
            webbrowser.open('file://' + report_path)
            print(f"\n🌐 报告已在浏览器中打开")
            print(f"   如未自动打开，请访问: file://{report_path}")
            
        except Exception as e:
            print(f"⚠️ 生成完整分析报告出错: {e}")
            import traceback
            traceback.print_exc()

    except Exception as e:
        print(f"❌ 生成可视化报告失败: {e}")

    # 手续费统计
    total_commission = sum(t['commission'] for t in trades_for_analysis)
    print(f"   总手续费: {total_commission:,.2f}元")

    if len(trades_for_analysis) > 0:
        avg_commission = total_commission / len(trades_for_analysis)
        print(f"   平均手续费: {avg_commission:.2f}元/次")

    # 持仓统计
    final_positions = portfolio.current_positions
    print(f"\n💼 持仓统计:")
    print(f"   最终持仓ETF数量: {len(final_positions)}个")

    if final_positions:
        print("   持仓明细:")
        for etf_code, position in final_positions.items():
            # 查找ETF名称
            etf_name = "未知ETF"
            for etf in etf_pool_manager.pool:
                if etf['etf_code'] == etf_code:
                    etf_name = etf['etf_name']
                    break
            print(f"     {etf_name}({etf_code}): {position['quantity']}股, "
                  f"成本价 {position['avg_price']:.3f}元")

    # 现金统计
    print(f"\n💰 资金统计:")
    print(f"   可用现金: {portfolio.available_cash:,.0f}元")
    print(f"   现金占比: {(portfolio.available_cash / final_equity * 100):.1f}%")

    # 成功率统计（如果可以计算）
    buy_trades = [t for t in trades_for_analysis if t['action'] == 'BUY']
    sell_trades = [t for t in trades_for_analysis if t['action'] == 'SELL']
    if len(sell_trades) > 0:
        print(f"\n📊 胜亏统计:")
        # 这里需要更复杂的逻辑来匹配买卖对计算盈亏
        # 暂时显示交易次数
        print("   注: 需要实现买卖配对逻辑来计算胜率")

    print("=" * 60)
    print("回测完成！可进一步优化买卖配对和胜率计算逻辑。")
    print("=" * 60)


def _display_performance(performance_list: list, date: str):
    # ANSI 颜色代码
    COLORS = {
        'green': '\033[92m',    # 亮绿色
        'red': '\033[91m',      # 亮红色
        'yellow': '\033[93m',   # 亮黄色
        'reset': '\033[0m'      # 重置颜色
    }

    def color_text(text: str, color: str) -> str:
        """为文本添加颜色"""
        if color in COLORS:
            return f"{COLORS[color]}{text}{COLORS['reset']}"
        return text

    def display_width(s: str) -> int:
        """计算字符串的显示宽度，中文字符按2个宽度计算，ANSI代码不计入宽度"""
        # 移除ANSI颜色代码后再计算宽度
        import re
        ansi_escape = re.compile(r'\x1b\[[0-9;]*m')
        clean_s = ansi_escape.sub('', s)
        return sum(2 if '\u4e00' <= c <= '\u9fff' else 1 for c in clean_s)

    def pad_display_width(s: str, target_width: int, align: str = 'left') -> str:
        """按照显示宽度进行填充，考虑中文字符"""
        current_width = display_width(s)
        if current_width >= target_width:
            return s

        pad_length = target_width - current_width
        if align == 'left':
            return s + ' ' * pad_length
        elif align == 'right':
            return ' ' * pad_length + s
        elif align == 'center':
            left_pad = pad_length // 2
            right_pad = pad_length - left_pad
            return ' ' * left_pad + s + ' ' * right_pad
        else:
            return s + ' ' * pad_length

    date_dt = datetime.strptime(date, "%Y%m%d")
    print(f"\n{date_dt.strftime('%Y-%m-%d')} 得分预览：")

    # 调整各列的目标显示宽度
    name_width = 26  # ETF名称列目标显示宽度
    momentum_width = 10  # 动量得分列目标显示宽度
    rsrs_width = 10  # RSRS得分列目标显示宽度
    signal_width = 6  # 信号列目标显示宽度
    trend_width = 18  # 趋势分析列目标显示宽度

    # 构建表头和分隔线
    header_parts = [
        pad_display_width('ETF名称', name_width, 'center'),
        pad_display_width('动量得分', momentum_width, 'center'),
        pad_display_width('RSRS得分', rsrs_width, 'center'),
        pad_display_width('信号', signal_width, 'center'),
        pad_display_width('趋势分析', trend_width, 'center')
    ]
    header = "| " + " | ".join(header_parts) + " |"

    # 构建分隔线
    divider_parts = [
        '-' * (name_width + 2),
        '-' * (momentum_width + 2),
        '-' * (rsrs_width + 2),
        '-' * (signal_width + 2),
        '-' * (trend_width + 2)
    ]
    divider = "+" + "+".join(divider_parts) + "+"

    print(header)
    print(divider)

    for perf in performance_list:
        name = f"{perf['etf_name']}({perf['etf_code']})"
        ms = perf['momentum_score']
        rs = perf['rsrs_score']
        signal = perf.get('signal', '')

        # 信号颜色处理
        if signal == "BUY":
            colored_signal = color_text(signal, 'green')
        elif signal == "SELL":
            colored_signal = color_text(signal, 'red')
        else:  # KEEP
            colored_signal = signal

        # 动量得分颜色处理（超过全局阈值时黄色）
        ms_text = f"{ms:8.2f}"
        if ms >= momentum_threshold:
            colored_ms = color_text(ms_text, 'yellow')
        else:
            colored_ms = ms_text

        # RSRS得分颜色处理
        rs_text = f"{rs:8.4f}"
        if rs >= rsrs_scorer.threshold:
            colored_rs = color_text(rs_text, 'green')
        elif rs <= -rsrs_scorer.threshold:
            colored_rs = color_text(rs_text, 'red')
        else:
            colored_rs = rs_text

        # 分析趋势
        if ms >= 40:
            trend = "动量最强"
        elif ms >= 20:
            trend = "动量强劲"
        elif ms >= 8:
            trend = "动量一般"
        elif ms <= -25:
            trend = "动量很弱"
        elif ms <= -8:
            trend = "动量偏弱"
        else:
            trend = "动量一般"

        if rs <= -0.1:
            trend += ",RSRS看跌"
        elif rs >= 1.5:
            trend += ",RSRS极强"

        # 构建数据行，考虑中文字符宽度
        row_parts = [
            pad_display_width(name, name_width, 'left'),
            pad_display_width(colored_ms, momentum_width, 'right'),
            pad_display_width(colored_rs, rsrs_width, 'right'),
            pad_display_width(colored_signal, signal_width, 'center'),
            pad_display_width(trend, trend_width, 'left')
        ]
        row = "| " + " | ".join(row_parts) + " |"
        print(row)


if __name__ == "__main__":
    main()

            
