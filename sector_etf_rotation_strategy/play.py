import os
from data.tushare_loader import TushareLoader
from core.etf_pool_manager import EtfPoolManager
from visualization.visualization_engine import VisualizationEngine


loader = TushareLoader()
vis = VisualizationEngine(theme="light")

# 获取当前文件所在目录的路径
current_dir = os.path.dirname(os.path.abspath(__file__))
config_file = os.path.join(current_dir, "etf_pool.csv")

etf_pool_manager = EtfPoolManager(loader, config_file=config_file)


def main():
    sample_etf = etf_pool_manager.pool[0]
    candlesticks = loader.get_etf_daily(sample_etf['etf_code'], '20250101', '20251015')
    chart_name = f"{sample_etf['etf_name']}({sample_etf['etf_code']})"
    fig = vis.create_candlestick_chart(
        etf_data=candlesticks,
        etf_name=chart_name,
        show_volume=True,
        show_regression=True
    )
    fig.show()


if __name__ == "__main__":
    main()