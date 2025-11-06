#!/usr/bin/env python3
"""
ETF轮动策略回测入口脚本

使用方法:
    python run_backtest.py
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
    """回测主函数"""
    print("🚀 ETF轮动策略回测系统启动...")
    
    # 环境初始化
    current_dir = os.path.dirname(os.path.abspath(__file__))
    env_path = os.path.join(current_dir, ".env")
    load_dotenv(override=True, dotenv_path=env_path)
    
    # 回测参数配置
    backtest_params = {
        'initial_cash': 100000,           # 初始资金（元）
        'commission_rate': 0.0005,        # 手续费率（万分之5）
        'top_k': 3,                       # 最大持仓ETF数量 (从2增加到3)
        'momentum_threshold': 20,         # 动量阈值
        'skip_days': 100,                 # 跳过前N天
        'min_cash_ratio': 0.15,           # 最小现金比例限制 (15%)
        'use_weighted_allocation': True,  # 启用按RSRS加权分配
        'max_position_ratio': 0.20,       # 单个ETF最大仓位比例 (20%)
        'min_position_ratio': 0.05,       # 单个ETF最小仓位比例 (5%)
        'rsrs_weight': 0.7,               # RSRS权重占比
        'momentum_weight': 0.3,           # 动量权重占比
    }
    
    # 打分器参数
    momentum_window = 20
    rsrs_window = 20
    rsrs_threshold = 0.7
    rsrs_ma_window = 20
    rsrs_ma_diff_days = 5
    zscore_window = 600
    
    # 数据日期范围
    start_date = "20100101"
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
    
    # 4. 生成报告
    report_file = os.path.join(current_dir, 'backtest_complete_report.html')
    backtester.generate_report(output_file=report_file)
    
    # 5. 打印总结
    backtester.print_summary()
    
    print("\n✅ 回测流程全部完成！")


if __name__ == "__main__":
    main()

