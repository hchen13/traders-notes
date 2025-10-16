import os
import tushare as ts
from data.tushare_loader import TushareLoader
from core.etf_pool_manager import EtfPoolManager
from visualization.visualization_engine import VisualizationEngine
from core.momentum_scorer import MomentumScorer
from core.rsrs_scorer import RsrsScorer
from dotenv import load_dotenv


env_path = os.path.join(os.path.dirname(__file__), ".env")
load_dotenv(override=True, dotenv_path=env_path)

pro = ts.pro_api()

loader = TushareLoader()
vis = VisualizationEngine(theme="light")

# 获取当前文件所在目录的路径
current_dir = os.path.dirname(os.path.abspath(__file__))
config_file = os.path.join(current_dir, "etf_pool.csv")

etf_pool_manager = EtfPoolManager(loader, config_file=config_file)
momentum_scorer = MomentumScorer()
rsrs_scorer = RsrsScorer()


def main():
    kline_dict = {
    }
    for etf in etf_pool_manager.pool:
        candlesticks = loader.get_etf_daily(etf['etf_code'], '20250815', '20251015')
        chart_name = f"{etf['etf_name']}({etf['etf_code']})"
        kline_dict[chart_name] = candlesticks
        momentum_score = momentum_scorer.calculate_momentum_score(candlesticks['close'])
        print(f"{chart_name} 动量得分: {momentum_score}")
        rsrs_score = rsrs_scorer.calculate_rsrs_score(candlesticks['high'], candlesticks['low'])
        # print(f"{chart_name} RSRS得分: {rsrs_score}")
    
    # 获取第一个ETF的数据用于单独显示
    first_etf_name = list(kline_dict.keys())[0]
    fig1 = vis.create_candlestick_chart(
        kline_dict[first_etf_name], 
        first_etf_name,
        show_regression=True
    )

    # Grid模式 - 按得分降序排列（得分最高的在前面）
    fig2 = vis.create_multi_etf_comparison(
        etf_data_dict=kline_dict,
        mode="grid",
        show_regression=True,
        regression_window=20,
        sorting="desc"
    )
    
    fig1.show()
    fig2.show()
    
    # sample_etf = '159851.SZ'
    
    # # 方法1: 使用 TushareLoader 前复权（新的实现）
    # k1 = loader.get_etf_daily(sample_etf, '20250110', '20251016')
    
    # # 方法2: 不复权
    # k2 = loader.get_etf_daily(sample_etf, '20250110', '20251016', adj=None)
    
    # # 可视化前复权数据
    # fig = vis.create_candlestick_chart(
    #     etf_data=k1,
    #     etf_name=f"{sample_etf}(前复权)",
    #     show_volume=True,
    #     show_regression=True
    # )
    # fig.show()

if __name__ == "__main__":
    main()