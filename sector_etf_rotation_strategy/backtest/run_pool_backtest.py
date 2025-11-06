#!/usr/bin/env python3
"""
ETF池子轮动策略回测入口脚本

使用方法:
    python run_pool_backtest.py --pool_file .etf_pools/pool_01_tech_leaders.csv
    python run_pool_backtest.py --pool_file .etf_pools/pool_05_new_energy.csv
"""

import os
import sys
import argparse
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from data.tushare_loader import TushareLoader
from core.etf_pool_manager import EtfPoolManager
from core.momentum_scorer import MomentumScorer
from core.rsrs_scorer import RsrsScorer
from backtest.backtester import Backtester


def get_pool_number(pool_file):
    """从ETF池文件路径中提取池子编号"""
    filename = Path(pool_file).name
    # 从 "pool_XX_strategy.csv" 中提取 "XX"
    if filename.startswith('pool_') and filename.endswith('.csv'):
        return filename[5:7]
    return "unknown"


def main():
    """回测主函数"""
    parser = argparse.ArgumentParser(description='ETF池子轮动策略回测')
    parser.add_argument('--pool_file', required=True,
                       help='ETF池子文件路径 (如: .etf_pools/pool_01_tech_leaders.csv)')
    parser.add_argument('--initial_cash', type=float, default=100000,
                       help='初始资金（默认100000）')
    parser.add_argument('--commission_rate', type=float, default=0.0005,
                       help='手续费率（默认0.0005）')
    parser.add_argument('--top_k', type=int, default=3,
                       help='最大持仓ETF数量（默认3）')
    parser.add_argument('--start_date', default="20100101",
                       help='回测开始日期（默认20100101）')
    parser.add_argument('--end_date', default=None,
                       help='回测结束日期（默认当前日期）')

    args = parser.parse_args()

    print(f"🚀 ETF池子轮动策略回测系统启动...")
    print(f"📊 使用ETF池文件: {args.pool_file}")

    # 环境初始化
    current_dir = Path(__file__).parent
    env_path = project_root / ".env"
    load_dotenv(override=True, dotenv_path=env_path)

    # 回测参数配置
    backtest_params = {
        'initial_cash': args.initial_cash,
        'commission_rate': args.commission_rate,
        'top_k': args.top_k,
        'momentum_threshold': 20,
        'skip_days': 30,  # 减少跳过天数，适应短时间回测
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
    end_date = args.end_date or datetime.now().strftime("%Y%m%d")

    # 验证池文件存在
    pool_file_path = current_dir / args.pool_file
    if not pool_file_path.exists():
        print(f"❌ ETF池文件不存在: {pool_file_path}")
        return 1

    # 创建结果目录
    results_dir = current_dir / ".results"
    results_dir.mkdir(exist_ok=True)

    # 初始化组件
    print("\n📦 初始化组件...")
    loader = TushareLoader()

    etf_pool_manager = EtfPoolManager(loader, config_file=str(pool_file_path))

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

    try:
        # 1. 准备数据
        try:
            backtester.prepare_data(start_date=args.start_date, end_date=end_date)
        except ValueError as e:
            if "没有成功加载任何ETF数据" in str(e):
                print("⚠️ 检测到数据缓存缺失，开始自动缓存ETF数据...")

                # 获取ETF池中所有ETF代码
                etf_codes = etf_pool_manager.get_etf_codes()
                print(f"📊 需要缓存 {len(etf_codes)} 个ETF的数据")

                # 逐个缓存ETF数据
                success_count = 0
                failed_count = 0
                failed_codes = []

                for i, etf_code in enumerate(etf_codes, 1):
                    print(f"[{i}/{len(etf_codes)}] 缓存 {etf_code}...", end=' ')
                    try:
                        # 使用get_etf_daily进行数据缓存
                        df = loader.get_etf_daily(
                            code=etf_code,
                            start_date=args.start_date,
                            end_date=end_date,
                            caching=True
                        )
                        if df is not None and not df.empty:
                            print("✅")
                            success_count += 1
                        else:
                            print("❌ 无数据")
                            failed_count += 1
                            failed_codes.append(etf_code)
                    except Exception as cache_e:
                        print(f"❌ 错误: {str(cache_e)[:50]}")
                        failed_count += 1
                        failed_codes.append(etf_code)

                print(f"\n📊 缓存完成: 成功 {success_count} 个, 失败 {failed_count} 个")

                if failed_codes:
                    print(f"⚠️ 以下ETF缓存失败: {failed_codes}")

                if success_count > 0:
                    print("🔄 重新尝试准备数据...")
                    backtester.prepare_data(start_date=args.start_date, end_date=end_date)
                else:
                    print("❌ 所有ETF缓存失败，无法继续回测")
                    return 1
            else:
                raise

        # 检查是否有ETF被数据准备阶段排除，并更新ETF池
        valid_etf_codes = set(backtester.final_kline_dict.keys())
        original_pool = etf_pool_manager.pool.copy()
        filtered_pool = [etf for etf in original_pool if etf['etf_code'] in valid_etf_codes]

        if len(filtered_pool) < len(original_pool):
            print(f"📝 检测到数据问题，更新ETF池：{len(original_pool)} -> {len(filtered_pool)} 个ETF")
            removed_etfs = [etf['etf_code'] for etf in original_pool if etf['etf_code'] not in valid_etf_codes]
            print(f"⚠️ 移除无数据的ETF: {removed_etfs}")
            etf_pool_manager.pool = filtered_pool

            # 重新创建回测引擎以反映更新后的ETF池
            backtester = Backtester(
                loader=loader,
                etf_pool_manager=etf_pool_manager,
                momentum_scorer=momentum_scorer,
                rsrs_scorer=rsrs_scorer,
                params=backtest_params
            )
            print("🔧 重新创建回测引擎以匹配更新后的ETF池")

            # 重新准备数据（使用更新后的ETF池）
            backtester.prepare_data(start_date=args.start_date, end_date=end_date)

        # 2. 计算打分
        try:
            backtester.calculate_scores()
        except Exception as e:
            print(f"❌ 打分计算失败: {e}")
            # 检查是否是因为某些ETF数据不足导致的
            if "KeyError" in str(e) or "IndexError" in str(e):
                print("⚠️ 可能由于ETF数据不足或上市时间较短导致打分失败")
                print("💡 建议：使用更近的回测开始日期，或从ETF池中移除数据不足的ETF")
            return 1

        # 3. 执行回测
        try:
            backtester.run()
        except Exception as e:
            print(f"❌ 回测执行失败: {e}")
            if "KeyError" in str(e):
                print("⚠️ 可能由于某些ETF动量或RSRS计算失败导致")
                print("💡 建议：检查ETF数据完整性或调整回测参数")
            return 1

        # 4. 生成Markdown报告
        pool_number = get_pool_number(args.pool_file)
        report_file = results_dir / f"pool_{pool_number}_backtest.md"

        print(f"\n📝 生成Markdown报告: {report_file}")
        backtester.generate_markdown_report(output_file=str(report_file))

        # 5. 打印总结
        backtester.print_summary()

        print(f"\n✅ 回测完成！")
        print(f"📊 ETF池文件: {args.pool_file}")
        print(f"📈 报告已保存: {report_file}")
        print(f"📁 结果目录: {results_dir}")

        return 0

    except Exception as e:
        print(f"❌ 回测执行失败: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)