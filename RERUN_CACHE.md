# 缓存修复后的重新运行步骤

## 问题

代码已修复，但缓存文件仍然是旧数据（只有2020年以后）。原因是**缓存文件是在修复前生成的**。

## 解决方案

### 方法1：完全清空并重新生成（推荐）

```bash
cd /Users/ethan/playground/traders-notes/sector_etf_rotation_strategy

# 1. 删除所有旧缓存
rm -rf data/.cache/

# 2. 重新生成缓存（这次会回溯更久远的历史）
python cli.py cache etf-pool

# 验证是否获取到更早的数据
python -c "
import pandas as pd
df = pd.read_csv('data/.cache/159934.SZ.csv')
print(f'日期范围: {df.iloc[0][\"trade_date\"]} 至 {df.iloc[-1][\"trade_date\"]}')
print(f'总行数: {len(df)}')
"
```

### 方法2：强制重新缓存单个ETF

```bash
cd /Users/ethan/playground/traders-notes/sector_etf_rotation_strategy

python cli.py cache etf --code 159934.SZ --force

# 验证
python -c "
import pandas as pd
df = pd.read_csv('data/.cache/159934.SZ.csv')
print(f'日期范围: {df.iloc[0][\"trade_date\"]} 至 {df.iloc[-1][\"trade_date\"]}')
print(f'总行数: {len(df)}')
"
```

## 预期结果

修复后，缓存应该能获取到更久远的历史数据。如果仍然只到2020年，可能的原因：

1. **Tushare API 的限制**：某些ETF的历史数据Tushare确实只有2020年后
2. **ETF上市日期**：159934.SZ可能就是2020年4月27日上市的
3. **API配额限制**：频繁调用被限流

可以查看 ETF 的实际上市日期来验证。
