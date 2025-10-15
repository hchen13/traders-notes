"""
可视化引擎交互式测试

使用真实数据逐项展示可视化功能，并获取用户确认。
"""

import sys
import os
from pathlib import Path
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
import argparse

# 添加项目路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from visualization.visualization_engine import VisualizationEngine
from data.tushare_loader import TushareLoader
from modules.rsrs_scorer import RsrsScorer
from sklearn.linear_model import LinearRegression


class InteractiveTest:
    """交互式测试类"""
    
    def __init__(self, etf_code="513110.SH", test_date=None, period_days=300, auto_confirm=False):
        """
        初始化测试环境
        
        Args:
            etf_code: 测试ETF代码（默认：513110.SH 纳斯达克100ETF）
            test_date: 测试结束日期（格式：YYYYMMDD，默认：今天）
            period_days: 测试周期天数（默认：300天）
            auto_confirm: 是否自动确认所有测试（非交互模式）
        """
        self.vis_engine = VisualizationEngine(theme="light")
        self.loader = None
        self.test_results = {}
        self.auto_confirm = auto_confirm
        self.etf_code = etf_code
        
        # 计算日期范围
        if test_date:
            self.end_date = test_date
            end_dt = datetime.strptime(test_date, "%Y%m%d")
        else:
            end_dt = datetime.now()
            self.end_date = end_dt.strftime("%Y%m%d")
        
        start_dt = end_dt - timedelta(days=period_days)
        self.start_date = start_dt.strftime("%Y%m%d")
        self.period_days = period_days
        
        # 指数数据需要更长的历史（用于RSRS计算）
        index_start_dt = end_dt - timedelta(days=period_days + 400)
        self.index_start_date = index_start_dt.strftime("%Y%m%d")
        
    def setup_data_loader(self):
        """设置数据加载器"""
        print("\n" + "="*70)
        print("欢迎使用可视化引擎交互式测试")
        print("="*70)
        print(f"\n测试参数：")
        print(f"  - ETF标的: {self.etf_code}")
        print(f"  - 测试周期: {self.period_days} 天")
        print(f"  - 开始日期: {self.start_date}")
        print(f"  - 结束日期: {self.end_date}")
        
        # 从环境变量获取token
        token = os.environ.get('TUSHARE_TOKEN', '')
        
        if token:
            try:
                self.loader = TushareLoader(token=token)
                print("\n✅ Tushare连接成功！")
                return True
            except Exception as e:
                print(f"\n❌ Tushare连接失败: {e}")
                print("将使用演示数据...")
                return False
        else:
            print("\n⚠️  未找到TUSHARE_TOKEN环境变量")
            print("将使用演示数据...")
            return False
            
    def get_real_etf_data(self):
        """获取真实ETF数据"""
        if self.loader:
            try:
                print(f"\n正在获取真实ETF数据（{self.etf_code}）...")
                print(f"  日期范围: {self.start_date} - {self.end_date}")
                df = self.loader.get_etf_daily(
                    code=self.etf_code,
                    start_date=self.start_date,
                    end_date=self.end_date
                )
                if df is not None and len(df) > 0:
                    print(f"✅ 成功获取 {len(df)} 天的数据")
                    return df
                else:
                    print(f"❌ 未获取到数据")
            except Exception as e:
                print(f"❌ 获取数据失败: {e}")
        
        # 返回演示数据
        return self.generate_demo_data(days=self.period_days)
    
    def get_real_index_data(self):
        """获取真实指数数据（用于RSRS分析）"""
        if self.loader:
            try:
                print("\n正在获取真实指数数据（000300.SH 沪深300）...")
                print(f"  日期范围: {self.index_start_date} - {self.end_date}")
                # 设置benchmark为沪深300
                self.loader.set_benchmark("000300.SH")
                df = self.loader.get_benchmark_daily(
                    start_date=self.index_start_date,
                    end_date=self.end_date
                )
                if df is not None and len(df) > 0:
                    print(f"✅ 成功获取 {len(df)} 天的数据")
                    return df
                else:
                    print(f"❌ 未获取到数据")
            except Exception as e:
                print(f"❌ 获取数据失败: {e}")
        
        # 返回演示数据（RSRS需要更多历史数据）
        return self.generate_demo_data(days=self.period_days + 400)
    
    def generate_demo_data(self, days=250):
        """生成演示数据"""
        print(f"生成 {days} 天的演示数据...")
        dates = pd.date_range(end=pd.Timestamp.now(), periods=days, freq='D')
        np.random.seed(42)
        
        close_prices = 100 * np.exp(np.cumsum(np.random.randn(days) * 0.015))
        
        data = pd.DataFrame({
            'open': close_prices * (1 + np.random.randn(days) * 0.01),
            'high': close_prices * (1 + abs(np.random.randn(days)) * 0.02),
            'low': close_prices * (1 - abs(np.random.randn(days)) * 0.02),
            'close': close_prices,
            'volume': np.random.randint(1000000, 10000000, days)
        }, index=dates)
        
        # 确保high是最高，low是最低
        data['high'] = data[['open', 'close', 'high']].max(axis=1)
        data['low'] = data[['open', 'close', 'low']].min(axis=1)
        
        return data
    
    def ask_user_confirmation(self, test_name):
        """询问用户测试是否通过"""
        print(f"\n{'='*70}")
        print(f"测试项: {test_name}")
        print(f"{'='*70}")
        
        if self.auto_confirm:
            print("\n自动确认模式：自动标记为通过")
            result = "✅ 通过（自动）"
            self.test_results[test_name] = result
            print(f"\n记录结果: {result}")
            return True
        
        print("\n图表已在浏览器中打开，请查看并确认...")
        print("\n该功能是否正常工作？")
        print("  y - 通过")
        print("  n - 失败")
        print("  s - 跳过")
        
        while True:
            try:
                response = input("\n请选择 (y/n/s): ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                print("\n\n用户中断，标记为跳过")
                response = 's'
            
            if response in ['y', 'n', 's']:
                if response == 'y':
                    result = "✅ 通过"
                elif response == 'n':
                    result = "❌ 失败"
                    try:
                        reason = input("请描述失败原因: ").strip()
                        result += f" - {reason}"
                    except (EOFError, KeyboardInterrupt):
                        pass
                else:
                    result = "⏭️  跳过"
                
                self.test_results[test_name] = result
                print(f"\n记录结果: {result}")
                return response == 'y'
            else:
                print("无效输入，请输入 y/n/s")
    
    def test_1_basic_candlestick(self, etf_data):
        """测试1: 基础K线图"""
        print("\n\n" + "="*70)
        print("测试 1/7: 基础K线图（带成交量）")
        print("="*70)
        print("\n功能说明：")
        print("- 显示ETF的K线图（红涨绿跌）")
        print("- 显示成交量柱状图")
        print("- 支持缩放、平移、hover信息")
        print("- 日期范围选择器")
        
        if not self.auto_confirm:
            try:
                input("\n按Enter开始生成图表...")
            except (EOFError, KeyboardInterrupt):
                pass
        
        fig = self.vis_engine.create_candlestick_chart(
            etf_data=etf_data,
            etf_name=f"ETF ({self.etf_code})" if self.loader else "演示ETF",
            show_volume=True
        )
        
        fig.show()
        return self.ask_user_confirmation("1. 基础K线图")
    
    def test_2_candlestick_with_ma(self, etf_data):
        """测试2: K线图+均线"""
        print("\n\n" + "="*70)
        print("测试 2/7: K线图 + 均线")
        print("="*70)
        print("\n功能说明：")
        print("- 在K线图上叠加5日、10日、20日均线")
        print("- 不同颜色区分不同周期")
        print("- 均线可以帮助识别趋势")
        
        if not self.auto_confirm:
            try:
                input("\n按Enter开始生成图表...")
            except (EOFError, KeyboardInterrupt):
                pass
        
        fig = self.vis_engine.create_candlestick_chart(
            etf_data=etf_data,
            etf_name=f"ETF ({self.etf_code})" if self.loader else "演示ETF",
            show_volume=True,
            ma_periods=[5, 10, 20]
        )
        
        fig.show()
        return self.ask_user_confirmation("2. K线图+均线")
    
    def test_3_candlestick_with_regression(self, etf_data):
        """测试3: K线图+动量回归线"""
        print("\n\n" + "="*70)
        print("测试 3/7: K线图 + 动量回归线")
        print("="*70)
        print("\n功能说明：")
        print("- 显示20日动量回归线")
        print("- 蓝色表示上升趋势，红色表示下降趋势")
        print("- 左上角显示斜率、R²和动量得分")
        print("- 这是策略的核心技术指标")
        
        if not self.auto_confirm:
            try:
                input("\n按Enter开始生成图表...")
            except (EOFError, KeyboardInterrupt):
                pass
        
        fig = self.vis_engine.create_candlestick_chart(
            etf_data=etf_data,
            etf_name=f"ETF ({self.etf_code})" if self.loader else "演示ETF",
            show_volume=True,
            show_regression=True,
            regression_window=20
        )
        
        fig.show()
        return self.ask_user_confirmation("3. K线图+动量回归线")
    
    def test_4_multi_etf_normalized(self, etf_data):
        """测试4: 多ETF归一化对比"""
        print("\n\n" + "="*70)
        print("测试 4/7: 多ETF归一化对比")
        print("="*70)
        print("\n功能说明：")
        print("- 同时显示多个ETF的价格走势")
        print("- 所有ETF起点归一化为100")
        print("- 便于比较不同ETF的相对表现")
        print("- 注意：这里用同一ETF的副本演示效果")
        
        if not self.auto_confirm:
            try:
                input("\n按Enter开始生成图表...")
            except (EOFError, KeyboardInterrupt):
                pass
        
        # 创建多个ETF数据（演示用，创建不同趋势）
        etf_data_2 = etf_data.copy()
        etf_data_3 = etf_data.copy()
        
        # 为不同ETF添加不同的趋势
        price_cols = ['open', 'high', 'low', 'close']
        n = len(etf_data)
        
        # ETF 2: 上升趋势
        trend_2 = np.linspace(1.0, 1.15, n)
        for col in price_cols:
            if col in etf_data_2.columns:
                etf_data_2[col] = etf_data_2[col] * trend_2
        
        # ETF 3: 下降趋势  
        trend_3 = np.linspace(1.0, 0.85, n)
        for col in price_cols:
            if col in etf_data_3.columns:
                etf_data_3[col] = etf_data_3[col] * trend_3
        
        etf_dict = {
            f"{self.etf_code} (原始)": etf_data,
            f"{self.etf_code} (上升15%)": etf_data_2,
            f"{self.etf_code} (下降15%)": etf_data_3
        }
        
        fig = self.vis_engine.create_multi_etf_comparison(
            etf_data_dict=etf_dict,
            mode="normalized"
        )
        
        fig.show()
        return self.ask_user_confirmation("4. 多ETF归一化对比")
    
    def test_5_multi_etf_grid(self, etf_data):
        """测试5: 多ETF网格布局"""
        print("\n\n" + "="*70)
        print("测试 5/7: 多ETF网格布局")
        print("="*70)
        print("\n功能说明：")
        print("- 每个ETF有独立的K线图")
        print("- 网格布局同屏展示")
        print("- 所有子图的X轴同步缩放")
        print("- 适合详细对比多个ETF")
        
        if not self.auto_confirm:
            try:
                input("\n按Enter开始生成图表...")
            except (EOFError, KeyboardInterrupt):
                pass
        
        # 获取不同的真实ETF数据（同一时间段）
        etf_dict = {}
        
        # 常见的几个ETF用于对比
        test_etfs = [
            ("513110.SH", "纳指ETF"),
            ("159819.SZ", "恒生科技ETF"),
            ("513050.SH", "中概互联ETF"),
            ("510300.SH", "沪深300ETF")
        ]
        
        print(f"\n正在获取多个ETF数据（{self.start_date} - {self.end_date}）...")
        
        for etf_code, etf_name in test_etfs[:4]:  # 最多取4个
            try:
                data = self.loader.get_etf_daily(
                    code=etf_code,
                    start_date=self.start_date,
                    end_date=self.end_date
                )
                if data is not None and len(data) > 0:
                    etf_dict[f"{etf_name}({etf_code})"] = data
                    print(f"  ✅ {etf_name}: {len(data)} 天")
                    if len(etf_dict) >= 4:  # 最多4个
                        break
            except Exception as e:
                print(f"  ⚠️ {etf_name}: 获取失败，跳过")
                continue
        
        # 如果获取失败，使用demo数据
        if len(etf_dict) < 2:
            print("  ⚠️ 真实数据获取不足，使用演示数据...")
            mid_point = len(etf_data) // 2
            overlap = min(50, mid_point // 2)
            etf_dict = {
                f"{self.etf_code} (前半段)": etf_data.iloc[:mid_point+overlap],
                f"{self.etf_code} (后半段)": etf_data.iloc[mid_point-overlap:]
            }
        else:
            print(f"\n✅ 成功获取 {len(etf_dict)} 个ETF数据")
        
        fig = self.vis_engine.create_multi_etf_comparison(
            etf_data_dict=etf_dict,
            mode="grid"
        )
        
        fig.show()
        return self.ask_user_confirmation("5. 多ETF网格布局")
    
    def test_6_rsrs_analysis(self, etf_data):
        """测试6: RSRS择时分析"""
        print("\n\n" + "="*70)
        print("测试 6/7: RSRS择时分析")
        print("="*70)
        print("\n功能说明：")
        print("- 完整的RSRS择时系统分析")
        print("- 包含6个子图：")
        print("  1. ETF价格 & RSRS得分")
        print("  2. 交易信号统计（饼图）")
        print("  3. 回归斜率")
        print("  4. R²拟合度")
        print("  5. Z-score分布")
        print("  6. 均线状态")
        print(f"\n正在计算 {self.etf_code} 的RSRS指标（可能需要几秒钟）...")
        
        try:
            # 使用RsrsScorer计算真实RSRS数据
            rsrs_scorer = RsrsScorer(
                indicator_type='right_skew',
                rsrs_window=18,
                zscore_window=600,
                threshold=0.7
            )
            
            # 计算RSRS得分序列（使用ETF数据）
            rsrs_scores = rsrs_scorer.calculate_rsrs_score(
                high_prices=etf_data['high'],
                low_prices=etf_data['low']
            )
            
            # 生成交易信号序列（基于RSRS得分和阈值简化计算）
            signals_list = []
            for score in rsrs_scores:
                if pd.isna(score):
                    signals_list.append('KEEP')
                elif score > 0.7:
                    signals_list.append('BUY')
                elif score < -0.7:
                    signals_list.append('SELL')
                else:
                    signals_list.append('KEEP')
            
            signals = pd.Series(signals_list, index=rsrs_scores.index)
            
            # 获取斜率和R²（重新计算以便可视化）
            slopes = []
            r2s = []
            for i in range(17, len(etf_data)):
                window_data = etf_data.iloc[i-17:i+1]
                x = window_data['low'].values.reshape(-1, 1)
                y = window_data['high'].values
                lr = LinearRegression()
                lr.fit(x, y)
                slopes.append(lr.coef_[0])
                r2s.append(lr.score(x, y))
            
            # 补齐前面的NaN
            slopes = pd.Series([np.nan] * 17 + slopes, index=etf_data.index)
            r2s = pd.Series([np.nan] * 17 + r2s, index=etf_data.index)
            
            result = {
                'scores': rsrs_scores,
                'signals': signals,
                'slopes': slopes,
                'r2s': r2s
            }
            
            print(f"✅ RSRS计算完成！")
            print(f"   - 生成 {len(result['scores'])} 个得分")
            print(f"   - BUY信号: {(result['signals'] == 'BUY').sum()} 次")
            print(f"   - SELL信号: {(result['signals'] == 'SELL').sum()} 次")
            print(f"   - KEEP信号: {(result['signals'] == 'KEEP').sum()} 次")
            
            if not self.auto_confirm:
                try:
                    input("\n按Enter开始生成图表...")
                except (EOFError, KeyboardInterrupt):
                    pass
            
            fig = self.vis_engine.create_rsrs_analysis_dashboard(
                index_data=etf_data,  # 使用ETF数据而非指数数据
                rsrs_scores=result['scores'],
                signals=result['signals'],
                slope_series=result['slopes'],
                r2_series=result['r2s'],
                threshold=0.7
            )
            
            fig.show()
            return self.ask_user_confirmation("6. RSRS择时分析")
            
        except Exception as e:
            print(f"\n❌ RSRS计算失败: {e}")
            print("跳过此测试...")
            self.test_results["6. RSRS择时分析"] = f"❌ 失败 - {e}"
            return False
    
    def test_7_theme_switching(self, etf_data):
        """测试7: 主题切换"""
        print("\n\n" + "="*70)
        print("测试 7/7: 主题切换（浅色 vs 深色）")
        print("="*70)
        print("\n功能说明：")
        print("- 支持浅色和深色两种主题")
        print("- 先展示浅色主题，然后展示深色主题")
        
        # 浅色主题
        print("\n生成浅色主题图表...")
        if not self.auto_confirm:
            try:
                input("按Enter继续...")
            except (EOFError, KeyboardInterrupt):
                pass
        
        self.vis_engine.set_theme("light")
        fig_light = self.vis_engine.create_candlestick_chart(
            etf_data=etf_data,
            etf_name="浅色主题",
            show_volume=True,
            show_regression=True
        )
        fig_light.show()
        
        # 深色主题
        print("\n生成深色主题图表...")
        if not self.auto_confirm:
            try:
                input("按Enter继续...")
            except (EOFError, KeyboardInterrupt):
                pass
        
        self.vis_engine.set_theme("dark")
        fig_dark = self.vis_engine.create_candlestick_chart(
            etf_data=etf_data,
            etf_name="深色主题",
            show_volume=True,
            show_regression=True
        )
        fig_dark.show()
        
        # 恢复浅色主题
        self.vis_engine.set_theme("light")
        
        return self.ask_user_confirmation("7. 主题切换")
    
    def print_summary(self):
        """打印测试总结"""
        print("\n\n" + "="*70)
        print("测试总结")
        print("="*70)
        
        total = len(self.test_results)
        passed = sum(1 for v in self.test_results.values() if "✅" in v)
        failed = sum(1 for v in self.test_results.values() if "❌" in v)
        skipped = sum(1 for v in self.test_results.values() if "⏭️" in v)
        
        print(f"\n总测试项: {total}")
        print(f"通过: {passed}")
        print(f"失败: {failed}")
        print(f"跳过: {skipped}")
        
        print("\n详细结果:")
        for test_name, result in self.test_results.items():
            print(f"  {result} - {test_name}")
        
        print("\n" + "="*70)
        if failed == 0:
            print("🎉 恭喜！所有测试都通过了！")
        else:
            print("⚠️  有部分测试失败，请检查上述详细结果。")
        print("="*70)
    
    def run(self):
        """运行完整的交互式测试"""
        # 设置数据加载器
        has_real_data = self.setup_data_loader()
        
        # 获取数据
        etf_data = self.get_real_etf_data()
        index_data = self.get_real_index_data()
        
        print(f"\n数据准备完成:")
        print(f"  - ETF数据: {len(etf_data)} 天")
        print(f"  - 指数数据: {len(index_data)} 天")
        print(f"  - 数据源: {'真实数据(Tushare)' if has_real_data else '演示数据'}")
        
        if not self.auto_confirm:
            try:
                input("\n按Enter开始测试...")
            except (EOFError, KeyboardInterrupt):
                pass
        
        # 运行所有测试（不包括回测仪表盘）
        try:
            self.test_1_basic_candlestick(etf_data)
            self.test_2_candlestick_with_ma(etf_data)
            self.test_3_candlestick_with_regression(etf_data)
            self.test_4_multi_etf_normalized(etf_data)
            self.test_5_multi_etf_grid(etf_data)
            self.test_6_rsrs_analysis(etf_data)  # 使用ETF数据而非指数数据
            self.test_7_theme_switching(etf_data)
        except KeyboardInterrupt:
            print("\n\n用户中断测试。")
        except Exception as e:
            print(f"\n\n❌ 测试过程中发生错误: {e}")
        
        # 打印总结
        self.print_summary()


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='可视化引擎交互式测试',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例：
  # 默认测试（513110.SH，300天，今天为结束日期）
  python interactive_test.py
  
  # 自动模式（自动生成所有图表）
  python interactive_test.py --auto
  
  # 指定ETF标的
  python interactive_test.py --etf 159819.SZ
  
  # 指定测试周期（天数）
  python interactive_test.py --period 500
  
  # 指定测试结束日期
  python interactive_test.py --date 20241001
  
  # 综合示例
  python interactive_test.py --etf 159819.SZ --period 365 --date 20241010 --auto
  
注意：
  - Tushare token需要设置在环境变量 TUSHARE_TOKEN 中
  - 例如：export TUSHARE_TOKEN=your_token
        '''
    )
    
    parser.add_argument(
        '--etf',
        type=str,
        default='513110.SH',
        help='测试ETF代码（默认：513110.SH 纳斯达克100ETF）'
    )
    
    parser.add_argument(
        '--date',
        type=str,
        default=None,
        help='测试结束日期，格式YYYYMMDD（默认：今天）'
    )
    
    parser.add_argument(
        '--period',
        type=int,
        default=300,
        help='测试周期天数（默认：300天）'
    )
    
    parser.add_argument(
        '--auto',
        action='store_true',
        help='自动确认所有测试（非交互模式）'
    )
    
    args = parser.parse_args()
    
    # 验证日期格式
    if args.date:
        try:
            datetime.strptime(args.date, "%Y%m%d")
        except ValueError:
            print(f"❌ 错误：日期格式无效 '{args.date}'，应为YYYYMMDD格式")
            return
    
    tester = InteractiveTest(
        etf_code=args.etf,
        test_date=args.date,
        period_days=args.period,
        auto_confirm=args.auto
    )
    tester.run()


if __name__ == "__main__":
    main()
