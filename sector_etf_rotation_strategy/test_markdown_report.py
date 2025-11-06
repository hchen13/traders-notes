#!/usr/bin/env python3
"""
测试Markdown报告生成功能
"""

import os
from datetime import datetime
from dotenv import load_dotenv

from data.tushare_loader import TushareLoader
from core.etf_pool_manager import EtfPoolManager
from core.momentum_scorer import MomentumScorer
from core.rsrs_scorer import RsrsScorer
from backtest.backtester import Backtester


def main():
    """测试主函数"""
    print("🧪 测试Markdown报告生成功能...")

    # 环境初始化
    current_dir = os.path.dirname(os.path.abspath(__file__))
    env_path = os.path.join(current_dir, ".env")
    load_dotenv(override=True, dotenv_path=env_path)

    # 回测参数配置
    backtest_params = {
        'initial_cash': 100000,
        'commission_rate': 0.0005,
        'top_k': 3,
        'momentum_threshold': 20,
        'skip_days': 100,
        'min_cash_ratio': 0.15,
        'use_weighted_allocation': True,
        'max_position_ratio': 0.20,
        'min_position_ratio': 0.05,
        'rsrs_weight': 0.7,
        'momentum_weight': 0.3,
    }

    # 打分器参数
    momentum_window = 20
    rsrs_window = 20
    rsrs_threshold = 0.7
    rsrs_ma_window = 20
    rsrs_ma_diff_days = 5
    zscore_window = 600

    # 数据日期范围
    start_date = "20200101"
    end_date = datetime.now().strftime("%Y%m%d")

    # 初始化组件
    print("\n📦 初始化组件...")
    loader = TushareLoader()
    config_file = os.path.join(current_dir, "etf_pool.csv")
    etf_pool_manager = EtfPoolManager(loader, config_file=config_file)

    momentum_scorer = MomentumScorer(
        window_days=momentum_window,
        min_data_days=momentum_window + 5
    )

    rsrs_scorer = RsrsScorer(
        rsrs_window=rsrs_window,
        ma_window=rsrs_ma_window,
        ma_diff_days=rsrs_ma_diff_days,
        threshold=rsrs_threshold,
        zscore_window=zscore_window
    )

    # 创建回测引擎
    print("🔧 创建回测引擎...")
    backtester = Backtester(
        loader=loader,
        etf_pool_manager=etf_pool_manager,
        momentum_scorer=momentum_scorer,
        rsrs_scorer=rsrs_scorer,
        params=backtest_params
    )

    # 执行回测流程
    print("\n" + "=" * 60)
    print("开始执行回测流程")
    print("=" * 60)

    # 1. 准备数据
    backtester.prepare_data(start_date=start_date, end_date=end_date)

    # 2. 计算打分
    backtester.calculate_scores()

    # 3. 执行回测
    backtester.run()

    # 4. 生成Markdown报告
    print("\n📝 生成Markdown报告...")
    backtester.generate_markdown_report()

    print("\n✅ 测试完成！")


if __name__ == "__main__":
    main()