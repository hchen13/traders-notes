"""
指数数据获取辅助工具

支持 A 股指数和美股三大指数的统一数据获取
"""
import os
from typing import Optional, Dict
import pandas as pd
import tushare as ts
from dotenv import load_dotenv

load_dotenv(override=True)


class IndexDataHelper:
    """
    指数数据获取辅助类
    
    功能：
    1. 代码标准化和验证
    2. 统一获取 A 股和美股指数数据
    3. 支持多种代码格式输入
    """
    
    # 代码映射字典
    CODE_MAPPING = {
        # 纳斯达克综合指数
        '纳指': 'IXIC',
        'NASDAQ': 'IXIC',
        'NASDAQ100': 'IXIC',
        'NDX': 'IXIC',
        'IXIC': 'IXIC',
        'nasdaq': 'IXIC',
        'ndx': 'IXIC',
        
        # 标普500指数
        '标普500': 'SPX',
        '标普': 'SPX',
        'S&P500': 'SPX',
        'S&P': 'SPX',
        'SPX': 'SPX',
        'spx': 'SPX',
        
        # 道琼斯工业指数
        '道琼斯': 'DJI',
        '道指': 'DJI',
        'DJI': 'DJI',
        'DOW': 'DJI',
        'dji': 'DJI',
        'dow': 'DJI',
    }
    
    # 美股指数信息
    US_INDICES = {
        'IXIC': {
            'name': '纳斯达克综合指数',
            'name_en': 'NASDAQ Composite',
            'market': 'US'
        },
        'SPX': {
            'name': '标普500指数',
            'name_en': 'S&P 500',
            'market': 'US'
        },
        'DJI': {
            'name': '道琼斯工业指数',
            'name_en': 'Dow Jones Industrial',
            'market': 'US'
        },
    }
    
    def __init__(self, token: Optional[str] = None):
        """
        初始化 IndexDataHelper
        
        Args:
            token: Tushare API token
        """
        self.token = token or os.getenv('TUSHARE_TOKEN')
        if not self.token:
            raise ValueError("请设置 TUSHARE_TOKEN 环境变量")
        
        ts.set_token(self.token)
        self.pro = ts.pro_api()
    
    def normalize_code(self, code: str) -> str:
        """
        标准化指数代码
        
        支持中文简称、英文简称、标准代码等多种格式
        如果不在映射表中，假定为 A 股指数代码，直接返回
        
        Args:
            code: 原始代码
            
        Returns:
            str: 标准化后的代码
            
        Examples:
            >>> normalize_code('纳指')
            'IXIC'
            >>> normalize_code('000300.SH')
            '000300.SH'
        """
        # 去除首尾空格
        code = code.strip()
        
        # 检查是否在映射表中
        if code in self.CODE_MAPPING:
            return self.CODE_MAPPING[code]
        
        # 假定为 A 股指数代码，直接返回
        return code
    
    def validate_index_code(self, code: str) -> bool:
        """
        验证指数代码是否有效
        
        Args:
            code: 标准化后的指数代码
            
        Returns:
            bool: 代码是否有效
        """
        # 检查是否为美股指数
        if code in self.US_INDICES:
            return True
        
        # 检查是否为 A 股指数
        try:
            df = self.pro.index_basic(ts_code=code)
            return not df.empty
        except Exception:
            return False
    
    def get_index_info(self, code: str) -> Dict[str, str]:
        """
        获取指数基本信息
        
        Args:
            code: 标准化后的指数代码
            
        Returns:
            dict: 指数信息 {name, market, ...}
            
        Raises:
            ValueError: 无效的指数代码
        """
        # 美股指数
        if code in self.US_INDICES:
            return self.US_INDICES[code].copy()
        
        # A 股指数
        try:
            df = self.pro.index_basic(ts_code=code)
            if df.empty:
                raise ValueError(f"未找到指数: {code}")
            
            row = df.iloc[0]
            return {
                'name': row['name'],
                'market': row['market'] if 'market' in row else 'CN',
                'publisher': row['publisher'] if 'publisher' in row else '',
            }
        except Exception as e:
            raise ValueError(f"获取指数信息失败: {code}, 错误: {e}")
    
    def get_index_daily(self,
                       code: str,
                       start_date: str,
                       end_date: str) -> pd.DataFrame:
        """
        获取指数日线行情数据
        
        Args:
            code: 标准化后的指数代码
            start_date: 开始日期 (YYYYMMDD)
            end_date: 结束日期 (YYYYMMDD)
            
        Returns:
            pd.DataFrame: 日线行情数据
            
        Raises:
            ValueError: 获取数据失败
        """
        # 美股指数
        if code in self.US_INDICES:
            return self._get_us_index_daily(code, start_date, end_date)
        
        # A 股指数
        return self._get_cn_index_daily(code, start_date, end_date)
    
    def _get_us_index_daily(self,
                           code: str,
                           start_date: str,
                           end_date: str) -> pd.DataFrame:
        """
        获取美股指数日线数据
        
        使用 index_global 接口
        注意: 返回数据按时间升序排列（由远及近），trade_date 保持字符串格式
        """
        try:
            df = self.pro.index_global(
                ts_code=code,
                start_date=start_date,
                end_date=end_date
            )
            
            if df is None or df.empty:
                raise ValueError(f"未找到美股指数数据: {code}")
            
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
            
        except Exception as e:
            raise ValueError(f"获取美股指数数据失败: {code}, 错误: {e}")
    
    def _get_cn_index_daily(self,
                           code: str,
                           start_date: str,
                           end_date: str) -> pd.DataFrame:
        """
        获取 A 股指数日线数据
        
        使用 pro_bar 接口，asset='I'
        参考: https://tushare.pro/document/2?doc_id=109
        注意: pro_bar 返回数据由近及远，本方法统一返回由远及近（按时间升序），trade_date 保持字符串格式
        """
        try:
            df = ts.pro_bar(
                ts_code=code,
                asset='I',  # 指数
                start_date=start_date,
                end_date=end_date
            )
            
            if df is None or df.empty:
                raise ValueError(f"未找到 A 股指数数据: {code}")
            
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
            
        except Exception as e:
            raise ValueError(f"获取 A 股指数数据失败: {code}, 错误: {e}")
    
    def is_us_index(self, code: str) -> bool:
        """
        判断是否为美股指数
        
        Args:
            code: 指数代码
            
        Returns:
            bool: 是否为美股指数
        """
        return code in self.US_INDICES


