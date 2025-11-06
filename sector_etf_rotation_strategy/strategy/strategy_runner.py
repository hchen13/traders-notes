"""
策略执行引擎

协调各模块执行完整的ETF轮动策略流程
"""

import pandas as pd
import numpy as np
from typing import Dict, Optional, List
from datetime import datetime, timedelta

from .portfolio_strategy import PortfolioStrategy


class StrategyRunner:
    """
    策略执行引擎
    
    核心功能：
    - 每日策略执行流程
    - 数据获取与预处理
    - 动量打分与择时判断
    - 持仓决策与信号生成
    - 结果记录与输出
    
    使用示例：
        >>> from sector_etf_rotation_strategy.core import MomentumScorer, RsrsScorer, EtfPoolManager
        >>> from sector_etf_rotation_strategy.data import TushareLoader
        >>> 
        >>> loader = TushareLoader()
        >>> pool_manager = EtfPoolManager(loader)
        >>> momentum_scorer = MomentumScorer()
        >>> rsrs_scorer = RsrsScorer()
        >>> 
        >>> runner = StrategyRunner(pool_manager, momentum_scorer, rsrs_scorer, loader)
        >>> result = runner.run_daily_strategy('20251012')
    """
    
    def __init__(
        self,
        etf_pool_manager,
        momentum_scorer,
        rsrs_scorer,
        data_loader,
        benchmark_code: str = 'IXIC',
        top_k: int = 2,
        min_cash_ratio: float = 0.15,
        max_position_ratio: float = 0.20,
        min_position_ratio: float = 0.05,
        rsrs_weight: float = 0.7,
        momentum_weight: float = 0.3,
        use_weighted_allocation: bool = True
    ):
        """
        初始化策略执行引擎
        
        Args:
            etf_pool_manager: ETF池管理器实例
            momentum_scorer: 动量打分器实例
            rsrs_scorer: RSRS择时器实例
            data_loader: 数据加载器实例
            benchmark_code: 基准指数代码（默认纳斯达克综合指数）
            top_k: 选择前k个ETF作为候选
            min_cash_ratio: 最小现金比例
            max_position_ratio: 单个ETF最大仓位比例
            min_position_ratio: 单个ETF最小仓位比例
            rsrs_weight: RSRS权重占比
            momentum_weight: 动量权重占比
            use_weighted_allocation: 是否使用加权分配
        """
        self.pool_manager = etf_pool_manager
        self.momentum_scorer = momentum_scorer
        self.rsrs_scorer = rsrs_scorer
        self.loader = data_loader
        self.benchmark_code = benchmark_code
        
        # 设置benchmark
        self.loader.set_benchmark(benchmark_code)
        
        # 数据缓存
        self._etf_data_cache = {}
        self._benchmark_data_cache = None
        
        # 初始化投资组合策略
        self.portfolio_strategy = PortfolioStrategy(
            top_k=top_k,
            min_cash_ratio=min_cash_ratio,
            max_position_ratio=max_position_ratio,
            min_position_ratio=min_position_ratio,
            rsrs_weight=rsrs_weight,
            momentum_weight=momentum_weight,
            use_weighted_allocation=use_weighted_allocation
        )
    
    def run_daily_strategy(
        self,
        date: str,
        lookback_days: int = 650
    ) -> Dict:
        """
        执行单日策略

        流程：
        1. 获取ETF池中所有ETF的历史数据
        2. 过滤数据不足的ETF（<25天）
        3. 计算所有ETF的动量得分
        4. 选出得分最高的ETF
        5. 计算RSRS择时信号
        6. 根据信号决策并生成结果

        Args:
            date: 交易日期 (YYYYMMDD格式)
            lookback_days: 回溯天数（获取历史数据用于计算指标）

        Returns:
            Dict: {
                'date': str,                    # 交易日期
                'signal': str,                  # BUY/SELL/KEEP
                'selected_etf': str,            # 选中的ETF代码（BUY时）
                'selected_etf_name': str,       # 选中的ETF名称
                'momentum_scores': Dict[str, float],  # 所有ETF的动量得分
                'rsrs_score': float,            # RSRS得分
                'valid_etf_count': int,         # 有效ETF数量
                'benchmark_close': float,       # 基准收盘价
            }
        """
        # 计算开始日期（向前回溯lookback_days天）
        date_obj = datetime.strptime(date, '%Y%m%d')
        start_date = (date_obj - timedelta(days=lookback_days)).strftime('%Y%m%d')

        # 1. 获取所有ETF的数据
        etf_codes = self.pool_manager.get_etf_codes()
        etf_names = self.pool_manager.get_etf_names()
        etf_data_dict = {}

        for code in etf_codes:
            try:
                df = self.loader.get_etf_daily(code, start_date, date)
                if df is not None and not df.empty:
                    etf_data_dict[code] = df
            except Exception as e:
                # 数据获取失败，跳过该ETF
                continue

        if not etf_data_dict:
            raise ValueError(f"未能获取任何ETF数据（日期: {date}）")

        # 获取基准指数数据
        benchmark_df = self.loader.get_benchmark_daily(start_date, date)

        # 使用纯计算方法进行策略计算
        return self._calculate_strategy_signals(
            date=date,
            etf_data_dict=etf_data_dict,
            etf_names=etf_names,
            benchmark_df=benchmark_df
        )

    def _calculate_strategy_signals(
        self,
        date: str,
        etf_data_dict: Dict[str, pd.DataFrame],
        etf_names: Dict[str, str],
        benchmark_df: pd.DataFrame
    ) -> Dict:
        """
        纯计算方法：基于预加载的数据计算策略信号

        这个方法分离了数据获取和策略计算逻辑，可以用于回测和实盘交易

        Args:
            date: 交易日期 (YYYYMMDD格式)
            etf_data_dict: 预加载的ETF数据字典 {code: DataFrame}
            etf_names: ETF名称字典 {code: name}
            benchmark_df: 基准指数数据

        Returns:
            Dict: 策略计算结果
        """
        # 2. 计算所有ETF的动量得分（自动过滤数据不足的ETF）
        price_dict = {
            code: df['close'] for code, df in etf_data_dict.items()
        }
        momentum_scores = self.momentum_scorer.calculate_all_scores(price_dict)

        if not momentum_scores:
            raise ValueError(f"没有足够数据的ETF可以计算动量得分（日期: {date}）")

        # 3. 计算所有ETF的RSRS得分和信号
        all_rsrs_scores = {}
        all_signals = {}
        
        for etf_code, etf_df in etf_data_dict.items():
            if etf_code in momentum_scores:  # 只对有足够数据的ETF计算
                try:
                    # 计算RSRS得分
                    rsrs_result = self.rsrs_scorer.calculate_rsrs_score(
                        high_prices=etf_df['high'],
                        low_prices=etf_df['low']
                    )
                    rsrs_scores = rsrs_result['rsrs_scores']
                    all_rsrs_scores[etf_code] = rsrs_scores.iloc[-1] if not rsrs_scores.empty else np.nan

                    # 生成信号
                    signals = self.rsrs_scorer.generate_signals(
                        rsrs_scores=rsrs_scores,
                        close_prices=etf_df['close']
                    )
                    all_signals[etf_code] = signals.iloc[-1] if not signals.empty else "KEEP"
                except Exception as e:
                    # 如果计算失败，使用默认值
                    all_rsrs_scores[etf_code] = np.nan
                    all_signals[etf_code] = "KEEP"

        # 4. 使用统一策略逻辑选择top-k ETF
        performance_list = self.portfolio_strategy.generate_signals_with_top_k(
            momentum_scores, all_rsrs_scores, all_signals
        )
        
        # 选择top-k ETF作为候选
        buy_candidates = self.portfolio_strategy.select_top_k_etfs(performance_list)
        
        # 5. 确定最终信号
        if buy_candidates:
            # 有BUY信号的ETF，选择综合得分最高的
            best_candidate = max(buy_candidates, key=lambda x: 
                x['momentum_score'] * self.portfolio_strategy.momentum_weight + 
                x['rsrs_score'] * self.portfolio_strategy.rsrs_weight)
            
            signal = "BUY"
            selected_etf = best_candidate['etf_code']
            selected_etf_name = etf_names.get(selected_etf, selected_etf)
            current_rsrs_score = best_candidate['rsrs_score']
        elif any(sig == "SELL" for sig in all_signals.values()):
            # 有SELL信号
            signal = "SELL"
            selected_etf = None
            selected_etf_name = None
            # 使用第一个SELL信号的ETF的RSRS得分
            sell_etf = next(etf for etf, sig in all_signals.items() if sig == "SELL")
            current_rsrs_score = all_rsrs_scores.get(sell_etf, np.nan)
        else:
            # 其他情况
            signal = "KEEP"
            selected_etf = None
            selected_etf_name = None
            current_rsrs_score = np.nan

        # 5. 组装结果
        result = {
            'date': date,
            'signal': signal,
            'selected_etf': selected_etf if signal == 'BUY' else None,
            'selected_etf_name': selected_etf_name if signal == 'BUY' else None,
            'momentum_scores': momentum_scores,
            'rsrs_score': current_rsrs_score,
            'valid_etf_count': len(momentum_scores),
            'benchmark_close': benchmark_df['close'].iloc[-1] if not benchmark_df.empty else np.nan,
            'buy_candidates': buy_candidates,  # 添加候选ETF信息
            'rsrs_scores_dict': all_rsrs_scores,  # 添加所有ETF的RSRS得分
            'signals_dict': all_signals  # 添加所有ETF的信号
        }

        return result

    def run_multi_day_strategy_optimized(
        self,
        etf_data_dict: Dict[str, pd.DataFrame],
        benchmark_df: pd.DataFrame,
        trading_dates: List[str],
        verbose: bool = False
    ) -> pd.DataFrame:
        """
        优化的多日策略执行（基于预加载数据）

        这个方法解决了一次性加载数据、滑动切片计算的问题

        Args:
            etf_data_dict: 预加载的完整ETF数据字典 {code: DataFrame}
            benchmark_df: 预加载的完整基准数据
            trading_dates: 交易日期列表
            verbose: 是否打印详细信息

        Returns:
            pd.DataFrame: 每日策略结果
        """
        etf_names = self.pool_manager.get_etf_names()
        results = []

        for i, date in enumerate(trading_dates):
            if verbose:
                print(f"处理 {date} ({i+1}/{len(trading_dates)})...")

            try:
                # 获取截止到当前日期的数据切片
                etf_data_slice = {}
                for code, df in etf_data_dict.items():
                    # 获取从开始到当前日期的数据
                    mask = df['trade_date'] <= date
                    etf_data_slice[code] = df[mask].copy()

                # 获取基准数据切片
                benchmark_mask = benchmark_df['trade_date'] <= date
                benchmark_slice = benchmark_df[benchmark_mask].copy()

                # 使用计算方法进行策略计算
                result = self._calculate_strategy_signals(
                    date=date,
                    etf_data_dict=etf_data_slice,
                    etf_names=etf_names,
                    benchmark_df=benchmark_slice
                )
                results.append(result)

                if verbose and result['signal'] != 'KEEP':
                    print(f"  ➜ {result['signal']}: {result.get('selected_etf_name', 'N/A')}")

            except Exception as e:
                if verbose:
                    print(f"  ✗ 失败: {e}")
                continue

        # 转换为DataFrame
        df = pd.DataFrame(results)
        return df

    def generate_signal_report(self, result: Dict) -> str:
        """
        生成人类可读的信号报告
        
        Args:
            result: run_daily_strategy的返回结果
            
        Returns:
            str: 格式化的报告文本
        """
        report_lines = []
        report_lines.append("=" * 80)
        report_lines.append(f"{result['date']} 交易信号报告")
        report_lines.append("=" * 80)
        report_lines.append("")
        
        # 择时信号
        signal = result['signal']
        rsrs_score = result.get('rsrs_score', np.nan)
        
        signal_emoji = {
            'BUY': '🟢',
            'SELL': '🔴',
            'KEEP': '⚪'
        }
        
        report_lines.append(f"【择时信号】 {signal_emoji.get(signal, '')} {signal}")
        report_lines.append(f"  RSRS得分: {rsrs_score:.4f}" if not pd.isna(rsrs_score) else "  RSRS得分: N/A")
        report_lines.append("")
        
        # 推荐操作
        if signal == 'BUY':
            report_lines.append(f"【推荐操作】 买入")
            report_lines.append(f"  推荐标的: {result['selected_etf_name']} ({result['selected_etf']})")
            report_lines.append(f"  动量得分: {result['momentum_scores'][result['selected_etf']]:.2f}")
            
            # 显示候选ETF
            buy_candidates = result.get('buy_candidates', [])
            if buy_candidates:
                report_lines.append("")
                report_lines.append(f"【候选ETF】 Top {len(buy_candidates)}")
                etf_names = self.pool_manager.get_etf_names()
                for i, candidate in enumerate(buy_candidates, 1):
                    code = candidate['etf_code']
                    name = etf_names.get(code, code)
                    momentum_score = candidate['momentum_score']
                    rsrs_score = candidate['rsrs_score']
                    report_lines.append(f"  {i}. {name} ({code})")
                    report_lines.append(f"     动量得分: {momentum_score:.2f} | RSRS得分: {rsrs_score:.4f}")
        elif signal == 'SELL':
            report_lines.append(f"【推荐操作】 清仓")
            report_lines.append(f"  建议卖出所有持仓，持有现金")
        else:
            report_lines.append(f"【推荐操作】 维持现状")
            report_lines.append(f"  保持当前持仓不变")
        
        report_lines.append("")
        
        # 动量得分排名（显示前5名）
        scores = result['momentum_scores']
        sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        
        report_lines.append(f"【动量排名】 Top 5")
        etf_names = self.pool_manager.get_etf_names()
        for i, (code, score) in enumerate(sorted_scores[:5], 1):
            name = etf_names.get(code, code)
            marker = "👑" if i == 1 else f"{i}."
            report_lines.append(f"  {marker} {name} ({code}): {score:.2f}")
        
        report_lines.append("")
        
        # 统计信息
        report_lines.append(f"【统计信息】")
        report_lines.append(f"  有效ETF数量: {result['valid_etf_count']}")
        report_lines.append(f"  基准收盘价: {result.get('benchmark_close', np.nan):.2f}" 
                          if not pd.isna(result.get('benchmark_close')) else "  基准收盘价: N/A")
        
        report_lines.append("")
        report_lines.append("=" * 80)
        report_lines.append("⚠️ 风险提示: 本信号仅供参考，不构成投资建议")
        report_lines.append("=" * 80)
        
        return "\n".join(report_lines)
    
    def run_multi_day_strategy(
        self,
        start_date: str,
        end_date: str,
        verbose: bool = False
    ) -> pd.DataFrame:
        """
        执行多日策略（用于回测）
        
        Args:
            start_date: 开始日期 (YYYYMMDD)
            end_date: 结束日期 (YYYYMMDD)
            verbose: 是否打印详细信息
            
        Returns:
            pd.DataFrame: 每日策略结果
        """
        # 获取交易日历（使用基准指数的交易日）
        benchmark_df = self.loader.get_benchmark_daily(start_date, end_date)
        
        if benchmark_df is None or benchmark_df.empty:
            raise ValueError(f"未能获取基准指数数据")
        
        trading_dates = benchmark_df['trade_date'].tolist()
        
        results = []
        
        for i, date in enumerate(trading_dates):
            if verbose:
                print(f"处理 {date} ({i+1}/{len(trading_dates)})...")
            
            try:
                result = self.run_daily_strategy(date)
                results.append(result)
                
                if verbose and result['signal'] != 'KEEP':
                    print(f"  ➜ {result['signal']}: {result.get('selected_etf_name', 'N/A')}")
            
            except Exception as e:
                if verbose:
                    print(f"  ✗ 失败: {e}")
                continue
        
        # 转换为DataFrame
        df = pd.DataFrame(results)
        
        return df
    
    def get_etf_data(
        self,
        etf_code: str,
        start_date: str,
        end_date: str,
        use_cache: bool = True
    ) -> pd.DataFrame:
        """
        获取ETF数据（支持缓存）
        
        Args:
            etf_code: ETF代码
            start_date: 开始日期
            end_date: 结束日期
            use_cache: 是否使用缓存
            
        Returns:
            pd.DataFrame: ETF数据
        """
        cache_key = f"{etf_code}_{start_date}_{end_date}"
        
        if use_cache and cache_key in self._etf_data_cache:
            return self._etf_data_cache[cache_key]
        
        df = self.loader.get_etf_daily(etf_code, start_date, end_date)
        
        if use_cache:
            self._etf_data_cache[cache_key] = df
        
        return df
    
    def clear_cache(self) -> None:
        """清空数据缓存"""
        self._etf_data_cache.clear()
        self._benchmark_data_cache = None
        print("✅ 缓存已清空")


