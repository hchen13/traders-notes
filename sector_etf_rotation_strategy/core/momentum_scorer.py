"""
斜率动量打分系统

基于线性回归斜率×R²的动量打分模块，用于ETF轮动策略。

核心算法：得分 = 斜率 × R² × 10000
- 斜率：反映价格上涨/下跌的速度
- R²：反映趋势的稳定性（0-1之间）
- 乘以10000使得分更直观

参考：《Claude Code 开发100个量化策略：行业ETF轮动策略（五年10倍）》
"""

import pandas as pd
import numpy as np
from sklearn.linear_model import LinearRegression
from typing import Dict, Optional


class MomentumScorer:
    """
    斜率动量打分模块

    核心功能：
    - 基于线性回归斜率×R²计算动量得分
    - 价格归一化处理
    - 数据完整性检查
    - 支持批量ETF评分

    使用示例：
        >>> scorer = MomentumScorer(window_days=20, min_data_days=25)
        >>> score = scorer.calculate_momentum_score(price_series)
        >>> scores = scorer.calculate_all_scores(price_dict)
        >>> best_etf = scorer.get_best_etf(scores)
    """

    def __init__(self, window_days: int = 20, min_data_days: int = 25):
        """
        初始化动量打分器

        Args:
            window_days: 动量计算窗口天数（默认20天）
            min_data_days: 最小数据要求（默认25天）

        Raises:
            ValueError: 当参数不合理时
        """
        if window_days >= min_data_days:
            raise ValueError(
                f"window_days ({window_days}) 必须小于 min_data_days ({min_data_days})"
            )
        if window_days <= 0 or min_data_days <= 0:
            raise ValueError("window_days 和 min_data_days 必须为正数")

        self.window_days = window_days
        self.min_data_days = min_data_days

    def calculate_momentum_score(self, price_data: pd.Series) -> float:
        """
        计算单个ETF的动量得分

        算法步骤：
        1. 取最近window_days天的价格数据
        2. 价格归一化（第一个价格点=1）
        3. 线性回归拟合
        4. 计算得分 = 斜率 × R² × 10000

        Args:
            price_data: 价格序列，索引为日期

        Returns:
            float: 动量得分

        Raises:
            ValueError: 数据不足时抛出异常
        """
        # 数据长度验证
        if len(price_data) < self.min_data_days:
            raise ValueError(
                f"数据不足：需要至少 {self.min_data_days} 天数据，"
                f"当前只有 {len(price_data)} 天"
            )

        # 取最近N天的数据
        recent_prices = price_data.iloc[-self.window_days:]

        # 价格归一化：第一个价格点归一化为1
        normalized_prices = recent_prices / recent_prices.iloc[0]

        # 构建时间序列 X (1, 2, 3, ..., N)
        x = np.arange(1, self.window_days + 1).reshape(-1, 1)
        y = normalized_prices.values

        # 线性回归
        lr = LinearRegression()
        lr.fit(x, y)

        # 获取斜率和R²
        slope = lr.coef_[0]
        r_squared = lr.score(x, y)

        # 计算最终得分
        score = 10000 * slope * r_squared

        return score

    def calculate_all_scores(
        self, price_dict: Dict[str, pd.Series]
    ) -> Dict[str, float]:
        """
        计算所有ETF的动量得分

        自动跳过数据不足的ETF，优雅处理ETF上市时间不一致的问题。

        Args:
            price_dict: ETF代码到价格序列的映射

        Returns:
            Dict[str, float]: ETF代码到动量得分的映射（仅包含数据充足的ETF）
        """
        scores = {}

        for etf_code, price_series in price_dict.items():
            try:
                score = self.calculate_momentum_score(price_series)
                scores[etf_code] = score
            except ValueError as e:
                # 数据不足时跳过该ETF，不影响其他ETF的计算
                # 在实际应用中，可以记录日志
                continue

        return scores

    def get_best_etf(self, scores: Dict[str, float]) -> Optional[str]:
        """
        获取动量得分最高的ETF
        轮动策略的核心：选择趋势最强且最稳定的资产。

        Args:
            scores: ETF动量得分字典

        Returns:
            Optional[str]: 最佳ETF代码，如果没有有效ETF则返回None
        """
        if not scores:
            return None

        # 找到得分最高的ETF
        best_etf = max(scores.items(), key=lambda x: x[1])[0]
        return best_etf


