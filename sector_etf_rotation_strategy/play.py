import os
import tushare as ts
from data.tushare_loader import TushareLoader
from core.etf_pool_manager import EtfPoolManager
from visualization.visualization_engine import VisualizationEngine
from core.momentum_scorer import MomentumScorer
from core.rsrs_scorer import RsrsScorer
from dotenv import load_dotenv
from datetime import datetime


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
    # start_date = "20100101"
    # end_date = datetime.now().strftime("%Y%m%d")
    # kline_dict = {}
    # for etf in etf_pool_manager.pool[0]:
    #     candlesticks = loader.get_etf_daily(etf['etf_code'], start_date, end_date)
    #     chart_name = f"{etf['etf_name']}({etf['etf_code']})"
    #     kline_dict[chart_name] = candlesticks
    #     momentum_score = momentum_scorer.calculate_momentum_score(candlesticks['close'])
    #     print(f"{chart_name} 动量得分: {momentum_score}")
    #     rsrs_result = rsrs_scorer.calculate_rsrs_score(candlesticks['high'], candlesticks['low'])
    #     rsrs_score = rsrs_result['rsrs_scores']
    #     # print(f"{chart_name} RSRS得分: {rsrs_score.iloc[-1] if not rsrs_score.empty else 'N/A'}")
    #     print(f"{chart_name} RSRS得分来源: z_score={rsrs_result['z_scores'].iloc[-1]:.4f}, "
    #           f"r²={rsrs_result['r_squareds'].iloc[-1]:.4f}, beta={rsrs_result['betas'].iloc[-1]:.4f}")

    # print(rsrs_result.keys())

    code = "159928.SZ"
    df = pro.fund_adj(ts_code=code, start_date='20250101', end_date='20251016')
    print(f"时间区间: {df['trade_date'].iloc[0]} - {df['trade_date'].iloc[-1]}")
    print(f"复权因子: {df['adj_factor'].iloc[0]} - {df['adj_factor'].iloc[-1]}")

    print("=" * 80)
    print('\n\n')
    df = pro.fund_adj(ts_code=code, start_date='20100101', end_date='20251016')
    print(f"时间区间: {df['trade_date'].iloc[0]} - {df['trade_date'].iloc[-1]}")
    print(f"复权因子: {df['adj_factor'].iloc[0]} - {df['adj_factor'].iloc[-1]}")
    
if __name__ == "__main__":
    main()