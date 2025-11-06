#!/usr/bin/env python3
"""
ETF缓存数据检查工具

验证ETF池中每个ETF是否都有真实的K线数据缓存，
确保回测结果基于真实历史数据而非幻觉数据
"""

import os
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from dotenv import load_dotenv
import warnings
warnings.filterwarnings('ignore')

from data.tushare_loader import TushareLoader
from core.etf_pool_manager import EtfPoolManager


class EtfCacheChecker:
    """ETF缓存数据检查器"""

    def __init__(self):
        """初始化检查器"""
        # 环境初始化
        current_dir = os.path.dirname(os.path.abspath(__file__))
        env_path = os.path.join(current_dir, ".env")
        load_dotenv(override=True, dotenv_path=env_path)

        # 初始化组件
        self.loader = TushareLoader()
        config_file = os.path.join(current_dir, "etf_pool.csv")
        self.etf_pool_manager = EtfPoolManager(self.loader, config_file=config_file)

        # 缓存目录
        self.cache_dir = os.path.join(current_dir, "data", ".cache")
        self.benchmark_cache_dir = os.path.join(self.cache_dir, "benchmark")

    def check_cache_directory(self):
        """检查缓存目录结构"""
        print("🔍 检查缓存目录结构...")
        print("=" * 60)

        if not os.path.exists(self.cache_dir):
            print("❌ 缓存目录不存在:", self.cache_dir)
            return False

        print("✅ 缓存目录存在:", self.cache_dir)

        # 列出缓存文件
        cache_files = []
        for root, dirs, files in os.walk(self.cache_dir):
            for file in files:
                if file.endswith('.csv'):
                    cache_files.append(os.path.join(root, file))

        print(f"📊 找到 {len(cache_files)} 个缓存文件:")
        for file in sorted(cache_files):
            file_size = os.path.getsize(file)
            print(f"  📄 {os.path.relpath(file, self.cache_dir)} ({file_size:,} bytes)")

        return len(cache_files) > 0

    def check_etf_data_integrity(self, etf_code, start_date="20211229", end_date=None):
        """
        检查单个ETF的数据完整性

        Args:
            etf_code: ETF代码
            start_date: 开始日期
            end_date: 结束日期
        """
        if end_date is None:
            end_date = datetime.now().strftime("%Y%m%d")

        print(f"\n🔍 检查 {etf_code} 数据完整性...")
        print("-" * 50)

        # 检查缓存文件是否存在
        cache_file = os.path.join(self.cache_dir, f"{etf_code}.csv")
        if not os.path.exists(cache_file):
            print(f"❌ 缓存文件不存在: {cache_file}")
            return False

        print(f"✅ 缓存文件存在: {cache_file}")

        # 读取缓存数据
        try:
            df = pd.read_csv(cache_file)
            print(f"✅ 缓存数据读取成功: {len(df)} 条记录")
        except Exception as e:
            print(f"❌ 缓存数据读取失败: {e}")
            return False

        # 检查数据结构
        required_columns = ['trade_date', 'open', 'high', 'low', 'close']
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            print(f"❌ 缺少必要列: {missing_columns}")
            return False

        print(f"✅ 数据列完整: {list(df.columns)}")

        # 检查数据时间范围
        df['trade_date'] = pd.to_datetime(df['trade_date'], format='%Y%m%d')
        actual_start = df['trade_date'].min().strftime('%Y%m%d')
        actual_end = df['trade_date'].max().strftime('%Y%m%d')

        print(f"📅 数据时间范围: {actual_start} - {actual_end}")
        print(f"📅 请求时间范围: {start_date} - {end_date}")

        # 检查数据是否在请求范围内
        if actual_start > start_date:
            print(f"⚠️  数据开始时间晚于请求开始时间")
        if actual_end < end_date:
            print(f"⚠️  数据结束时间早于请求结束时间")

        # 检查数据连续性
        expected_trading_days = pd.bdate_range(start=start_date, end=end_date, freq='B')  # 工作日
        expected_trading_days = expected_trading_days[expected_trading_days.weekday < 5]  # 去除周末

        actual_dates = set(df['trade_date'].dt.date)
        expected_dates = set(expected_trading_days.date)

        missing_dates = expected_dates - actual_dates
        extra_dates = actual_dates - expected_dates

        print(f"📊 期望交易日: {len(expected_dates)}")
        print(f"📊 实际数据日: {len(actual_dates)}")
        print(f"📊 缺失交易日: {len(missing_dates)}")
        print(f"📊 多余交易日: {len(extra_dates)}")

        if missing_dates and len(missing_dates) > 10:  # 超过10天缺失认为有问题
            print(f"⚠️  缺失交易日过多，可能数据不完整")
            missing_sample = sorted(list(missing_dates))[:5]
            print(f"   缺失日期示例: {missing_sample}")

        # 检查价格数据合理性
        price_cols = ['open', 'high', 'low', 'close']
        for col in price_cols:
            if col in df.columns:
                # 检查是否有异常值
                non_zero_prices = df[col][df[col] > 0]
                if len(non_zero_prices) == 0:
                    print(f"❌ {col} 列没有有效价格数据")
                    return False

                # 检查价格是否为常数（可能是占位符）
                if len(non_zero_prices.unique()) == 1:
                    print(f"⚠️  {col} 列价格恒定，可能不是真实数据")

                # 检查价格范围合理性
                min_price = non_zero_prices.min()
                max_price = non_zero_prices.max()
                if min_price <= 0 or max_price > 10000:  # ETF价格通常不会超过10000
                    print(f"⚠️  {col} 列价格异常: {min_price:.3f} - {max_price:.3f}")

        print(f"✅ {etf_code} 数据完整性检查通过")
        return True

    def check_etf_pool_cache(self, start_date="20211229", end_date=None):
        """检查ETF池中所有ETF的缓存数据"""
        print("🚀 开始检查ETF池缓存数据...")
        print("=" * 80)

        etf_codes = self.etf_pool_manager.get_etf_codes()
        etf_names = self.etf_pool_manager.get_etf_names()

        print(f"📊 ETF池包含 {len(etf_codes)} 个ETF")

        results = {}
        all_valid = True

        for etf_code in etf_codes:
            etf_name = etf_names.get(etf_code, etf_code)
            print(f"\n{'='*20} {etf_name}({etf_code}) {'='*20}")

            is_valid = self.check_etf_data_integrity(etf_code, start_date, end_date)
            results[etf_code] = {
                'name': etf_name,
                'valid': is_valid
            }

            if not is_valid:
                all_valid = False

        # 总结报告
        print(f"\n{'='*80}")
        print("📋 ETF池缓存检查总结")
        print("=" * 80)

        valid_count = sum(1 for r in results.values() if r['valid'])
        invalid_count = len(results) - valid_count

        print(f"✅ 有效数据ETF: {valid_count}")
        print(f"❌ 无效数据ETF: {invalid_count}")
        print(f"📊 总ETF数量: {len(results)}")

        if invalid_count > 0:
            print(f"\n⚠️  以下ETF数据可能有问题:")
            for etf_code, result in results.items():
                if not result['valid']:
                    print(f"   ❌ {result['name']}({etf_code})")

        if all_valid:
            print(f"\n🎉 所有ETF缓存数据检查通过！")
        else:
            print(f"\n⚠️  发现数据问题，需要重新获取或修复缓存")

        return all_valid, results

    def compare_cache_vs_live(self, etf_code, sample_date="20241001"):
        """
        对比缓存数据与实时数据

        Args:
            etf_code: ETF代码
            sample_date: 采样日期
        """
        print(f"\n🔄 对比 {etf_code} 缓存数据与实时数据...")
        print("-" * 50)

        # 从缓存读取数据
        cache_file = os.path.join(self.cache_dir, f"{etf_code}.csv")
        if not os.path.exists(cache_file):
            print(f"❌ 缓存文件不存在")
            return False

        try:
            cache_df = pd.read_csv(cache_file)
            cache_df['trade_date'] = pd.to_datetime(cache_df['trade_date'], format='%Y%m%d')

            cache_sample = cache_df[cache_df['trade_date'].dt.strftime('%Y%m%d') == sample_date]
            if not cache_sample.empty:
                cache_close = cache_sample['close'].iloc[0]
                print(f"📊 缓存数据 {sample_date} 收盘价: {cache_close:.3f}")
            else:
                print(f"⚠️  缓存数据中无 {sample_date} 数据")
                cache_close = None
        except Exception as e:
            print(f"❌ 读取缓存数据失败: {e}")
            cache_close = None

        # 从API获取实时数据
        try:
            start_date = (datetime.strptime(sample_date, '%Y%m%d') - timedelta(days=5)).strftime('%Y%m%d')
            end_date = (datetime.strptime(sample_date, '%Y%m%d') + timedelta(days=5)).strftime('%Y%m%d')

            live_df = self.loader.get_etf_daily(etf_code, start_date, end_date)
            if live_df is not None and not live_df.empty:
                live_df['trade_date'] = pd.to_datetime(live_df['trade_date'], format='%Y%m%d')
                live_sample = live_df[live_df['trade_date'].dt.strftime('%Y%m%d') == sample_date]

                if not live_sample.empty:
                    live_close = live_sample['close'].iloc[0]
                    print(f"📊 实时数据 {sample_date} 收盘价: {live_close:.3f}")

                    if cache_close is not None:
                        diff_pct = abs(live_close - cache_close) / cache_close * 100
                        print(f"📊 价格差异: {diff_pct:.2f}%")

                        if diff_pct < 1:
                            print(f"✅ 数据一致性良好 (差异 < 1%)")
                            return True
                        else:
                            print(f"⚠️  数据差异较大 (差异 >= 1%)")
                            return False
                    else:
                        print(f"❌ 无法对比缓存数据")
                        return False
                else:
                    print(f"⚠️  实时数据中无 {sample_date} 数据")
                    return False
            else:
                print(f"❌ 获取实时数据失败")
                return False
        except Exception as e:
            print(f"❌ 获取实时数据出错: {e}")
            return False

    def run_comprehensive_check(self):
        """运行综合检查"""
        print("🚀 开始ETF缓存数据综合检查...")
        print("=" * 80)

        # 1. 检查缓存目录
        cache_ok = self.check_cache_directory()
        if not cache_ok:
            print("❌ 缓存目录检查失败，请先运行数据加载")
            return False

        # 2. 检查ETF池数据完整性
        start_date = "20211229"  # 使用回测开始日期
        end_date = datetime.now().strftime("%Y%m%d")

        all_valid, results = self.check_etf_pool_cache(start_date, end_date)

        # 3. 抽样检查数据一致性
        print(f"\n{'='*80}")
        print("🔄 抽样检查数据一致性...")
        print("=" * 80)

        etf_codes = self.etf_pool_manager.get_etf_codes()
        sample_etfs = etf_codes[:3]  # 检查前3个ETF
        sample_date = "20241001"

        consistency_results = {}
        for etf_code in sample_etfs:
            etf_name = self.etf_pool_manager.get_etf_names().get(etf_code, etf_code)
            print(f"\n检查 {etf_name}({etf_code}) 数据一致性...")
            is_consistent = self.compare_cache_vs_live(etf_code, sample_date)
            consistency_results[etf_code] = is_consistent

        # 最终结论
        print(f"\n{'='*80}")
        print("🎯 最终检查结论")
        print("=" * 80)

        if all_valid:
            print("✅ 所有ETF缓存数据完整性检查通过")
        else:
            print("❌ 发现ETF缓存数据完整性问题")

        consistent_count = sum(1 for r in consistency_results.values() if r)
        print(f"✅ 数据一致性检查: {consistent_count}/{len(consistency_results)} 个ETF通过")

        if all_valid and consistent_count == len(consistency_results):
            print(f"\n🎉 ETF缓存数据质量良好，回测结果可信！")
            return True
        else:
            print(f"\n⚠️  ETF缓存数据存在质量问题，建议重新获取数据")
            return False


if __name__ == "__main__":
    checker = EtfCacheChecker()
    is_valid = checker.run_comprehensive_check()