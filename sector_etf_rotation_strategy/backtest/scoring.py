"""
回测打分计算模块

负责ETF的动量和RSRS打分计算
"""

import numpy as np
import pandas as pd
from typing import Dict, Tuple


class ScoringEngine:
    """打分引擎类，封装动量和RSRS打分逻辑"""

    def __init__(self, momentum_scorer, rsrs_scorer):
        """
        初始化打分引擎

        Args:
            momentum_scorer: MomentumScorer 实例
            rsrs_scorer: RsrsScorer 实例
        """
        self.momentum_scorer = momentum_scorer
        self.rsrs_scorer = rsrs_scorer

    def calculate_momentum_series(
        self, close_prices: pd.Series, window_days: int = 20, min_data_days: int = 25
    ) -> pd.Series:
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
                    score = self.momentum_scorer.calculate_momentum_score(current_data)
                    momentum_scores.append(score)
                except ValueError:
                    momentum_scores.append(np.nan)

        return pd.Series(momentum_scores, index=close_prices.index)

    def calculate_etf_scores(
        self, final_kline_dict: Dict, etf_info_dict: Dict
    ) -> Tuple[Dict, Dict, Dict]:
        """
        为所有ETF计算动量和RSRS打分

        Args:
            final_kline_dict: 最终的K线数据字典
            etf_info_dict: ETF信息字典

        Returns:
            tuple: (momentum_scores_dict, rsrs_scores_dict, signals_dict)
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
                momentum_score_series = self.calculate_momentum_series(df['close'])
                momentum_scores_dict[etf_code] = momentum_score_series
                valid_momentum = momentum_score_series.notna().sum()
                print(f"    ✅ 动量打分完成: {valid_momentum}/{len(momentum_score_series)} 个有效数据点")

                # 2. 计算RSRS打分序列
                print("  📊 计算RSRS打分序列...")
                rsrs_result = self.rsrs_scorer.calculate_rsrs_score(df['high'], df['low'])
                rsrs_scores_dict[etf_code] = rsrs_result['rsrs_scores']
                valid_rsrs = rsrs_result['rsrs_scores'].notna().sum()
                print(f"    ✅ RSRS打分完成: {valid_rsrs}/{len(rsrs_result['rsrs_scores'])} 个有效数据点")

                # 3. 生成信号序列
                print("  📊 生成信号序列...")
                signals = self.rsrs_scorer.generate_signals(rsrs_scores_dict[etf_code], df['close'])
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

