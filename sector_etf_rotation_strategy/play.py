import os
from data.tushare_loader import TushareLoader
from core.etf_pool_manager import EtfPoolManager
from visualization.visualization_engine import VisualizationEngine
from core.momentum_scorer import MomentumScorer
from core.rsrs_scorer import RsrsScorer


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
        candlesticks = loader.get_etf_daily(etf['etf_code'], '20250101', '20251015')
        chart_name = f"{etf['etf_name']}({etf['etf_code']})"
        kline_dict[chart_name] = candlesticks
    fig = vis.create_multi_etf_comparison(
        etf_data_dict=kline_dict,
        mode="normalized"
    )
    fig.show()



if __name__ == "__main__":
    main()