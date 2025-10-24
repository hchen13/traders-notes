"""
回测数据准备模块

负责ETF数据的加载、对齐和缺失数据填充
"""

import numpy as np
import pandas as pd
from typing import Dict, Tuple


class DataPreparation:
    """数据准备类，封装ETF数据加载和对齐逻辑"""

    def __init__(self, loader, etf_pool_manager):
        """
        初始化数据准备器

        Args:
            loader: TushareLoader 实例
            etf_pool_manager: EtfPoolManager 实例
        """
        self.loader = loader
        self.etf_pool_manager = etf_pool_manager

    def load_all_etf_data(self, start_date: str, end_date: str) -> Tuple[Dict, Dict]:
        """
        加载所有ETF的K线数据

        Args:
            start_date: 开始日期 (YYYYMMDD)
            end_date: 结束日期 (YYYYMMDD)

        Returns:
            tuple: (kline_dict, etf_info_dict)
        """
        print("开始加载ETF池中所有ETF的K线数据...")
        print(f"时间范围: {start_date} - {end_date}")
        print("=" * 60)

        kline_dict = {}
        etf_info_dict = {}

        for etf in self.etf_pool_manager.pool:
            etf_code = etf['etf_code']
            etf_name = etf['etf_name']

            print(f"正在加载 {etf_name}({etf_code})...")

            try:
                candlesticks = self.loader.load_etf_daily(etf_code, start_date, end_date)

                if candlesticks is None or candlesticks.empty:
                    print(f"  ⚠️  {etf_code}: 无数据，跳过")
                    continue

                kline_dict[etf_code] = candlesticks
                etf_info_dict[etf_code] = {
                    'name': etf_name,
                    'list_date': etf.get('list_date', ''),
                    'data_count': len(candlesticks)
                }

                first_date = candlesticks['trade_date'].iloc[0]
                last_date = candlesticks['trade_date'].iloc[-1]
                print(f"  ✅ {etf_code}: 成功加载 {len(candlesticks)} 条记录")
                print(f"     数据范围: {first_date} - {last_date}")

            except Exception as e:
                print(f"  ❌ {etf_code}: 加载失败 - {e}")
                continue

        print("=" * 60)
        print(f"成功加载 {len(kline_dict)} 个ETF的数据")

        return kline_dict, etf_info_dict

    def align_etf_data_by_latest_start(
        self, kline_dict: Dict, etf_info_dict: Dict, verbose: bool = True
    ) -> Tuple[Dict, str]:
        """
        按最晚上市日期对齐所有ETF数据

        Args:
            kline_dict: 原始K线数据字典
            etf_info_dict: ETF信息字典
            verbose: 是否显示详细信息

        Returns:
            tuple: (aligned_kline_dict, alignment_date)
        """
        if verbose:
            print("\n正在分析数据对齐基准...")

        # 找到每个ETF最早的交易日期
        etf_earliest_dates = {}
        for etf_code, df in kline_dict.items():
            earliest_date = df['trade_date'].min()
            etf_earliest_dates[etf_code] = earliest_date
            if verbose:
                print(f"  {etf_code}({etf_info_dict[etf_code]['name']}): 最早日期 {earliest_date}")

        # 找到最晚的最早日期（即最晚上市的ETF）
        alignment_date = max(etf_earliest_dates.values())
        latest_etf = max(etf_earliest_dates, key=etf_earliest_dates.get)

        if verbose:
            print(f"\n📅 数据对齐基准日期: {alignment_date}")
            print(f"📈 最晚上市的ETF: {latest_etf}({etf_info_dict[latest_etf]['name']})")
            print("\n正在对齐数据...")

        # 对齐数据
        aligned_kline_dict = {}
        for etf_code, df in kline_dict.items():
            aligned_df = df[df['trade_date'] >= alignment_date].copy()
            aligned_kline_dict[etf_code] = aligned_df

            if verbose:
                original_count = len(df)
                aligned_count = len(aligned_df)
                removed_count = original_count - aligned_count

                print(f"  {etf_code}: {original_count} -> {aligned_count} 条记录")
                if removed_count > 0:
                    print(f"    (移除了 {removed_count} 条早期数据)")

        return aligned_kline_dict, alignment_date

    def analyze_data_consistency(
        self, aligned_kline_dict: Dict, etf_info_dict: Dict, alignment_date: str
    ) -> Tuple[Dict, int]:
        """
        分析数据一致性，检查缺失的交易日并补充数据

        Args:
            aligned_kline_dict: 对齐后的K线数据
            etf_info_dict: ETF信息字典
            alignment_date: 对齐基准日期

        Returns:
            tuple: (final_kline_dict, final_data_count)
        """
        print("\n" + "=" * 60)
        print("数据对齐完成！")
        print("=" * 60)

        all_lengths = [len(df) for df in aligned_kline_dict.values()]
        final_data_count = all_lengths[0] if all_lengths else 0

        print(f"对齐后数据量: {final_data_count} 条记录")
        print(f"对齐基准日期: {alignment_date}")
        print(f"成功对齐的ETF数量: {len(aligned_kline_dict)}")

        print("\n各ETF数据统计:")
        for etf_code, df in aligned_kline_dict.items():
            etf_name = etf_info_dict[etf_code]['name']
            count = len(df)
            status = "✅" if count == final_data_count else "⚠️"
            print(f"  {status} {etf_code}({etf_name}): {count} 条记录")

        # 检查数据长度一致性
        if len(set(all_lengths)) == 1:
            print("\n✅ 所有ETF数据长度一致，对齐成功！")
            final_kline_dict = aligned_kline_dict
        else:
            print("\n⚠️  警告：ETF数据长度不一致，正在分析缺失数据...")
            missing_etfs = self._find_missing_trading_days(aligned_kline_dict, all_lengths)

            # 补充缺失的数据
            if missing_etfs:
                final_kline_dict = self._fill_missing_trading_days(aligned_kline_dict, missing_etfs)

                # 重新计算数据统计
                final_lengths = [len(df) for df in final_kline_dict.values()]
                final_data_count = final_lengths[0] if final_lengths else 0

                print("\n📊 数据补充后的最终统计:")
                for etf_code, df in final_kline_dict.items():
                    etf_name = etf_info_dict[etf_code]['name']
                    count = len(df)
                    status = "✅" if count == final_data_count else "❌"
                    print(f"  {status} {etf_code}({etf_name}): {count} 条记录")
            else:
                final_kline_dict = aligned_kline_dict

        print(f"\n📊 最终K线数据已准备完成")
        print(f"📅 共 {final_data_count} 个交易日")
        print(f"📈 包含 {len(final_kline_dict)} 个ETF")

        return final_kline_dict, final_data_count

    def _find_missing_trading_days(self, aligned_kline_dict: Dict, all_lengths: list) -> Dict:
        """
        找出缺失的交易日（内部函数）

        Args:
            aligned_kline_dict: 对齐后的K线数据字典
            all_lengths: 所有ETF的数据长度列表

        Returns:
            dict: 缺失的ETF及其缺失日期字典
        """
        print("\n🔍 分析数据缺失的交易日:")

        # 获取正常长度的ETF作为参考
        reference_etf = None
        reference_dates = None
        max_length = max(all_lengths)

        for etf_code, df in aligned_kline_dict.items():
            if len(df) == max_length:
                reference_etf = etf_code
                reference_dates = set(df['trade_date'].tolist())
                break

        print(f"  参考ETF: {reference_etf} ({max_length}条记录)")

        # 检查所有ETF的缺失情况
        missing_etfs = {}
        for etf_code, df in aligned_kline_dict.items():
            if len(df) < max_length:
                etf_dates = set(df['trade_date'].tolist())
                missing_dates = reference_dates - etf_dates
                if missing_dates:
                    missing_etfs[etf_code] = sorted(missing_dates)

        # 报告缺失情况
        if missing_etfs:
            print(f"\n❌ 发现 {len(missing_etfs)} 个ETF存在数据缺失:")
            for etf_code, missing_dates in missing_etfs.items():
                print(f"  {etf_code}: 缺失 {len(missing_dates)} 个交易日")
                for date in missing_dates:
                    print(f"    {date}")
                print()
        else:
            print("\n✅ 所有ETF数据完整，无缺失交易日")

        return missing_etfs

    def _fill_missing_trading_days(self, aligned_kline_dict: Dict, missing_etfs: Dict) -> Dict:
        """
        补充缺失的交易日数据为NaN

        Args:
            aligned_kline_dict: 对齐后的K线数据字典
            missing_etfs: 缺失的ETF及其缺失日期字典

        Returns:
            dict: 补充数据后的K线数据字典
        """
        if not missing_etfs:
            return aligned_kline_dict

        print("\n🔧 正在补充缺失的交易日数据...")

        # 获取参考ETF的所有日期
        reference_dates = None
        for etf_code, df in aligned_kline_dict.items():
            if etf_code not in missing_etfs:  # 找到一个完整的ETF作为参考
                reference_dates = sorted(df['trade_date'].tolist())
                break

        if not reference_dates:
            print("❌ 无法找到完整的参考ETF")
            return aligned_kline_dict

        filled_kline_dict = {}

        for etf_code, df in aligned_kline_dict.items():
            if etf_code in missing_etfs:
                # 需要补充数据的ETF
                print(f"  补充 {etf_code} 的数据...")

                missing_dates = missing_etfs[etf_code]
                existing_df = df.copy()

                # 创建缺失日期的NaN行
                missing_rows = []
                for missing_date in missing_dates:
                    # 获取相邻日期的数据结构
                    nan_row = {'trade_date': missing_date}
                    for col in existing_df.columns:
                        if col != 'trade_date':
                            nan_row[col] = np.nan
                    missing_rows.append(nan_row)

                # 添加缺失的行
                missing_df = pd.DataFrame(missing_rows)
                filled_df = pd.concat([existing_df, missing_df], ignore_index=True)

                # 按trade_date排序
                filled_df = filled_df.sort_values('trade_date').reset_index(drop=True)

                print(f"    补充了 {len(missing_dates)} 条记录")
                filled_kline_dict[etf_code] = filled_df

            else:
                # 完整的ETF，直接使用原数据
                filled_kline_dict[etf_code] = df.copy()

        print("✅ 缺失数据补充完成")
        return filled_kline_dict

    def prepare_all_data(self, start_date: str, end_date: str) -> Tuple[Dict, Dict, int]:
        """
        执行完整的数据准备流程

        Args:
            start_date: 开始日期 (YYYYMMDD)
            end_date: 结束日期 (YYYYMMDD)

        Returns:
            tuple: (final_kline_dict, etf_info_dict, final_data_count)
        """
        # 1. 加载所有ETF数据
        kline_dict, etf_info_dict = self.load_all_etf_data(start_date, end_date)

        if not kline_dict:
            raise ValueError("没有成功加载任何ETF数据")

        # 2. 按最晚上市日期对齐数据
        aligned_kline_dict, alignment_date = self.align_etf_data_by_latest_start(
            kline_dict, etf_info_dict
        )

        # 3. 分析数据一致性并补充缺失数据
        final_kline_dict, final_data_count = self.analyze_data_consistency(
            aligned_kline_dict, etf_info_dict, alignment_date
        )

        return final_kline_dict, etf_info_dict, final_data_count

