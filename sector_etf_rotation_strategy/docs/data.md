# 数据模块使用文档

## 概述

数据模块提供两个核心类：
- **TushareLoader**: ETF和指数数据加载器
- **IndexDataHelper**: 指数数据辅助工具（支持A股和美股指数）

## TushareLoader

### 快速开始

```python
from sector_etf_rotation_strategy import TushareLoader

# 初始化（自动设置纳斯达克综合指数为benchmark）
loader = TushareLoader()
```

### 配置 Token

在项目根目录创建 `.env` 文件：
```bash
TUSHARE_TOKEN=your_token_here
```

获取Token：访问 https://tushare.pro 免费注册

### 核心功能

#### 1. 获取ETF信息

```python
# 获取ETF基本信息
info = loader.get_etf_info('159819.SZ')
print(f"名称: {info['name']}")
print(f"跟踪指数: {info['index_name']}")
```

#### 2. 获取ETF日线数据

```python
# 获取日线行情
df = loader.get_etf_daily(
    code='159819.SZ',
    start_date='20240101', 
    end_date='20241010'
)

# 数据包含：trade_date, open, high, low, close, volume, pct_chg
print(df[['trade_date', 'close', 'pct_chg']].head())
```

#### 3. 设置Benchmark指数

```python
# 使用中文简称
loader.set_benchmark('纳指')

# 使用标准代码
loader.set_benchmark('IXIC')  # 纳斯达克综合
loader.set_benchmark('SPX')   # 标普500
loader.set_benchmark('DJI')   # 道琼斯

# 使用A股指数
loader.set_benchmark('000300.SH')  # 沪深300
loader.set_benchmark('000001.SH')  # 上证指数
```

支持的代码格式：
- 中文简称：`纳指`, `标普500`, `道琼斯`
- 英文简称：`NASDAQ100`, `S&P500`
- 标准代码：`NDX`, `IXIC`, `SPX`, `DJI`
- A股指数：`000001.SH`, `000300.SH`, `399001.SZ`

#### 4. 获取Benchmark数据

```python
# 获取当前benchmark信息
info = loader.get_benchmark_info()
print(f"当前Benchmark: {info['name']}")

# 获取benchmark日线数据
df = loader.get_benchmark_daily('20240101', '20241010')
print(df[['trade_date', 'close', 'pct_chg']].tail())
```

### 完整示例

```python
from sector_etf_rotation_strategy import TushareLoader
from datetime import datetime, timedelta

# 初始化
loader = TushareLoader()

# 设置benchmark
loader.set_benchmark('纳指')

# 计算日期范围
end_date = datetime.now().strftime('%Y%m%d')
start_date = (datetime.now() - timedelta(days=30)).strftime('%Y%m%d')

# 获取ETF数据
etf_data = loader.get_etf_daily('159819.SZ', start_date, end_date)
print(f"人工智能ETF数据: {len(etf_data)} 条")

# 获取benchmark数据
benchmark_data = loader.get_benchmark_daily(start_date, end_date)
print(f"Benchmark数据: {len(benchmark_data)} 条")

# 对比最新收盘价
etf_latest = etf_data.iloc[-1]
bmk_latest = benchmark_data.iloc[-1]

print(f"\n最新数据 ({etf_latest['trade_date']}):")
print(f"  AI ETF: {etf_latest['close']:.3f} ({etf_latest['pct_chg']:+.2f}%)")
print(f"  纳指: {bmk_latest['close']:.2f} ({bmk_latest['pct_chg']:+.2f}%)")
```

## IndexDataHelper

`IndexDataHelper` 是 `TushareLoader` 的内部辅助类，统一处理A股和美股指数数据。

### 主要功能

1. **代码标准化**: 将各种格式的代码统一为标准格式
2. **智能识别**: 自动识别美股三大指数和所有A股指数
3. **统一接口**: 提供一致的数据获取接口

### 使用示例

```python
from sector_etf_rotation_strategy.data import IndexDataHelper

# 初始化
helper = IndexDataHelper()

# 标准化代码
code = helper.normalize_code('纳指')  # 返回: 'IXIC'
code = helper.normalize_code('000300.SH')  # 返回: '000300.SH'

# 验证代码
is_valid = helper.validate_index_code('IXIC')  # True
is_valid = helper.validate_index_code('000300.SH')  # True

# 获取指数信息
info = helper.get_index_info('IXIC')
print(info['name'])  # 纳斯达克综合指数

# 获取指数数据
df = helper.get_index_daily('IXIC', '20240101', '20241010')
```

