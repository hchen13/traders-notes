import tushare as ts
import pandas as pd
import os
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()


pro = ts.pro_api(os.getenv('TUSHARE_TOKEN'))


def fetch_all_etfs():
    df = pro.etf_basic()
    df = df[df['list_status'] == 'L']
    df = df[['ts_code', 'csname', 'extname', 'cname', 'index_code', 'index_name', 'list_date', 'mgr_name', 'exchange', 'etf_type']]
    return df


def filter_new_etfs(df, threshold=2 * 365):
    df['list_date'] = pd.to_datetime(df['list_date'])
    df['days'] = (datetime.now() - df['list_date']).dt.days
    df = df[df['days'] > threshold]
    return df

if __name__ == "__main__":
    df = fetch_all_etfs()
    df = filter_new_etfs(df)
    file_path = os.path.join(os.path.dirname(__file__), 'etf_universe.csv')
    df.to_csv(file_path, index=False)