if __name__ == '__main__':
    # 测试代码
    helper = IndexDataHelper()
    
    print("=" * 80)
    print("IndexDataHelper 测试")
    print("=" * 80)
    
    # 测试代码标准化
    print("\n1. 代码标准化测试:")
    test_codes = ['纳指', 'NDX', 'IXIC', '标普500', 'SPX', '000300.SH']
    for code in test_codes:
        normalized = helper.normalize_code(code)
        print(f"  {code:15s} -> {normalized}")
    
    # 测试代码验证
    print("\n2. 代码验证测试:")
    test_codes = ['IXIC', 'SPX', 'DJI', '000300.SH', '000001.SH', 'INVALID']
    for code in test_codes:
        is_valid = helper.validate_index_code(code)
        print(f"  {code:15s} -> {'✓ 有效' if is_valid else '✗ 无效'}")
    
    # 测试获取指数信息
    print("\n3. 获取指数信息测试:")
    test_codes = ['IXIC', 'SPX', '000300.SH']
    for code in test_codes:
        try:
            info = helper.get_index_info(code)
            print(f"  {code}: {info['name']}")
        except Exception as e:
            print(f"  {code}: 失败 - {e}")
    
    # 测试获取数据
    print("\n4. 获取指数数据测试:")
    test_codes = ['IXIC', '000300.SH']
    for code in test_codes:
        try:
            df = helper.get_index_daily(code, '20240101', '20240110')
            print(f"  {code}: 成功，{len(df)} 条数据")
        except Exception as e:
            print(f"  {code}: 失败 - {e}")
    
    print("\n" + "=" * 80)
    print("测试完成")
    print("=" * 80)

