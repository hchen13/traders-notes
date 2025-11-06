"""
统一的投资组合策略模块

将资金分配逻辑和top-k策略信号逻辑抽象到此模块，确保信号生成、回测和自动化交易使用同一套逻辑。
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional


class PortfolioStrategy:
    """
    统一的投资组合策略类

    封装了top-k ETF选择、RSRS动态加权分配等核心策略逻辑
    """

    def __init__(self, 
                 top_k: int = 2,
                 min_cash_ratio: float = 0.15,
                 max_position_ratio: float = 0.20,
                 min_position_ratio: float = 0.05,
                 rsrs_weight: float = 0.7,
                 momentum_weight: float = 0.3,
                 use_weighted_allocation: bool = True):
        """
        初始化投资组合策略

        Args:
            top_k: 选择前k个ETF作为候选
            min_cash_ratio: 最小现金比例
            max_position_ratio: 单个ETF最大仓位比例
            min_position_ratio: 单个ETF最小仓位比例
            rsrs_weight: RSRS权重占比
            momentum_weight: 动量权重占比
            use_weighted_allocation: 是否使用加权分配
        """
        self.top_k = top_k
        self.min_cash_ratio = min_cash_ratio
        self.max_position_ratio = max_position_ratio
        self.min_position_ratio = min_position_ratio
        self.rsrs_weight = rsrs_weight
        self.momentum_weight = momentum_weight
        self.use_weighted_allocation = use_weighted_allocation

    def select_top_k_etfs(self, performance_list: List[Dict]) -> List[Dict]:
        """
        选择top-k个ETF作为候选

        Args:
            performance_list: 包含ETF性能信息的列表，每个元素为字典，包含etf_code, etf_name, momentum_score, rsrs_score, signal

        Returns:
            List[Dict]: 选出的top-k个ETF列表
        """
        # 按动量排序
        sorted_performance = sorted(performance_list, key=lambda x: x['momentum_score'], reverse=True)
        
        # 取前top_k个BUY信号的ETF
        buy_candidates = [p for p in sorted_performance[:self.top_k] if p['signal'] == 'BUY']
        
        return buy_candidates

    def normalize_score(self, score: float, all_scores: List[float]) -> float:
        """
        Min-Max标准化到[0,1]区间

        Args:
            score: 单个得分
            all_scores: 所有得分列表

        Returns:
            float: 标准化后的得分
        """
        min_score = min(all_scores)
        max_score = max(all_scores)
        if max_score == min_score:
            return 1.0  # 所有得分相同时，平均分配
        return (score - min_score) / (max_score - min_score)

    def calculate_enhanced_weights(self, buy_candidates: List[Dict]) -> Dict[str, float]:
        """
        综合RSRS和动量得分的加权方案

        Args:
            buy_candidates: [{'etf_code', 'rsrs_score', 'momentum_score'}]

        Returns:
            dict: {etf_code: final_weight}
        """
        if not buy_candidates:
            return {}

        weights = {}

        for candidate in buy_candidates:
            etf_code = candidate['etf_code']

            # 分别标准化RSRS和动量得分
            rsrs_scores = [c['rsrs_score'] for c in buy_candidates]
            momentum_scores = [c['momentum_score'] for c in buy_candidates]

            rsrs_normalized = self.normalize_score(candidate['rsrs_score'], rsrs_scores)
            momentum_normalized = self.normalize_score(candidate['momentum_score'], momentum_scores)

            # 加权综合得分
            composite_score = (rsrs_normalized * self.rsrs_weight +
                             momentum_normalized * self.momentum_weight)
            weights[etf_code] = composite_score

        # 标准化到总和为1
        total_weight = sum(weights.values())
        if total_weight > 0:
            final_weights = {code: weight/total_weight for code, weight in weights.items()}
        else:
            # 如果总权重为0，平均分配
            equal_weight = 1.0 / len(weights) if weights else 0
            final_weights = {code: equal_weight for code in weights}

        return final_weights

    def calculate_position_sizes(self, 
                                buy_candidates: List[Dict], 
                                total_equity: float) -> Dict[str, float]:
        """
        计算各ETF的仓位大小 - 支持RSRS动态加权

        Args:
            buy_candidates: 候选ETF列表 (已通过RSRS>=0.7筛选)
            total_equity: 总资产

        Returns:
            dict: {etf_code: 投资金额}
        """
        if not buy_candidates:
            return {}

        # 可投资资金
        investable_amount = total_equity * (1 - self.min_cash_ratio)

        if not self.use_weighted_allocation:
            # 传统等权分配方式
            equal_amount = investable_amount / len(buy_candidates)
            position_sizes = {}
            
            # 应用仓位限制
            max_allowed = total_equity * self.max_position_ratio
            min_allowed = total_equity * self.min_position_ratio
            
            for candidate in buy_candidates:
                etf_code = candidate['etf_code']
                # 检查是否超过最大仓位限制
                if equal_amount > max_allowed:
                    position_sizes[etf_code] = max_allowed
                elif equal_amount < min_allowed and len(buy_candidates) <= 3:
                    position_sizes[etf_code] = min_allowed
                else:
                    position_sizes[etf_code] = equal_amount
        else:
            # RSRS加权分配方式
            weights = self.calculate_enhanced_weights(buy_candidates)

            # 初步分配
            position_sizes = {}
            for candidate in buy_candidates:
                etf_code = candidate['etf_code']
                target_amount = investable_amount * weights[etf_code]

                # 应用仓位限制
                max_allowed = total_equity * self.max_position_ratio
                min_allowed = total_equity * self.min_position_ratio

                if target_amount > max_allowed:
                    target_amount = max_allowed
                elif target_amount < min_allowed and len(buy_candidates) <= 3:
                    target_amount = min_allowed

                position_sizes[etf_code] = target_amount

            # 如果因仓位限制导致资金有剩余，按比例重新分配
            total_allocated = sum(position_sizes.values())
            if total_allocated < investable_amount * 0.95:  # 有超过5%资金未分配
                remaining = investable_amount - total_allocated
                # 按权重比例分配剩余资金，但仍需满足最大仓位限制
                weights = self.calculate_enhanced_weights(buy_candidates)
                for etf_code in position_sizes:
                    additional = remaining * weights[etf_code]
                    if position_sizes[etf_code] + additional <= total_equity * self.max_position_ratio:
                        position_sizes[etf_code] += additional

        return position_sizes

    def generate_signals_with_top_k(self, 
                                   momentum_scores: Dict[str, float],
                                   rsrs_scores: Dict[str, float],
                                   signals: Dict[str, str]) -> List[Dict]:
        """
        生成包含top-k逻辑的信号列表

        Args:
            momentum_scores: 各ETF的动量得分
            rsrs_scores: 各ETF的RSRS得分
            signals: 各ETF的交易信号

        Returns:
            List[Dict]: 包含所有ETF性能信息的列表
        """
        performance_list = []
        
        for etf_code in momentum_scores.keys():
            performance = {
                'etf_code': etf_code,
                'momentum_score': momentum_scores.get(etf_code, 0),
                'rsrs_score': rsrs_scores.get(etf_code, 0),
                'signal': signals.get(etf_code, 'KEEP')
            }
            performance_list.append(performance)
            
        return performance_list