#!/usr/bin/env python3
"""
批量回测所有ETF池子的脚本

使用方法:
    python batch_backtest_pools.py
    python batch_backtest_pools.py --start_pool 01 --end_pool 05
"""

import os
import sys
import argparse
import subprocess
from pathlib import Path
from datetime import datetime

def main():
    """批量回测主函数"""
    parser = argparse.ArgumentParser(description='批量回测ETF池子')
    parser.add_argument('--start_pool', default="01",
                       help='开始池子编号（默认01）')
    parser.add_argument('--end_pool', default="20",
                       help='结束池子编号（默认20）')
    parser.add_argument('--start_date', default="20100104",
                       help='回测开始日期（默认20100104）')
    parser.add_argument('--end_date', default=None,
                       help='回测结束日期（默认当前日期）')
    parser.add_argument('--initial_cash', type=float, default=100000,
                       help='初始资金（默认100000）')
    parser.add_argument('--top_k', type=int, default=3,
                       help='最大持仓ETF数量（默认3）')

    args = parser.parse_args()

    print("🚀 批量ETF池子回测系统启动...")
    print(f"📊 池子范围: {args.start_pool} - {args.end_pool}")
    print(f"📅 回测期间: {args.start_date} - {args.end_date or '今天'}")

    current_dir = Path(__file__).parent
    pools_dir = current_dir / ".etf_pools"

    # 获取所有池子文件
    pool_files = []
    for i in range(int(args.start_pool), int(args.end_pool) + 1):
        pool_num = f"{i:02d}"
        pool_file = pools_dir / f"pool_{pool_num}_*.csv"

        # 使用glob匹配具体的池子文件
        matches = list(pools_dir.glob(f"pool_{pool_num}_*.csv"))
        if matches:
            pool_files.extend(matches)
        else:
            print(f"⚠️ 未找到池子 {pool_num} 的文件")

    if not pool_files:
        print("❌ 未找到任何ETF池文件")
        return 1

    pool_files.sort()
    print(f"\n📁 找到 {len(pool_files)} 个ETF池文件")

    # 创建结果目录
    results_dir = current_dir / ".results"
    results_dir.mkdir(exist_ok=True)

    # 批量执行回测
    success_count = 0
    total_count = len(pool_files)
    failed_pools = []

    for i, pool_file in enumerate(pool_files, 1):
        pool_name = pool_file.name
        print(f"\n{'='*60}")
        print(f"[{i}/{total_count}] 回测池子: {pool_name}")
        print(f"{'='*60}")

        # 构建命令
        cmd = [
            "python", "run_pool_backtest.py",
            "--pool_file", f".etf_pools/{pool_name}",
            "--start_date", args.start_date,
            "--initial_cash", str(args.initial_cash),
            "--top_k", str(args.top_k)
        ]

        if args.end_date:
            cmd.extend(["--end_date", args.end_date])

        try:
            # 执行回测
            result = subprocess.run(cmd, cwd=current_dir, capture_output=True,
                                 text=True, encoding='utf-8')

            if result.returncode == 0:
                print(f"✅ {pool_name} 回测成功!")
                success_count += 1
            else:
                print(f"❌ {pool_name} 回测失败!")
                print("错误输出:")
                print(result.stderr)
                failed_pools.append(pool_name)

        except Exception as e:
            print(f"❌ {pool_name} 回测异常: {e}")
            failed_pools.append(pool_name)

    # 打印总结
    print(f"\n{'='*60}")
    print("🎉 批量回测完成!")
    print(f"{'='*60}")
    print(f"✅ 成功: {success_count}/{total_count}")
    print(f"❌ 失败: {len(failed_pools)}/{total_count}")

    if failed_pools:
        print(f"\n❌ 失败的池子:")
        for pool in failed_pools:
            print(f"  - {pool}")

    print(f"\n📁 结果目录: {results_dir}")
    print(f"📊 回测报告已保存为Markdown格式")

    return 0 if success_count == total_count else 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)