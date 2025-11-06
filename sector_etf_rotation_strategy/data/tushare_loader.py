from datetime import datetime, timedelta
import os
from pathlib import Path
from typing import Optional, Dict
import warnings
import pandas as pd
import tushare as ts
from dotenv import load_dotenv


# 加载.env文件
env_path = Path(__file__).parent / '.env'
load_dotenv(dotenv_path=env_path)


class TushareLoader:
    """
    Tushare数据加载器（简化版）
    
    核心功能：
    1. ETF 数据获取
    2. Benchmark 指数管理（默认：纳斯达克综合指数 IXIC）
    3. 数据缓存管理
    
    支持的指数：
    - 美股三大指数：纳指(IXIC)、标普500(SPX)、道琼斯(DJI)
    - A股所有指数
    
    基于tushare官方文档实现
    """
    
    # 缓存目录（相对于当前文件的位置）
    CACHE_DIR = Path(__file__).parent / ".cache"

    def __init__(self, token: Optional[str] = None):
        """
        初始化TushareLoader

        Args:
            token: Tushare API token，如果为None则从环境变量获取

        Raises:
            ValueError: 当无法获取有效token时抛出异常
        """
        # 获取token的优先级：传入参数 > 环境变量
        self.token = token or os.getenv('TUSHARE_TOKEN')

        if not self.token:
            raise ValueError(
                "Tushare token未找到。请通过以下方式之一提供token:\n"
                "1. 传入token参数\n"
                "2. 设置环境变量TUSHARE_TOKEN\n"
                "3. 在.env文件中配置TUSHARE_TOKEN"
            )

        # 初始化tushare
        ts.set_token(self.token)
        self.pro = ts.pro_api()

        # 初始化 IndexDataHelper
        from .index_data_helper import IndexDataHelper
        self._index_helper = IndexDataHelper(token=self.token)
        
        # Benchmark 相关属性
        self._benchmark_code = None
        self._benchmark_info = None
        
        # 设置默认 benchmark 为纳斯达克综合指数
        self.set_benchmark('IXIC')
        
        # 创建缓存目录
        os.makedirs(self.CACHE_DIR, exist_ok=True)

        print(f"TushareLoader初始化成功")

    def get_etf_info(self, code: str) -> Dict[str, str]:
        """
        获取国内ETF基金的基本信息
        
        Args:
            code: ETF代码（如 '513100.SH'）
        
        Returns:
            dict: ETF基本信息，包含 code, name, index_name, list_date 等字段
        
        Raises:
            ValueError: 未找到指定的ETF
            Exception: API调用失败
        
        Examples:
            >>> loader = TushareLoader()
            >>> info = loader.get_etf_info('513100.SH')
            >>> print(info['name'])
            '国泰纳斯达克100(QDII-ETF)'
        """
        try:
            df = self.pro.etf_basic(ts_code=code)
            
            if df.empty:
                raise ValueError(f"未找到ETF: {code}")
            
            return df.iloc[0].to_dict()
            
        except Exception as e:
            if isinstance(e, ValueError):
                raise
            raise Exception(f"获取ETF信息失败: {code}, 错误: {e}")

    def get_etf_daily(self,
                     code: str,
                     start_date: str,
                     end_date: str,
                     adj: str = 'qfq',
                     caching: bool = False) -> pd.DataFrame:
        """
        获取指定ETF的日线行情
        
        使用 fund_daily + fund_adj 实现前复权
        注意: 不再使用 pro_bar，因为其对ETF的前复权功能存在bug
        
        Args:
            code: ETF代码（如 '513100.SH'）
            start_date: 开始日期 (YYYYMMDD)
            end_date: 结束日期 (YYYYMMDD)
            adj: 复权类型，可选值:
                - 'qfq': 前复权（默认）
                - None: 不复权
            caching: 是否缓存数据（默认False）
        
        Returns:
            pd.DataFrame: 日线行情数据（按时间升序，trade_date 为字符串格式 YYYYMMDD）
        
        Raises:
            ValueError: 未找到数据或复权类型不支持
            Exception: API调用失败
        
        Examples:
            >>> loader = TushareLoader()
            >>> df = loader.get_etf_daily('513100.SH', '20240101', '20241010')  # 默认前复权
            >>> df_no_adj = loader.get_etf_daily('513100.SH', '20240101', '20241010', adj=None)  # 不复权
            >>> df_cached = loader.get_etf_daily('513100.SH', '20240101', '20241010', caching=True)  # 缓存数据
        """
        try:
            # 1. 获取不复权数据（使用 fund_daily 而不是 pro_bar）
            df = self.pro.fund_daily(
                ts_code=code,
                start_date=start_date,
                end_date=end_date
            )
            
            if df is None or df.empty:
                raise ValueError(f"未找到ETF数据: {code}")
            
            # 2. 获取复权因子
            adj_factors = self.pro.fund_adj(
                ts_code=code,
                start_date=start_date,
                end_date=end_date
            )
            
            if adj_factors is None or adj_factors.empty:
                raise ValueError(f"未找到复权因子数据: {code}")
            
            # 3. 合并复权因子（用于缓存）
            df_with_adj = df.merge(
                adj_factors[['trade_date', 'adj_factor']], 
                on='trade_date', 
                how='left'
            )
            
            # 4. 如果需要缓存，保存不复权数据 + adj_factor
            if caching:
                # 先进行排序和列名统一处理
                cache_df = self.post_process_ts_candlesticks(df_with_adj.copy())
                self._save_to_cache(code, cache_df, is_etf=True)
            
            # 5. 如果需要前复权，应用复权因子
            if adj == 'qfq':
                df = self._apply_qfq(df, adj_factors)
            elif adj is not None:
                raise ValueError(f"不支持的复权类型: {adj}，仅支持 'qfq' 或 None")
            else:
                # 不复权但要包含 adj_factor 列（如果没有缓存的话）
                df = df_with_adj
            
            # 6. 后处理（排序、重命名列）
            return self.post_process_ts_candlesticks(df)
            
        except Exception as e:
            if isinstance(e, ValueError):
                raise
            raise Exception(f"获取ETF日线数据失败: {code}, 错误: {e}")
    
    def _apply_qfq(self, df: pd.DataFrame, adj_factors: pd.DataFrame) -> pd.DataFrame:
        """
        对日线数据应用前复权
        
        前复权公式: 前复权价 = 不复权价 * adj_factor / adj_factor[最新日期]
        参考: tushare pro_bar 的实现逻辑
        
        Args:
            df: 不复权日线数据
            adj_factors: 复权因子数据（降序排列，最新日期在第一行）
        
        Returns:
            前复权后的日线数据
        """
        # 1. 合并复权因子
        df = df.merge(
            adj_factors[['trade_date', 'adj_factor']], 
            on='trade_date', 
            how='left'
        )
        
        # 2. 获取基准复权因子（最新日期的adj_factor）
        base_adj_factor = adj_factors.iloc[0]['adj_factor']
        
        # 3. 对价格字段进行前复权
        price_columns = ['open', 'high', 'low', 'close', 'pre_close']
        for col in price_columns:
            if col in df.columns:
                df[col] = df[col] * df['adj_factor'] / base_adj_factor
        
        # 4. 重新计算涨跌额和涨跌幅
        df['change'] = df['close'] - df['pre_close']
        df['pct_chg'] = df['change'] / df['pre_close'] * 100
        
        # 5. 删除 adj_factor 列
        df = df.drop('adj_factor', axis=1)
        
        return df
    
    def post_process_ts_candlesticks(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        处理Tushare的日线行情数据
        
        Args:
            df: Tushare的日线行情数据
        """
        # 数据处理：使用 datetime 排序，然后转回字符串
        # 1. 转换为 datetime 用于正确排序
        df['_temp_date'] = pd.to_datetime(df['trade_date'], format='%Y%m%d')
        # 2. 按时间升序排序（由远及近）
        df = df.sort_values('_temp_date').reset_index(drop=True)
        # 3. 删除临时列
        df = df.drop('_temp_date', axis=1)
        
        # 4. 统一列名：将 'vol' 重命名为 'volume' 以保持一致性
        if 'vol' in df.columns:
            df = df.rename(columns={'vol': 'volume'})

        return df
    
    def _save_to_cache(self, code: str, df: pd.DataFrame, is_etf: bool) -> None:
        """
        将数据保存到缓存（合并而非覆盖）
        
        对于ETF数据，保存不复权行情 + adj_factor
        对于Benchmark数据，保存原始行情数据（无adj_factor）
        
        Args:
            code: ETF或指数代码
            df: 要保存的数据（不复权数据）
            is_etf: 是否为ETF数据
        """
        cache_file = os.path.join(self.CACHE_DIR, f"{code}.csv")
        
        # 如果缓存文件已存在，读取并合并
        if os.path.exists(cache_file):
            try:
                existing_df = pd.read_csv(cache_file)
                # 合并数据：按 trade_date 去重，保留最新的数据
                merged_df = pd.concat([existing_df, df], ignore_index=True)
                merged_df = merged_df.drop_duplicates(subset='trade_date', keep='last')
                # 排序
                merged_df['_temp_date'] = pd.to_datetime(merged_df['trade_date'], format='%Y%m%d')
                merged_df = merged_df.sort_values('_temp_date').reset_index(drop=True)
                merged_df = merged_df.drop('_temp_date', axis=1)
                df = merged_df
            except Exception as e:
                warnings.warn(f"读取缓存文件失败，将覆盖原文件: {e}")
        
        # 保存到缓存
        df.to_csv(cache_file, index=False)
        print(f"数据已缓存至: {cache_file} (共 {len(df)} 条记录)")
    
    def _get_trade_cal(self, start_date: str, end_date: str, exchange: str) -> pd.DataFrame:
        """
        获取交易日历
        
        Args:
            start_date: 开始日期 (YYYYMMDD)
            end_date: 结束日期 (YYYYMMDD)
            exchange: 交易所代码
                - 'SSE': 上交所（A股）
                - 'SZSE': 深交所（A股）
                - 'NASDAQ': 纳斯达克（美股）
                - 'NYSE': 纽交所（美股）
        
        Returns:
            pd.DataFrame: 交易日历数据，包含 cal_date 和 is_open 字段
        """
        try:
            df = self.pro.trade_cal(
                exchange=exchange,
                start_date=start_date,
                end_date=end_date
            )
            return df
        except Exception as e:
            raise ValueError(f"获取交易日历失败: {exchange}, 错误: {e}")
    
    def _validate_cache_completeness(self, 
                                     cached_dates: list, 
                                     start_date: str, 
                                     end_date: str, 
                                     code: str) -> None:
        """
        验证缓存数据完整性（仅检查起止日期）
        
        检查策略：
        1. 判断资产类型（A股/美股）
        2. 获取对应市场的交易日历
        3. 检查 start_date 和 end_date 是否为交易日
        4. 检查缓存数据是否包含这两个交易日（如果是交易日）
        5. 如果不完整，发出警告
        
        Args:
            cached_dates: 缓存中的日期列表（字符串格式 YYYYMMDD）
            start_date: 请求的开始日期 (YYYYMMDD)
            end_date: 请求的结束日期 (YYYYMMDD)
            code: 资产代码（用于判断市场）
        """
        try:
            # 判断交易所
            if code in ['IXIC', 'SPX', 'DJI']:
                # 美股指数
                exchange = 'NASDAQ'
            elif code.endswith('.SH') or code.endswith('.SZ'):
                # A股
                exchange = 'SSE'
            else:
                # 默认使用SSE
                exchange = 'SSE'
            
            # 获取交易日历（扩展查询范围以确保包含起止日期）
            start_check = (pd.to_datetime(start_date, format='%Y%m%d') - timedelta(days=7)).strftime('%Y%m%d')
            end_check = (pd.to_datetime(end_date, format='%Y%m%d') + timedelta(days=7)).strftime('%Y%m%d')
            
            trade_cal = self._get_trade_cal(start_check, end_check, exchange)
            
            # 筛选出开市的交易日
            trade_days = trade_cal[trade_cal['is_open'] == 1]['cal_date'].tolist()
            trade_days_set = set(trade_days)
            
            # 检查起止日期
            missing_dates = []
            
            # 检查 start_date
            if start_date in trade_days_set:
                if start_date not in cached_dates:
                    missing_dates.append(start_date)
            
            # 检查 end_date
            if end_date in trade_days_set:
                if end_date not in cached_dates:
                    missing_dates.append(end_date)
            
            # 如果有缺失，发出警告
            if missing_dates:
                warnings.warn(
                    f"缓存数据不完整 ({code}): 缺少以下交易日 {missing_dates}。"
                    f"建议使用 get 方法重新获取数据。",
                    UserWarning
                )
        
        except Exception as e:
            # 交易日历验证失败时，仅发出警告，不阻止数据加载
            warnings.warn(f"交易日历验证失败: {e}", UserWarning)

    def set_benchmark(self, code: str) -> None:
        """
        设置 benchmark 指数
        
        支持的代码格式：
        - 中文简称：'纳指', '标普500', '道琼斯'
        - 英文简称：'NASDAQ100', 'S&P500'
        - 标准代码：'NDX', 'IXIC', 'SPX', 'DJI'
        - A股指数：'000001.SH', '000300.SH' 等
        
        Args:
            code: 指数代码或简称
        
        Raises:
            ValueError: 无效的指数代码
        
        Examples:
            >>> loader = TushareLoader()
            >>> loader.set_benchmark('纳指')
            >>> loader.set_benchmark('000300.SH')  # 沪深300
        """
        # 标准化代码
        normalized_code = self._index_helper.normalize_code(code)
        
        # 验证代码
        if not self._index_helper.validate_index_code(normalized_code):
            raise ValueError(f"无效的指数代码: {code}")
        
        # 获取指数信息
        self._benchmark_info = self._index_helper.get_index_info(normalized_code)
        self._benchmark_code = normalized_code
        
        print(f"Benchmark 已设置为: {self._benchmark_info['name']} ({normalized_code})")

    def get_benchmark_info(self) -> Dict[str, str]:
        """
        获取当前设置的 benchmark 指数基本信息
        
        Returns:
            dict: 包含 code, name, market 等字段的字典
        
        Raises:
            ValueError: 未设置 benchmark
        
        Examples:
            >>> loader = TushareLoader()
            >>> info = loader.get_benchmark_info()
            >>> print(info['name'])
            '纳斯达克综合指数'
        """
        if self._benchmark_code is None:
            raise ValueError("未设置 benchmark，请先调用 set_benchmark()")
        
        return {
            'code': self._benchmark_code,
            **self._benchmark_info
        }

    def get_benchmark_daily(self,
                           start_date: str,
                           end_date: str,
                           caching: bool = False) -> pd.DataFrame:
        """
        获取 benchmark 指数的日线行情
        
        Args:
            start_date: 开始日期 (YYYYMMDD)
            end_date: 结束日期 (YYYYMMDD)
            caching: 是否缓存数据（默认False）
        
        Returns:
            pd.DataFrame: 日线行情数据
        
        Raises:
            ValueError: 未设置 benchmark 或获取数据失败
        
        Examples:
            >>> loader = TushareLoader()
            >>> df = loader.get_benchmark_daily('20240101', '20241010')
            >>> print(len(df))
            >>> df_cached = loader.get_benchmark_daily('20240101', '20241010', caching=True)
        """
        if self._benchmark_code is None:
            raise ValueError("未设置 benchmark，请先调用 set_benchmark()")
        
        df = self._index_helper.get_index_daily(
            self._benchmark_code,
            start_date,
            end_date
        )
        
        # 如果需要缓存，保存数据
        if caching:
            self._save_to_cache(self._benchmark_code, df, is_etf=False)
        
        return df
    
    def load_etf_daily(self,
                      code: str,
                      start_date: str,
                      end_date: str,
                      adj: str = 'qfq') -> pd.DataFrame:
        """
        从缓存加载ETF数据
        
        Args:
            code: ETF代码（如 '513100.SH'）
            start_date: 开始日期 (YYYYMMDD)
            end_date: 结束日期 (YYYYMMDD)
            adj: 复权类型，可选值:
                - 'qfq': 前复权（默认）
                - None: 不复权
        
        Returns:
            pd.DataFrame: 日线行情数据（按时间升序）
        
        Raises:
            FileNotFoundError: 缓存文件不存在
            ValueError: 复权类型不支持
        
        Examples:
            >>> loader = TushareLoader()
            >>> # 先缓存数据
            >>> loader.get_etf_daily('513100.SH', '20240101', '20241010', caching=True)
            >>> # 从缓存加载
            >>> df = loader.load_etf_daily('513100.SH', '20240101', '20241010')
        """
        cache_file = os.path.join(self.CACHE_DIR, f"{code}.csv")
        
        # 检查缓存文件是否存在
        if not os.path.exists(cache_file):
            raise FileNotFoundError(
                f"缓存文件不存在: {cache_file}\n"
                f"请先使用 get_etf_daily(code='{code}', caching=True) 缓存数据"
            )
        
        # 读取缓存数据
        try:
            df = pd.read_csv(cache_file)
        except Exception as e:
            raise Exception(f"读取缓存文件失败: {cache_file}, 错误: {e}")
        
        # 确保 trade_date 是字符串格式
        df['trade_date'] = df['trade_date'].astype(str)
        
        # 筛选日期区间
        df_filtered = df[
            (df['trade_date'] >= start_date) & 
            (df['trade_date'] <= end_date)
        ].copy()
        
        if df_filtered.empty:
            raise ValueError(f"缓存中没有 {start_date} 到 {end_date} 区间的数据")
        
        # 验证数据完整性（仅检查起止日期）
        cached_dates = set(df_filtered['trade_date'].tolist())
        self._validate_cache_completeness(cached_dates, start_date, end_date, code)
        
        # 如果需要前复权
        if adj == 'qfq':
            # 检查是否有 adj_factor 列
            if 'adj_factor' not in df_filtered.columns:
                raise ValueError(f"缓存数据中缺少 adj_factor 列，无法进行前复权")
            
            # 获取基准复权因子（最新日期的adj_factor）
            base_adj_factor = df_filtered.iloc[-1]['adj_factor']
            
            # 应用前复权
            price_columns = ['open', 'high', 'low', 'close', 'pre_close']
            for col in price_columns:
                if col in df_filtered.columns:
                    df_filtered[col] = df_filtered[col] * df_filtered['adj_factor'] / base_adj_factor
            
            # 重新计算涨跌额和涨跌幅
            df_filtered['change'] = df_filtered['close'] - df_filtered['pre_close']
            df_filtered['pct_chg'] = df_filtered['change'] / df_filtered['pre_close'] * 100
            
            # 删除 adj_factor 列
            df_filtered = df_filtered.drop('adj_factor', axis=1)
        elif adj is not None:
            raise ValueError(f"不支持的复权类型: {adj}，仅支持 'qfq' 或 None")
        
        return df_filtered.reset_index(drop=True)
    
    def load_benchmark_daily(self,
                            start_date: str,
                            end_date: str) -> pd.DataFrame:
        """
        从缓存加载benchmark数据
        
        Args:
            start_date: 开始日期 (YYYYMMDD)
            end_date: 结束日期 (YYYYMMDD)
        
        Returns:
            pd.DataFrame: 日线行情数据
        
        Raises:
            ValueError: 未设置 benchmark
            FileNotFoundError: 缓存文件不存在
        
        Examples:
            >>> loader = TushareLoader()
            >>> # 先缓存数据
            >>> loader.get_benchmark_daily('20240101', '20241010', caching=True)
            >>> # 从缓存加载
            >>> df = loader.load_benchmark_daily('20240101', '20241010')
        """
        if self._benchmark_code is None:
            raise ValueError("未设置 benchmark，请先调用 set_benchmark()")
        
        cache_file = os.path.join(self.CACHE_DIR, f"{self._benchmark_code}.csv")
        
        # 检查缓存文件是否存在
        if not os.path.exists(cache_file):
            raise FileNotFoundError(
                f"缓存文件不存在: {cache_file}\n"
                f"请先使用 get_benchmark_daily(caching=True) 缓存数据"
            )
        
        # 读取缓存数据
        try:
            df = pd.read_csv(cache_file)
        except Exception as e:
            raise Exception(f"读取缓存文件失败: {cache_file}, 错误: {e}")
        
        # 确保 trade_date 是字符串格式
        df['trade_date'] = df['trade_date'].astype(str)
        
        # 筛选日期区间
        df_filtered = df[
            (df['trade_date'] >= start_date) & 
            (df['trade_date'] <= end_date)
        ].copy()
        
        if df_filtered.empty:
            raise ValueError(f"缓存中没有 {start_date} 到 {end_date} 区间的数据")
        
        # 验证数据完整性（仅检查起止日期）
        cached_dates = set(df_filtered['trade_date'].tolist())
        self._validate_cache_completeness(cached_dates, start_date, end_date, self._benchmark_code)
        
        return df_filtered.reset_index(drop=True)

    @staticmethod
    def format_ts_code(raw_code: str) -> str:
        """
        格式化股票/ETF代码，自动添加.SH或.SZ后缀
        
        Args:
            raw_code: 原始代码（可能带或不带后缀）
        
        Returns:
            str: 带有正确后缀的完整ts_code
        """
        if raw_code.endswith('.SH') or raw_code.endswith('.SZ'):
            # 如果已经有后缀，验证后缀是否正确
            code_part = raw_code.split('.')[0]
            if len(code_part) == 6:
                if code_part.startswith(('5', '1')):
                    # ETF代码 5开头上交所，1开头深交所
                    correct_suffix = '.SH' if code_part.startswith('5') else '.SZ'
                    if raw_code.endswith(correct_suffix):
                        return raw_code
                    else:
                        # 修正后缀
                        return code_part + correct_suffix
            return raw_code
        else:
            # 没有后缀，根据代码规则添加
            if len(raw_code) != 6:
                raise ValueError(f"无效的代码格式: {raw_code}，应为6位数字")
            
            if raw_code.startswith('5'):
                # ETF 5开头上交所
                return raw_code + '.SH'
            elif raw_code.startswith('1'):
                # ETF 1开头深交所
                return raw_code + '.SZ'
            else:
                # 其他情况默认为上交所
                return raw_code + '.SH'


if __name__ == '__main__':
    # 初始化TushareLoader
    loader = TushareLoader()

    test_etf_code = '513110.SH'
    test_date_start = (datetime.now() - timedelta(days=30)).strftime('%Y%m%d')
    test_date_end = datetime.now().strftime('%Y%m%d')
    
    print("=" * 80)
    print("TushareLoader 使用示例")
    print("=" * 80)
    
    # 示例1: 获取ETF信息
    print("\n=== 示例1: 获取ETF信息 ===")
    try:
        info = loader.get_etf_info(test_etf_code)
        print(f"ETF代码: {info['ts_code']}")
        print(f"ETF名称: {info['csname']}")
        print(f"跟踪指数: {info['index_name']}")
    except Exception as e:
        print(f"获取ETF信息失败: {e}")
    
    # 示例2: 获取ETF日线数据
    print("\n=== 示例2: 获取ETF日线数据 ===")
    try:
        df = loader.get_etf_daily(test_etf_code, test_date_start, test_date_end)
        print(f"数据条数: {len(df)}")
        print(f"日期范围: {df.iloc[0]['trade_date']} 到 {df.iloc[-1]['trade_date']}")
        print(f"\n最近3天数据:")
        print(df[['trade_date', 'close', 'pct_chg']].tail(3))
    except Exception as e:
        print(f"获取ETF数据失败: {e}")
    
    # 示例3: Benchmark（默认已设为IXIC）
    print("\n=== 示例3: Benchmark 数据 ===")
    try:
        benchmark_info = loader.get_benchmark_info()
        print(f"当前Benchmark: {benchmark_info['name']} ({benchmark_info['code']})")
        
        df = loader.get_benchmark_daily(test_date_start, test_date_end)
        print(f"Benchmark数据: {len(df)}条")
        print(f"日期范围: {df.iloc[0]['trade_date']} 到 {df.iloc[-1]['trade_date']}")
        print(f"\n最近3天数据:")
        print(df[['trade_date', 'close', 'pct_chg']].tail(3))
    except Exception as e:
        print(f"获取Benchmark数据失败: {e}")
    
    # 示例4: 切换Benchmark
    print("\n=== 示例4: 切换 Benchmark ===")
    
    # 切换到标普500
    try:
        print("\n切换到标普500:")
        loader.set_benchmark('标普500')
        info = loader.get_benchmark_info()
        print(f"  当前Benchmark: {info['name']}")
    except Exception as e:
        print(f"  切换失败: {e}")
    
    # 切换到沪深300
    try:
        print("\n切换到沪深300:")
        loader.set_benchmark('000300.SH')
        info = loader.get_benchmark_info()
        print(f"  当前Benchmark: {info['name']}")
        
        # 获取数据
        df = loader.get_benchmark_daily(test_date_start, test_date_end)
        print(f"  数据条数: {len(df)}")
    except Exception as e:
        print(f"  切换失败: {e}")
    
    # 切换回纳指
    try:
        print("\n切换回纳指:")
        loader.set_benchmark('NDX')
        info = loader.get_benchmark_info()
        print(f"  当前Benchmark: {info['name']}")
    except Exception as e:
        print(f"  切换失败: {e}")
    
    # 示例5: 数据缓存功能
    print("\n=== 示例5: 数据缓存功能 ===")
    
    # 5.1: 缓存ETF数据
    print("\n5.1 缓存ETF数据:")
    try:
        # 获取并缓存前15天的数据
        cache_start = (datetime.now() - timedelta(days=15)).strftime('%Y%m%d')
        cache_end = datetime.now().strftime('%Y%m%d')
        
        print(f"  获取并缓存数据: {cache_start} 到 {cache_end}")
        df = loader.get_etf_daily(test_etf_code, cache_start, cache_end, caching=True)
        print(f"  获取到 {len(df)} 条数据")
        
        # 再次获取并缓存前20天的数据（测试缓存合并）
        cache_start_2 = (datetime.now() - timedelta(days=20)).strftime('%Y%m%d')
        print(f"\n  获取并缓存更多数据: {cache_start_2} 到 {cache_end} (测试缓存合并)")
        df2 = loader.get_etf_daily(test_etf_code, cache_start_2, cache_end, caching=True)
        print(f"  获取到 {len(df2)} 条数据")
        
    except Exception as e:
        print(f"  缓存失败: {e}")
    
    # 5.2: 缓存Benchmark数据
    print("\n5.2 缓存Benchmark数据:")
    try:
        print(f"  获取并缓存Benchmark数据: {cache_start} 到 {cache_end}")
        df = loader.get_benchmark_daily(cache_start, cache_end, caching=True)
        print(f"  获取到 {len(df)} 条数据")
    except Exception as e:
        print(f"  缓存失败: {e}")
    
    # 示例6: 从缓存加载数据
    print("\n=== 示例6: 从缓存加载数据 ===")
    
    # 6.1: 加载ETF缓存数据
    print("\n6.1 从缓存加载ETF数据:")
    try:
        load_start = (datetime.now() - timedelta(days=10)).strftime('%Y%m%d')
        load_end = (datetime.now() - timedelta(days=5)).strftime('%Y%m%d')
        
        print(f"  从缓存加载: {load_start} 到 {load_end}")
        df = loader.load_etf_daily(test_etf_code, load_start, load_end)
        print(f"  加载成功: {len(df)} 条数据")
        print(f"  日期范围: {df.iloc[0]['trade_date']} 到 {df.iloc[-1]['trade_date']}")
    except FileNotFoundError as e:
        print(f"  文件不存在: {e}")
    except Exception as e:
        print(f"  加载失败: {e}")
    
    # 6.2: 加载Benchmark缓存数据
    print("\n6.2 从缓存加载Benchmark数据:")
    try:
        print(f"  从缓存加载: {load_start} 到 {load_end}")
        df = loader.load_benchmark_daily(load_start, load_end)
        print(f"  加载成功: {len(df)} 条数据")
        print(f"  日期范围: {df.iloc[0]['trade_date']} 到 {df.iloc[-1]['trade_date']}")
    except FileNotFoundError as e:
        print(f"  文件不存在: {e}")
    except Exception as e:
        print(f"  加载失败: {e}")
    
    # 6.3: 测试数据完整性验证（尝试加载超出缓存范围的数据）
    print("\n6.3 测试数据完整性验证:")
    try:
        future_start = (datetime.now() - timedelta(days=25)).strftime('%Y%m%d')
        future_end = (datetime.now() - timedelta(days=23)).strftime('%Y%m%d')
        
        print(f"  尝试加载超出缓存范围的数据: {future_start} 到 {future_end}")
        df = loader.load_etf_daily(test_etf_code, future_start, future_end)
        print(f"  加载成功: {len(df)} 条数据（可能会有警告）")
    except ValueError as e:
        print(f"  数据不完整: {e}")
    except Exception as e:
        print(f"  加载失败: {e}")
    
    print("\n" + "=" * 80)
    print("示例完成")
    print("=" * 80)
