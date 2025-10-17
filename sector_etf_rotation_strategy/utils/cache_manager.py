"""
数据缓存管理器

支持 ETF 和 Benchmark 的完整历史数据滚动获取和缓存
"""

from datetime import datetime, timedelta
from pathlib import Path
from typing import Tuple, List, Dict, Optional
import os
import pandas as pd
from tqdm import tqdm
import warnings

from ..data.tushare_loader import TushareLoader


class CacheManager:
    """
    数据缓存管理器
    
    功能：
    1. 按2000天分段滚动获取数据
    2. 自动检测起始时间（直到获取不到数据）
    3. 支持增量更新
    4. 提供进度条反馈
    """
    
    # 单次获取最大天数（Tushare 日线最多2000行）
    SEGMENT_DAYS = 2000
    
    def __init__(self, data_loader: TushareLoader):
        """
        初始化缓存管理器
        
        Args:
            data_loader: TushareLoader 实例
        """
        self.loader = data_loader
        self.cache_dir = self.loader.CACHE_DIR
    
    def _get_cached_date_range(self, code: str, is_etf: bool) -> Tuple[Optional[str], Optional[str]]:
        """
        获取缓存文件中已有的日期范围
        
        Args:
            code: ETF 或指数代码
            is_etf: 是否为 ETF（用于错误提示）
        
        Returns:
            (最早日期, 最晚日期) 或 (None, None) 如果无缓存
        """
        cache_file = os.path.join(self.cache_dir, f"{code}.csv")
        
        if not os.path.exists(cache_file):
            return None, None
        
        try:
            df = pd.read_csv(cache_file)
            if df.empty:
                return None, None
            
            # 转换 trade_date 为日期格式排序
            df['_temp_date'] = pd.to_datetime(df['trade_date'], format='%Y%m%d')
            min_date = df['_temp_date'].min()
            max_date = df['_temp_date'].max()
            
            return min_date.strftime('%Y%m%d'), max_date.strftime('%Y%m%d')
        except Exception as e:
            warnings.warn(f"读取缓存文件失败 ({code}): {e}")
            return None, None
    
    def _fetch_segment(self, code: str, start_date: str, end_date: str, is_etf: bool) -> Tuple[Optional[pd.DataFrame], int]:
        """
        单次获取数据（2000天内）
        
        Args:
            code: ETF 或指数代码
            start_date: 开始日期 (YYYYMMDD)
            end_date: 结束日期 (YYYYMMDD)
            is_etf: 是否为 ETF
        
        Returns:
            (数据, 获取到的行数) 或 (None, 0) 如果获取失败
            
        注意：对于ETF，返回的是不复权数据 + adj_factor（用于缓存）
             对于Benchmark，返回的是原始行情数据
        """
        try:
            if is_etf:
                # 对于ETF，需要获取不复权数据 + adj_factor（用于缓存）
                # 直接调用内部的获取逻辑来获取原始不复权数据
                df = self.loader.pro.fund_daily(
                    ts_code=code,
                    start_date=start_date,
                    end_date=end_date
                )
                
                if df is None or df.empty:
                    return None, 0
                
                # 获取复权因子
                adj_factors = self.loader.pro.fund_adj(
                    ts_code=code,
                    start_date=start_date,
                    end_date=end_date
                )
                
                if adj_factors is None or adj_factors.empty:
                    return None, 0
                
                # 合并复权因子
                df = df.merge(
                    adj_factors[['trade_date', 'adj_factor']], 
                    on='trade_date', 
                    how='left'
                )
                
                # 进行后处理（排序、列名统一）
                df = self.loader.post_process_ts_candlesticks(df)
                
                return df, len(df)
            else:
                # 对于 benchmark，需要临时设置
                old_code = self.loader._benchmark_code
                try:
                    self.loader.set_benchmark(code)
                    df = self.loader.get_benchmark_daily(start_date, end_date, caching=False)
                finally:
                    # 恢复原 benchmark
                    if old_code:
                        self.loader.set_benchmark(old_code)
                
                if df is None or df.empty:
                    return None, 0
                
                return df, len(df)
        
        except Exception as e:
            warnings.warn(f"获取数据失败 ({code}, {start_date}-{end_date}): {e}")
            return None, 0
    
    def cache_etf_history(self, code: str, show_progress: bool = True, force: bool = False) -> Dict:
        """
        缓存单个 ETF 的完整历史
        
        滚动获取直到获取不到数据为止
        
        Args:
            code: ETF 代码
            show_progress: 是否显示进度
            force: 是否强制重新缓存（忽略已有缓存）
        
        Returns:
            {
                'code': ETF代码,
                'total_records': 总记录数,
                'date_range': (起始日期, 结束日期),
                'status': 'success' 或 'partial',
                'error': 错误信息（如果有）
            }
        """
        result = {
            'code': code,
            'total_records': 0,
            'date_range': (None, None),
            'status': 'success',
            'error': None
        }
        
        try:
            # 获取已缓存的日期范围
            cached_min, cached_max = self._get_cached_date_range(code, is_etf=True)
            
            if not force and cached_min and cached_max:
                # 增量更新模式：从缓存最新日期的下一天开始
                end_date = datetime.now()
                start_date = datetime.strptime(cached_max, '%Y%m%d') + timedelta(days=1)
                
                # 如果已经是最新数据，无需更新
                if start_date > end_date:
                    df = pd.read_csv(os.path.join(self.cache_dir, f"{code}.csv"))
                    result['total_records'] = len(df)
                    result['date_range'] = (cached_min, cached_max)
                    result['status'] = 'uptodate'
                    return result
                
                # 补充新数据
                start_str = start_date.strftime('%Y%m%d')
                end_str = end_date.strftime('%Y%m%d')
                
                df_new, rows = self._fetch_segment(code, start_str, end_str, is_etf=True)
                if df_new is not None and rows > 0:
                    self.loader._save_to_cache(code, df_new, is_etf=True)
            else:
                # 全量获取模式：从今天往前倒推
                current_end = datetime.now()
                all_records = 0
                earliest_date = None
                
                with tqdm(disable=not show_progress, desc=f"缓存 {code}", unit="段") as pbar:
                    consecutive_empty_segments = 0
                    max_empty_segments = 2  # 允许最多连续2个空段再停止
                    
                    while True:
                        # 计算日期范围（往前倒推2000天）
                        segment_start = current_end - timedelta(days=self.SEGMENT_DAYS)
                        
                        start_str = segment_start.strftime('%Y%m%d')
                        end_str = current_end.strftime('%Y%m%d')
                        
                        # 获取数据
                        df, rows = self._fetch_segment(code, start_str, end_str, is_etf=True)
                        
                        if df is None or rows == 0:
                            # 获取不到数据
                            consecutive_empty_segments += 1
                            
                            if consecutive_empty_segments >= max_empty_segments:
                                # 连续2个空段，说明已到最早期
                                break
                            else:
                                # 继续向前倒推，可能是时间段的节假日导致无数据
                                current_end = segment_start - timedelta(days=1)
                                pbar.update(1)
                                continue
                        else:
                            # 成功获取数据，重置计数器
                            consecutive_empty_segments = 0
                        
                        # 保存到缓存
                        self.loader._save_to_cache(code, df, is_etf=True)
                        all_records += rows
                        earliest_date = df['trade_date'].min()
                        
                        pbar.update(1)
                        
                        # 向前倒推（无论是否获取到完整的2000天）
                        current_end = segment_start - timedelta(days=1)
                
                # 获取最终的缓存范围
                cached_min, cached_max = self._get_cached_date_range(code, is_etf=True)
                result['total_records'] = all_records
                result['date_range'] = (cached_min, cached_max)
        
        except Exception as e:
            result['status'] = 'error'
            result['error'] = str(e)
        
        return result
    
    def cache_benchmark_history(self, benchmark_code: str, show_progress: bool = True, force: bool = False) -> Dict:
        """
        缓存单个 Benchmark 的完整历史
        
        Args:
            benchmark_code: Benchmark 代码（如 'IXIC'）
            show_progress: 是否显示进度
            force: 是否强制重新缓存
        
        Returns:
            与 cache_etf_history 返回值相同
        """
        result = {
            'code': benchmark_code,
            'total_records': 0,
            'date_range': (None, None),
            'status': 'success',
            'error': None
        }
        
        try:
            # 获取已缓存的日期范围
            cached_min, cached_max = self._get_cached_date_range(benchmark_code, is_etf=False)
            
            if not force and cached_min and cached_max:
                # 增量更新模式
                end_date = datetime.now()
                start_date = datetime.strptime(cached_max, '%Y%m%d') + timedelta(days=1)
                
                if start_date > end_date:
                    result['total_records'] = len(pd.read_csv(os.path.join(self.cache_dir, f"{benchmark_code}.csv")))
                    result['date_range'] = (cached_min, cached_max)
                    result['status'] = 'uptodate'
                    return result
                
                start_str = start_date.strftime('%Y%m%d')
                end_str = end_date.strftime('%Y%m%d')
                
                df_new, rows = self._fetch_segment(benchmark_code, start_str, end_str, is_etf=False)
                if df_new is not None and rows > 0:
                    self.loader._save_to_cache(benchmark_code, df_new, is_etf=False)
            else:
                # 全量获取模式
                current_end = datetime.now()
                all_records = 0
                
                with tqdm(disable=not show_progress, desc=f"缓存 {benchmark_code}", unit="段") as pbar:
                    consecutive_empty_segments = 0
                    max_empty_segments = 2  # 允许最多连续2个空段再停止
                    
                    while True:
                        segment_start = current_end - timedelta(days=self.SEGMENT_DAYS)
                        
                        start_str = segment_start.strftime('%Y%m%d')
                        end_str = current_end.strftime('%Y%m%d')
                        
                        df, rows = self._fetch_segment(benchmark_code, start_str, end_str, is_etf=False)
                        
                        if df is None or rows == 0:
                            # 获取不到数据
                            consecutive_empty_segments += 1
                            
                            if consecutive_empty_segments >= max_empty_segments:
                                # 连续2个空段，说明已到最早期
                                break
                            else:
                                # 继续向前倒推
                                current_end = segment_start - timedelta(days=1)
                                pbar.update(1)
                                continue
                        else:
                            # 成功获取数据，重置计数器
                            consecutive_empty_segments = 0
                        
                        self.loader._save_to_cache(benchmark_code, df, is_etf=False)
                        all_records += rows
                        
                        pbar.update(1)
                        
                        # 向前倒推（无论是否获取到完整的2000天）
                        current_end = segment_start - timedelta(days=1)
                
                cached_min, cached_max = self._get_cached_date_range(benchmark_code, is_etf=False)
                result['total_records'] = all_records
                result['date_range'] = (cached_min, cached_max)
        
        except Exception as e:
            result['status'] = 'error'
            result['error'] = str(e)
        
        return result
    
    def cache_etf_pool(self, etf_codes: List[str], show_progress: bool = True, force: bool = False) -> Dict[str, Dict]:
        """
        批量缓存多个 ETF
        
        Args:
            etf_codes: ETF 代码列表
            show_progress: 是否显示进度条
            force: 是否强制重新缓存
        
        Returns:
            {
                code1: {缓存结果},
                code2: {缓存结果},
                ...
            }
        """
        results = {}
        
        iterator = tqdm(etf_codes, desc="缓存ETF池", disable=not show_progress) if show_progress else etf_codes
        
        for code in iterator:
            result = self.cache_etf_history(code, show_progress=False, force=force)
            results[code] = result
            
            if show_progress:
                status_icon = '✓' if result['status'] == 'success' else '⚠' if result['status'] == 'error' else '↑'
                iterator.set_description(f"缓存ETF池 {status_icon}")
        
        return results
