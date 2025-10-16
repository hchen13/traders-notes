from datetime import datetime, timedelta
import os
from typing import Optional, Dict
import pandas as pd
import tushare as ts
from dotenv import load_dotenv


load_dotenv()


class TushareLoader:
    """
    Tushare数据加载器（简化版）
    
    核心功能：
    1. ETF 数据获取
    2. Benchmark 指数管理（默认：纳斯达克综合指数 IXIC）
    
    支持的指数：
    - 美股三大指数：纳指(IXIC)、标普500(SPX)、道琼斯(DJI)
    - A股所有指数
    
    基于tushare官方文档实现
    """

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
                     adj: str = 'qfq') -> pd.DataFrame:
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
        
        Returns:
            pd.DataFrame: 日线行情数据（按时间升序，trade_date 为字符串格式 YYYYMMDD）
        
        Raises:
            ValueError: 未找到数据或复权类型不支持
            Exception: API调用失败
        
        Examples:
            >>> loader = TushareLoader()
            >>> df = loader.get_etf_daily('513100.SH', '20240101', '20241010')  # 默认前复权
            >>> df_no_adj = loader.get_etf_daily('513100.SH', '20240101', '20241010', adj=None)  # 不复权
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
            
            # 2. 如果需要前复权，获取复权因子并计算
            if adj == 'qfq':
                adj_factors = self.pro.fund_adj(
                    ts_code=code,
                    start_date=start_date,
                    end_date=end_date
                )
                
                if adj_factors is None or adj_factors.empty:
                    raise ValueError(f"未找到复权因子数据: {code}")
                
                df = self._apply_qfq(df, adj_factors)
            elif adj is not None:
                raise ValueError(f"不支持的复权类型: {adj}，仅支持 'qfq' 或 None")
            
            # 3. 后处理（排序、重命名列）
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
                           end_date: str) -> pd.DataFrame:
        """
        获取 benchmark 指数的日线行情
        
        Args:
            start_date: 开始日期 (YYYYMMDD)
            end_date: 结束日期 (YYYYMMDD)
        
        Returns:
            pd.DataFrame: 日线行情数据
        
        Raises:
            ValueError: 未设置 benchmark 或获取数据失败
        
        Examples:
            >>> loader = TushareLoader()
            >>> df = loader.get_benchmark_daily('20240101', '20241010')
            >>> print(len(df))
        """
        if self._benchmark_code is None:
            raise ValueError("未设置 benchmark，请先调用 set_benchmark()")
        
        return self._index_helper.get_index_daily(
            self._benchmark_code,
            start_date,
            end_date
        )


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
    
    print("\n" + "=" * 80)
    print("示例完成")
    print("=" * 80)
