# 数据缓存功能修复说明

## 问题描述

在首次实现 CacheManager 时，发现缓存文件中 `adj_factor` 字段缺失。原因是在 `_fetch_segment()` 方法中，调用 `get_etf_daily()` 后返回的是**前复权数据**，而不是**不复权数据 + adj_factor**。

### 错误流程（修复前）
```
get_etf_daily(caching=False, adj='qfq')
    ↓
返回前复权后的数据（不包含adj_factor）
    ↓
缓存到文件
    ↓
缓存文件中没有 adj_factor 列
```

## 修复方案

修改了 `utils/cache_manager.py` 中的 `_fetch_segment()` 方法，使其直接调用 Tushare API 获取原始不复权数据和复权因子：

### 正确流程（修复后）
```
pro.fund_daily()           # 获取不复权数据
    ↓
pro.fund_adj()             # 获取复权因子
    ↓
merge(on='trade_date')     # 合并两者
    ↓
post_process()             # 排序和列名处理
    ↓
缓存到文件
    ↓
缓存文件包含 adj_factor 列 ✓
```

## 受影响的文件

- `sector_etf_rotation_strategy/utils/cache_manager.py` - `_fetch_segment()` 方法

## 如何重新缓存

如果你已经运行过 `cache` 命令生成了没有 adj_factor 的缓存文件，需要重新缓存：

```bash
# 删除旧缓存文件
rm -rf sector_etf_rotation_strategy/data/.cache/

# 重新缓存（会生成正确格式的缓存）
python cli.py cache etf-pool
```

或使用 `--force` 参数强制重新缓存：

```bash
# 强制重新缓存所有 ETF
python cli.py cache etf-pool --force

# 强制重新缓存单个 ETF
python cli.py cache etf --code 159851.SZ --force
```

## 验证修复

新生成的缓存文件应该包含以下列：
- `ts_code` - ETF代码
- `trade_date` - 交易日期
- `pre_close` - 前收盘价（不复权）
- `open` - 开盘价（不复权）
- `high` - 最高价（不复权）
- `low` - 最低价（不复权）
- `close` - 收盘价（不复权）
- `change` - 涨跌额
- `pct_chg` - 涨跌幅
- `volume` - 成交量
- `amount` - 成交额
- **`adj_factor`** - 复权因子（新增）✓

## 使用缓存数据进行前复权

使用 `load_etf_daily()` 时，可以从缓存读取不复权数据，然后按需计算前复权：

```python
from sector_etf_rotation_strategy import TushareLoader

loader = TushareLoader()

# 从缓存加载并进行前复权
df = loader.load_etf_daily('159851.SZ', '20240101', '20240131', adj='qfq')

# 从缓存加载但不复权
df_no_adj = loader.load_etf_daily('159851.SZ', '20240101', '20240131', adj=None)
```


## 第二个修复：CLI 中 ETF 池读取错误

### 问题描述

在运行 `python cli.py cache etf-pool` 时，出现以下错误：

```
TypeError: list indices must be integers or slices, not str
```

### 根本原因

代码错误地假设 `pool_manager.pool` 是一个 pandas DataFrame，实际上它是一个 `List[Dict]`：

```python
# 错误的做法
etf_codes = pool_manager.pool['code'].tolist()  # ❌ pool 是 list，不是 DataFrame
```

而且字段名也不对，应该是 `etf_code` 而不是 `code`。

### 修复方案

改为正确的列表推导式提取：

```python
# 正确的做法
etf_codes = [etf['etf_code'] for etf in pool_manager.pool]  # ✓
```

### 受影响的文件

- `sector_etf_rotation_strategy/cli.py` - `cmd_cache()` 函数中的 `etf-pool` 分支

### 验证修复

```bash
python cli.py cache etf-pool --force
```

现在应该能正常运行，不会报错。

## 第三个修复：滚动缓存逻辑不完整

### 问题描述

缓存不会完全获取到历史数据的最早期。例如，159934.SZ 这个 ETF 的日线数据应该能追溯到 2013 年，但缓存文件中只有从 2020 年 4 月开始的数据。

### 根本原因

在 `cache_etf_history()` 和 `cache_benchmark_history()` 方法中，使用了过于激进的停止条件：

```python
# 错误的停止条件
if rows < self.SEGMENT_DAYS * 0.8:  # 如果获取行数 < 1600，就停止
    break
```

这个条件的问题是：
- 2000 天的 80% 是 1600 条记录
- 当某个时间段内的数据少于 1600 条（可能由于节假日、停牌等原因），就会错误地认为已到最早期
- 实际上应该继续往前倒推，直到真正到达没有数据的时期

### 修复方案

改为使用"连续空段"的停止策略：

```python
consecutive_empty_segments = 0
max_empty_segments = 2  # 允许最多连续2个空段再停止

while True:
    df, rows = self._fetch_segment(code, start_str, end_str, is_etf=True)
    
    if df is None or rows == 0:
        # 获取不到数据
        consecutive_empty_segments += 1
        
        if consecutive_empty_segments >= max_empty_segments:
            # 连续2个空段，说明已到最早期
            break
        else:
            # 继续向前倒推，可能是时间段的节假日导致无数据
            current_end = segment_start - timedelta(days=1)
            continue
    else:
        # 成功获取数据，重置计数器
        consecutive_empty_segments = 0
    
    # 保存数据并继续向前倒推
    self.loader._save_to_cache(code, df, is_etf=True)
    current_end = segment_start - timedelta(days=1)
```

这样的好处：
- ✓ 即使某个时间段的数据少于 1600 条，也会继续往前倒推
- ✓ 只有连续 2 个时间段都无数据时，才认为已到最早期
- ✓ 能够更完整地获取历史数据

### 受影响的文件

- `sector_etf_rotation_strategy/utils/cache_manager.py` 
  - `cache_etf_history()` 方法
  - `cache_benchmark_history()` 方法

### 如何重新缓存

需要清空旧缓存并重新生成：

```bash
# 删除旧缓存
rm -rf sector_etf_rotation_strategy/data/.cache/

# 重新缓存（这次会获取完整的历史数据）
python cli.py cache etf-pool
```

或强制重新缓存单个 ETF：

```bash
python cli.py cache etf --code 159934.SZ --force
```

### 验证修复

重新缓存后，检查数据范围是否更早：

```bash
python -c "
import pandas as pd
df = pd.read_csv('sector_etf_rotation_strategy/data/.cache/159934.SZ.csv')
print(f'日期范围: {df.iloc[0][\"trade_date\"]} 至 {df.iloc[-1][\"trade_date\"]}')
print(f'总行数: {len(df)}')
"
```

应该看到更早的起始日期（接近 2013 年）。