## 数据格式说明

### ETF日线数据字段

| 字段 | 说明 | 示例 |
|------|------|------|
| `trade_date` | 交易日期 | '20241010' |
| `open` | 开盘价 | 1.234 |
| `high` | 最高价 | 1.256 |
| `low` | 最低价 | 1.220 |
| `close` | 收盘价 | 1.245 |
| `volume` | 成交量 | 12345678.0 |
| `pct_chg` | 涨跌幅(%) | 2.35 |

### 指数日线数据字段

与ETF数据格式相同。

## 常见问题

### Q1: 如何获取Tushare Token？

1. 访问 https://tushare.pro
2. 注册账号（免费）
3. 在"个人中心"页面获取Token

### Q2: 数据返回为空怎么办？

可能原因：
- 日期是非交易日（周末/节假日）
- ETF在该时期尚未上市
- 网络连接问题
- Token权限不足

解决方法：
```python
# 检查数据
df = loader.get_etf_daily('159819.SZ', '20240101', '20241010')
if df.empty:
    print("未获取到数据，请检查日期和网络")
else:
    print(f"成功获取 {len(df)} 条数据")
```

### Q3: 如何处理数据排序？

数据已自动按时间升序排序（由远及近）：
```python
df = loader.get_etf_daily('159819.SZ', '20240101', '20241010')
print(f"最早日期: {df.iloc[0]['trade_date']}")
print(f"最新日期: {df.iloc[-1]['trade_date']}")
```

### Q4: trade_date是什么格式？

`trade_date` 是字符串格式 `YYYYMMDD`，如 `'20241010'`。

如需转换为日期类型：
```python
import pandas as pd

df['date'] = pd.to_datetime(df['trade_date'], format='%Y%m%d')
df = df.set_index('date')
```

### Q5: 支持哪些A股指数？

支持所有A股指数，常用的包括：
- **上证系列**: `000001.SH` (上证指数), `000300.SH` (沪深300)
- **深证系列**: `399001.SZ` (深证成指), `399006.SZ` (创业板指)
- **其他**: `000016.SH` (上证50), `000905.SH` (中证500)

### Q6: 数据更新频率？

- ETF和指数日线数据：T+1（交易日结束后更新）
- 建议在交易日收盘后获取当日数据

## 最佳实践

### 1. 缓存数据

```python
import os
import pickle

def get_etf_data_cached(loader, code, start, end, cache_dir='cache'):
    os.makedirs(cache_dir, exist_ok=True)
    cache_file = f"{cache_dir}/{code}_{start}_{end}.pkl"
    
    if os.path.exists(cache_file):
        with open(cache_file, 'rb') as f:
            return pickle.load(f)
    
    df = loader.get_etf_daily(code, start, end)
    
    with open(cache_file, 'wb') as f:
        pickle.dump(df, f)
    
    return df
```

### 2. 批量获取数据

```python
def load_multiple_etfs(loader, codes, start_date, end_date):
    data_dict = {}
    for code in codes:
        try:
            df = loader.get_etf_daily(code, start_date, end_date)
            if not df.empty:
                data_dict[code] = df
        except Exception as e:
            print(f"加载 {code} 失败: {e}")
    return data_dict

# 使用
etf_codes = ['159819.SZ', '515050.SH', '159770.SZ']
data = load_multiple_etfs(loader, etf_codes, '20240101', '20241010')
```

### 3. 错误处理

```python
def safe_get_etf_data(loader, code, start, end, retries=3):
    for i in range(retries):
        try:
            df = loader.get_etf_daily(code, start, end)
            if not df.empty:
                return df
        except Exception as e:
            print(f"尝试 {i+1}/{retries} 失败: {e}")
            if i < retries - 1:
                import time
                time.sleep(2)
    return None
```

## 参考资料

- [Tushare Pro 官方文档](https://tushare.pro/document/2)
- [Tushare ETF数据接口](https://tushare.pro/document/2?doc_id=109)
- [Tushare 指数数据接口](https://tushare.pro/document/2?doc_id=94)

