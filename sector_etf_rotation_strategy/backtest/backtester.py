"""
回测引擎模块

封装完整的回测流程，包括数据准备、打分计算、交易执行和报告生成
"""

import os
import pandas as pd
from datetime import datetime
from typing import Dict, Optional
import webbrowser

from backtest.portfolio import Portfolio
from backtest.data_preparation import DataPreparation
from backtest.scoring import ScoringEngine
from visualization.backtest_dashboard import BacktestDashboard
from analytics.metrics import PerformanceMetrics
from analytics.trades import TradeAnalyzer


class Backtester:
    """回测引擎类，协调所有回测流程"""

    def __init__(
        self,
        loader,
        etf_pool_manager,
        momentum_scorer,
        rsrs_scorer,
        params: Optional[Dict] = None
    ):
        """
        初始化回测引擎

        Args:
            loader: TushareLoader 实例
            etf_pool_manager: EtfPoolManager 实例
            momentum_scorer: MomentumScorer 实例
            rsrs_scorer: RsrsScorer 实例
            params: 回测参数字典
        """
        self.loader = loader
        self.etf_pool_manager = etf_pool_manager
        self.momentum_scorer = momentum_scorer
        self.rsrs_scorer = rsrs_scorer

        # 初始化各个组件
        self.data_preparation = DataPreparation(loader, etf_pool_manager)
        self.scoring_engine = ScoringEngine(momentum_scorer, rsrs_scorer)

        # 回测参数
        self.params = params or {}
        self.initial_cash = self.params.get('initial_cash', 100000)
        self.commission_rate = self.params.get('commission_rate', 0.0005)
        self.top_k = self.params.get('top_k', 2)
        self.momentum_threshold = self.params.get('momentum_threshold', 20)
        self.skip_days = self.params.get('skip_days', 100)

        # 初始化投资组合
        self.portfolio = Portfolio(
            initial_cash=self.initial_cash,
            commission_rate=self.commission_rate
        )

        # 数据存储
        self.final_kline_dict = None
        self.etf_info_dict = None
        self.momentum_scores_dict = None
        self.rsrs_scores_dict = None
        self.signals_dict = None
        self.list_of_dates = None

    def prepare_data(self, start_date: str, end_date: str):
        """
        准备回测数据

        Args:
            start_date: 开始日期 (YYYYMMDD)
            end_date: 结束日期 (YYYYMMDD)
        """
        print("📊 开始准备回测数据...")
        
        # 执行完整的数据准备流程
        self.final_kline_dict, self.etf_info_dict, final_data_count = \
            self.data_preparation.prepare_all_data(start_date, end_date)

        # 获取交易日期列表
        first_etf = list(self.final_kline_dict.keys())[0]
        self.list_of_dates = self.final_kline_dict[first_etf]['trade_date'].tolist()

        print(f"📈 数据准备完成，共 {final_data_count} 个交易日")

    def calculate_scores(self):
        """计算所有ETF的动量和RSRS打分"""
        if self.final_kline_dict is None:
            raise ValueError("请先调用 prepare_data() 准备数据")

        print("📈 开始计算打分...")
        
        self.momentum_scores_dict, self.rsrs_scores_dict, self.signals_dict = \
            self.scoring_engine.calculate_etf_scores(self.final_kline_dict, self.etf_info_dict)

        print("✅ 打分计算完成")

    def _cache_benchmark_data(self):
        """缓存基准数据"""
        print("\n" + "=" * 60)
        print("正在缓存基准数据...")
        try:
            benchmark_info = self.loader.get_benchmark_info()
            print(f"使用基准指数: {benchmark_info['name']}")
            # 缓存基准数据（使用整个数据范围）
            self.loader.get_benchmark_daily(
                self.list_of_dates[0], 
                self.list_of_dates[-1], 
                caching=True
            )
            print("✅ 基准数据缓存成功")
        except Exception as e:
            print(f"⚠️ 基准数据缓存失败: {e}")

    def run(self):
        """执行回测主循环"""
        if self.momentum_scores_dict is None or self.rsrs_scores_dict is None:
            raise ValueError("请先调用 calculate_scores() 计算打分")

        # 缓存基准数据
        self._cache_benchmark_data()

        total_days = len(self.list_of_dates)
        backtest_start_date = self.list_of_dates[self.skip_days]
        backtest_end_date = self.list_of_dates[-1]

        print("\n" + "=" * 60)
        print(f"开始ETF轮动策略回测")
        print(f"初始资金: {self.initial_cash:,}元")
        print(f"最大持仓: {self.top_k}个ETF")
        print(f"回测日期范围: {backtest_start_date} - {backtest_end_date}")
        print(f"交易手续费: {self.commission_rate*10000:.1f}bp")
        print("=" * 60)

        for i in range(self.skip_days, total_days):
            current_date = self.list_of_dates[i]

            # 第一步：执行当日挂单（基于昨日信号标记的买卖操作）
            current_day_klines = {}
            for etf_code in self.final_kline_dict.keys():
                etf_data = self.final_kline_dict[etf_code]
                if i < len(etf_data):
                    current_day_klines[etf_code] = etf_data.iloc[[i]]  # 单日数据

            if current_day_klines:
                self.portfolio.update_market_status(current_day_klines, current_date)

            # 第二步：检查当日信号，为明日操作做标记
            performance_list = []
            daily_signals = {}

            for etf in self.etf_pool_manager.pool:
                etf_code = etf['etf_code']
                momentum_score = self.momentum_scores_dict[etf_code].iloc[i]
                rsrs_score = self.rsrs_scores_dict[etf_code].iloc[i]
                signal = self.signals_dict[etf_code].iloc[i]

                daily_signals[etf_code] = signal

                if momentum_score >= self.momentum_threshold:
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
                buy_candidates = [p for p in performance_list[:self.top_k] if p['signal'] == 'BUY']

                # 计算每个ETF的买入金额
                max_etf_count = len(self.etf_pool_manager.pool)
                buy_amount_per_etf = self.portfolio.equity / max_etf_count

                for candidate in buy_candidates:
                    etf_code = candidate['etf_code']
                    etf_data = self.final_kline_dict[etf_code]

                    # 预估明日开盘价（使用今日close价作为参考）
                    if i < len(etf_data) - 1:  # 确保有明日数据
                        estimated_open = etf_data.iloc[i]['close']
                        quantity = int(buy_amount_per_etf / estimated_open / 100) * 100  # 按100股整数倍

                        if quantity > 0:
                            self.portfolio.open_positions(etf_code, quantity, current_date)

            # 第四步：检查持仓ETF的卖出信号
            self.portfolio.update_position_status(daily_signals, current_date)

            # 收集当日数据用于可视化
            self.portfolio.performance_dates.append(current_date)
            self.portfolio.daily_cash.append(self.portfolio.available_cash)
            self.portfolio.daily_equity.append(self.portfolio.equity)

            # 记录持仓快照（深拷贝避免后续修改影响）
            daily_positions_snapshot = {}
            for etf_code, position in self.portfolio.positions.items():
                daily_positions_snapshot[etf_code] = position.copy()
            self.portfolio.daily_positions.append(daily_positions_snapshot)

            # 第五步：显示当日状态（可选）
            if i % 60 == 0:  # 每60天显示一次状态
                print(f"{current_date}: 现金 {self.portfolio.available_cash:,.0f}元, "
                      f"持仓 {len(self.portfolio.positions)}个ETF, "
                      f"总资产 {self.portfolio.equity:,.0f}元")

        print("\n✅ 回测执行完成")

    def generate_report(self, output_file: str = 'sector_etf_rotation_strategy/backtest_complete_report.html'):
        """
        生成可视化报告

        Args:
            output_file: 报告输出文件路径
        """
        print("\n" + "=" * 60)
        print("正在生成可视化报告...")

        # 获取交易数据
        equity_series = self.portfolio.get_equity_series()
        trades_for_analysis = self.portfolio.get_trades_for_analysis()

        try:
            # 从缓存加载benchmark数据
            benchmark_data = {}
            if self.portfolio.performance_dates:
                start_date = self.portfolio.performance_dates[0]
                end_date = self.portfolio.performance_dates[-1]
                try:
                    benchmark_df = self.loader.load_benchmark_daily(start_date, end_date)
                    if not benchmark_df.empty:
                        for _, row in benchmark_df.iterrows():
                            trade_date = pd.to_datetime(row['trade_date'], format='%Y%m%d')
                            benchmark_data[trade_date] = row['close']
                except Exception as e:
                    print(f"⚠️ 加载benchmark数据失败: {e}")

            # 创建dashboard实例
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

            # 生成基准序列
            benchmark_series = None
            if benchmark_data:
                benchmark_series = pd.Series(
                    list(benchmark_data.values()),
                    index=list(benchmark_data.keys())
                )
                benchmark_series = benchmark_series.sort_index()
                
                # 归一化处理
                if not equity_series.empty and not benchmark_series.empty:
                    common_dates = equity_series.index.intersection(benchmark_series.index)
                    if len(common_dates) > 0:
                        equity_aligned = equity_series.loc[common_dates]
                        benchmark_aligned = benchmark_series.loc[common_dates]
                        benchmark_aligned = benchmark_aligned * (equity_aligned.iloc[0] / benchmark_aligned.iloc[0])
                        benchmark_series = benchmark_aligned

            print(f"📈 计算高级性能指标...")
            
            # 计算详细的性能指标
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
            
            # 计算交易统计
            print(f"📊 计算交易统计...")
            trade_analyzer = TradeAnalyzer(trades_for_analysis)
            trade_stats_dict = trade_analyzer.get_all_stats()
            
            print(f"   ✅ 交易统计完成")
            print(f"      总交易对: {int(trade_stats_dict['Total_Trades'])}")
            print(f"      胜率: {trade_stats_dict['Win_Rate']*100:.2f}%")
            print(f"      利润因子: {trade_stats_dict['Profit_Factor']:.4f}")

            # 生成完整的单页面报告
            print("\n📊 生成完整分析报告（单页面）...")
            
            report_path = dashboard.create_complete_analysis_page(
                backtest_result=backtest_result,
                trades=trades_for_analysis,
                equity_curve=equity_series,
                benchmark_curve=benchmark_series,
                positions_by_day=self.portfolio.get_daily_positions(),
                risk_free_rate=0.03,
                performance_metrics=performance_metrics_dict,
                trade_stats=trade_stats_dict,
                output_file=output_file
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
            webbrowser.open('file://' + report_path)
            print(f"\n🌐 报告已在浏览器中打开")
            print(f"   如未自动打开，请访问: file://{report_path}")
            
        except Exception as e:
            print(f"❌ 生成可视化报告失败: {e}")
            import traceback
            traceback.print_exc()

    def print_summary(self):
        """打印回测总结"""
        print("\n" + "=" * 60)
        print("ETF轮动策略回测完成！")
        print("=" * 60)

        trades_for_analysis = self.portfolio.get_trades_for_analysis()
        final_equity = self.portfolio.equity
        total_return = final_equity - self.portfolio.initial_cash
        total_return_rate = (final_equity / self.portfolio.initial_cash - 1) * 100

        # 基础统计
        print(f"📊 基础统计:")
        print(f"   初始资金: {self.portfolio.initial_cash:,.0f}元")
        print(f"   最终总资产: {final_equity:,.0f}元")
        print(f"   总收益: {total_return:,.0f}元")
        print(f"   总收益率: {total_return_rate:.2f}%")
        print(f"   交易次数: {len(trades_for_analysis)}次")

        # 手续费统计
        total_commission = sum(t['commission'] for t in trades_for_analysis)
        print(f"   总手续费: {total_commission:,.2f}元")

        if len(trades_for_analysis) > 0:
            avg_commission = total_commission / len(trades_for_analysis)
            print(f"   平均手续费: {avg_commission:.2f}元/次")

        # 持仓统计
        final_positions = self.portfolio.current_positions
        print(f"\n💼 持仓统计:")
        print(f"   最终持仓ETF数量: {len(final_positions)}个")

        if final_positions:
            print("   持仓明细:")
            for etf_code, position in final_positions.items():
                # 查找ETF名称
                etf_name = "未知ETF"
                for etf in self.etf_pool_manager.pool:
                    if etf['etf_code'] == etf_code:
                        etf_name = etf['etf_name']
                        break
                print(f"     {etf_name}({etf_code}): {position['quantity']}股, "
                      f"成本价 {position['avg_price']:.3f}元")

        # 现金统计
        print(f"\n💰 资金统计:")
        print(f"   可用现金: {self.portfolio.available_cash:,.0f}元")
        print(f"   现金占比: {(self.portfolio.available_cash / final_equity * 100):.1f}%")

        print("=" * 60)