if __name__ == '__main__':
    """
    使用示例和测试
    """
    from sector_etf_rotation_strategy.core import MomentumScorer, RsrsScorer, EtfPoolManager
    from sector_etf_rotation_strategy.data import TushareLoader
    import os
    
    # 初始化组件
    print("初始化组件...")
    
    # 创建默认ETF池（如果不存在）
    config_file = "etf_pool.csv"
    if not os.path.exists(config_file):
        EtfPoolManager.create_default_pool(config_file)
    
    loader = TushareLoader()
    pool_manager = EtfPoolManager(loader, config_file)
    momentum_scorer = MomentumScorer(window_days=20, min_data_days=25)
    rsrs_scorer = RsrsScorer(
        indicator_type='right_skew',
        rsrs_window=18,
        zscore_window=600,
        threshold=0.7
    )
    
    # 创建策略执行器
    runner = StrategyRunner(
        etf_pool_manager=pool_manager,
        momentum_scorer=momentum_scorer,
        rsrs_scorer=rsrs_scorer,
        data_loader=loader,
        benchmark_code='IXIC'
    )
    
    print("\n" + "=" * 80)
    print("策略执行引擎 - 使用示例")
    print("=" * 80)
    
    # 示例1：执行单日策略
    print("\n=== 示例1: 执行单日策略 ===")
    test_date = '20241010'
    
    try:
        result = runner.run_daily_strategy(test_date)
        
        # 显示结果
        print(f"\n日期: {result['date']}")
        print(f"信号: {result['signal']}")
        print(f"RSRS得分: {result['rsrs_score']:.4f}")
        print(f"有效ETF数量: {result['valid_etf_count']}")
        
        if result['signal'] == 'BUY':
            print(f"\n推荐买入: {result['selected_etf_name']} ({result['selected_etf']})")
            print(f"动量得分: {result['momentum_scores'][result['selected_etf']]:.2f}")
        
        # 显示动量排名
        print(f"\n动量得分Top 5:")
        scores = result['momentum_scores']
        sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        etf_names = pool_manager.get_etf_names()
        
        for i, (code, score) in enumerate(sorted_scores[:5], 1):
            name = etf_names.get(code, code)
            print(f"  {i}. {name}: {score:.2f}")
        
    except Exception as e:
        print(f"执行失败: {e}")
    
    # 示例2：生成格式化报告
    print("\n=== 示例2: 生成信号报告 ===")
    try:
        report = runner.generate_signal_report(result)
        print(report)
    except Exception as e:
        print(f"生成报告失败: {e}")
    
    # 示例3：多日策略执行（小范围测试）
    print("\n=== 示例3: 多日策略执行 ===")
    try:
        start = '20241001'
        end = '20241010'
        
        print(f"执行回测: {start} - {end}")
        df_results = runner.run_multi_day_strategy(start, end, verbose=True)
        
        print(f"\n回测结果概览:")
        print(f"总交易日: {len(df_results)}")
        print(f"信号统计:")
        print(df_results['signal'].value_counts())
        
    except Exception as e:
        print(f"多日执行失败: {e}")
    
    print("\n" + "=" * 80)
    print("示例完成")
    print("=" * 80)
