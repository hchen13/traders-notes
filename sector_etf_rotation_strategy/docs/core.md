# 核心算法模块使用文档

核心模块包含三个关键组件，实现ETF轮动策略的核心算法：
- **MomentumScorer**: 斜率动量打分系统
- **RsrsScorer**: RSRS择时系统
- **EtfPoolManager**: ETF池配置管理

## MomentumScorer - 动量打分器

### 算法原理

使用线性回归斜率×R²量化"趋势稳定性"：

```
动量得分 = 斜率 × R² × 10000
```

- **斜率**: 反映价格上涨/下跌速度
- **R²**: 反映趋势稳定性（0-1之间）
- **×10000**: 放大得分便于比较

### 快速开始

```python
from sector_etf_rotation_strategy import MomentumScorer
import pandas as pd

# 初始化
scorer = MomentumScorer(
    window_days=20,      # 动量计算窗口
    min_data_days=25     # 最小数据要求
)

# 计算单个ETF得分
price_series = pd.Series([100, 102, 105, 103, 107, ...])  # 价格序列
score = scorer.calculate_momentum_score(price_series)
print(f"动量得分: {score:.2f}")
```

### 批量计算

```python
# 准备多个ETF的价格数据
price_dict = {
    '159819.SZ': etf1_close_prices,
    '515050.SH': etf2_close_prices,
    '159770.SZ': etf3_close_prices
}

# 批量计算得分（自动跳过数据不足的ETF）
scores = scorer.calculate_all_scores(price_dict)

# 找出得分最高的ETF
best_etf = scorer.get_best_etf(scores)
print(f"最佳ETF: {best_etf}, 得分: {scores[best_etf]:.2f}")

# 查看所有得分排名
sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
for code, score in sorted_scores:
    print(f"{code}: {score:.2f}")
```

### 参数说明

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `window_days` | 20 | 动量计算窗口天数 |
| `min_data_days` | 25 | 最小数据要求（跳过不足的ETF） |

### 完整示例

```python
from sector_etf_rotation_strategy import TushareLoader, MomentumScorer

# 加载数据
loader = TushareLoader()
etf_codes = ['159819.SZ', '515050.SH', '159770.SZ']

price_dict = {}
for code in etf_codes:
    df = loader.get_etf_daily(code, '20240901', '20241010')
    if not df.empty:
        price_dict[code] = df['close']

# 计算动量得分
scorer = MomentumScorer()
scores = scorer.calculate_all_scores(price_dict)

# 输出结果
print("\n动量得分排名:")
for i, (code, score) in enumerate(sorted(scores.items(), key=lambda x: x[1], reverse=True), 1):
    print(f"  {i}. {code}: {score:.2f}")
```

## RsrsScorer - RSRS择时器

### 算法原理

基于"阻力支撑相对强度"的市场择时系统：

1. 对最高价和最低价做线性回归，得到斜率
2. 计算斜率的Z-score标准分
3. 用R²修正，得到RSRS得分
4. 结合均线过滤，生成交易信号

**双重确认机制**：
- **买入**: RSRS > 0.7 + 均线上升
- **卖出**: RSRS < -0.7（快速止损）
- **持有**: 其他情况

### 快速开始

```python
from sector_etf_rotation_strategy import RsrsScorer

# 初始化
rsrs = RsrsScorer(
    indicator_type='right_skew',  # 右偏标准分（推荐）
    rsrs_window=18,               # 回归窗口
    zscore_window=600,            # Z-score窗口
    threshold=0.7                 # 信号阈值
)

# 生成交易信号
signal = rsrs.generate_signal(
    close_prices=index_close,
    high_prices=index_high,
    low_prices=index_low
)

print(f"信号: {signal}")  # BUY / SELL / KEEP
```

### 计算RSRS得分序列

```python
# 计算完整的RSRS得分时间序列及来源变量
result = rsrs.calculate_rsrs_score(
    high_prices=index_high,
    low_prices=index_low
)

# 获取各种序列
rsrs_scores = result['rsrs_scores']  # 最终RSRS得分序列
z_scores = result['z_scores']       # Z-score标准化序列
r_squareds = result['r_squareds']   # R²拟合度序列
betas = result['betas']             # OLS回归斜率序列

# 查看最新得分
current_score = rsrs_scores.iloc[-1]
current_z = z_scores.iloc[-1]
current_r2 = r_squareds.iloc[-1]
current_beta = betas.iloc[-1]

print(f"当前RSRS得分: {current_score:.4f}")
print(f"组成要素: Z-score={current_z:.4f}, R²={current_r2:.4f}, Beta={current_beta:.4f}")

# 绘制得分曲线
import matplotlib.pyplot as plt

fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8))

# 主图：RSRS得分
rsrs_scores.plot(ax=ax1)
ax1.axhline(0.7, color='g', linestyle='--', label='买入线')
ax1.axhline(-0.7, color='r', linestyle='--', label='卖出线')
ax1.set_title('RSRS得分序列')
ax1.legend()
ax1.grid(True)

# 子图：来源变量
z_scores.plot(ax=ax2, label='Z-score', alpha=0.7)
r_squareds.plot(ax=ax2, label='R²', alpha=0.7)
betas.plot(ax=ax2, label='Beta', alpha=0.7)
ax2.set_title('RSRS来源变量')
ax2.legend()
ax2.grid(True)

plt.tight_layout()
plt.show()
```

### 参数说明

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `indicator_type` | 'right_skew' | 指标类型：'modified' 或 'right_skew' |
| `rsrs_window` | 18 | RSRS回归窗口天数 |
| `zscore_window` | 600 | Z-score计算窗口 |
| `ma_window` | 20 | 均线窗口 |
| `ma_diff_days` | 5 | 均线比较天数 |
| `threshold` | 0.7 | 信号阈值 |

### 指标类型说明

- **modified**: 修正标准分 = Z-score × R²
- **right_skew**: 右偏标准分 = Z-score × R² × 斜率（推荐）

右偏标准分更能捕捉上涨趋势。

### 完整示例

```python
from sector_etf_rotation_strategy import TushareLoader, RsrsScorer

# 加载基准指数数据
loader = TushareLoader()
loader.set_benchmark('000300.SH')  # 使用沪深300
df = loader.get_benchmark_daily('20230101', '20241010')

# 初始化RSRS择时器
rsrs = RsrsScorer(
    indicator_type='right_skew',
    threshold=0.7
)

# 生成信号
signal = rsrs.generate_signal(
    close_prices=df['close'],
    high_prices=df['high'],
    low_prices=df['low']
)

# 计算得分序列
result = rsrs.calculate_rsrs_score(df['high'], df['low'])
rsrs_scores = result['rsrs_scores']

# 输出结果
print(f"当前信号: {signal}")
print(f"当前RSRS得分: {rsrs_scores.iloc[-1]:.4f}")
print(f"组成要素: Z-score={result['z_scores'].iloc[-1]:.4f}, "
      f"R²={result['r_squareds'].iloc[-1]:.4f}, Beta={result['betas'].iloc[-1]:.4f}")

if signal == 'BUY':
    print("✅ 建议买入：市场强势，支撑远大于阻力")
elif signal == 'SELL':
    print("❌ 建议清仓：市场弱势，及时止损")
else:
    print("➡️ 维持现状：震荡行情，观望等待")
```

## EtfPoolManager - ETF池管理器

### 功能概述

管理ETF池配置，支持：
- CSV文件加载/保存
- 按代码或名称查询
- 交互式添加/删除
- 代码有效性验证

### 快速开始

```python
from sector_etf_rotation_strategy import TushareLoader, EtfPoolManager

# 初始化
loader = TushareLoader()
manager = EtfPoolManager(loader, config_file='etf_pool.csv')

# 自动加载现有配置（如果文件存在）
# 如果不存在，创建默认配置
if not manager.pool:
    EtfPoolManager.create_default_pool('etf_pool.csv')
    manager.load_pool()
```

### 创建默认ETF池

```python
# 创建包含9个默认ETF的配置文件
EtfPoolManager.create_default_pool('etf_pool.csv')
```

默认池包含：
- 8个科技类ETF（AI、5G、芯片、机器人等）
- 1个消费类ETF

### 查看ETF池

```python
# 格式化显示
manager.display_pool()

# 获取代码列表
codes = manager.get_etf_codes()
print(codes)  # ['159819.SZ', '515050.SH', ...]

# 获取代码-名称映射
names = manager.get_etf_names()
print(names)  # {'159819.SZ': '人工智能ETF', ...}
```

### 查询ETF

```python
# 按代码精确查询
info = manager.search_etf_by_code('159819.SZ')
print(f"{info['etf_name']}: {info['index_name']}")

# 按名称模糊查询（返回列表）
results = manager.search_etf_by_name('芯片')
for etf in results:
    print(f"{etf['etf_code']}: {etf['etf_name']}")
```

### 管理ETF池

```python
# 添加ETF（交互式）
manager.add_etf_interactive('159995.SZ')  # 按代码
manager.add_etf_interactive('半导体')      # 按名称

# 删除ETF
manager.remove_etf('159819.SZ')

# 验证所有代码
invalid_codes = manager.validate_pool()
if not invalid_codes:
    print("✅ 所有ETF代码有效")
```

### CSV文件格式

```csv
etf_code,etf_name,index_name,list_date,notes
159819.SZ,人工智能ETF,中证人工智能产业指数,20190812,科技类
515050.SH,5G通信ETF,中证5G通信主题指数,20190916,通信类
```

### 完整示例

```python
from sector_etf_rotation_strategy import TushareLoader, EtfPoolManager

# 初始化
loader = TushareLoader()

# 创建新的ETF池
EtfPoolManager.create_default_pool('my_etf_pool.csv')

# 加载并管理
manager = EtfPoolManager(loader, 'my_etf_pool.csv')

# 显示当前池
manager.display_pool()

# 添加自定义ETF
manager.add_etf_interactive('新能源')

# 查看更新后的池
manager.display_pool()

# 获取所有代码用于策略
etf_codes = manager.get_etf_codes()
print(f"\n当前共有 {len(etf_codes)} 个ETF")
```

## 组合使用示例

### 完整的选股流程

```python
from sector_etf_rotation_strategy import (
    TushareLoader, 
    MomentumScorer, 
    RsrsScorer, 
    EtfPoolManager
)

# 1. 初始化所有组件
loader = TushareLoader()
pool_manager = EtfPoolManager(loader, 'etf_pool.csv')
momentum_scorer = MomentumScorer()
rsrs_scorer = RsrsScorer()

# 2. 获取ETF池数据
etf_codes = pool_manager.get_etf_codes()
etf_names = pool_manager.get_etf_names()

price_dict = {}
for code in etf_codes:
    df = loader.get_etf_daily(code, '20240901', '20241010')
    if not df.empty and len(df) >= 25:
        price_dict[code] = df['close']

# 3. 计算动量得分
momentum_scores = momentum_scorer.calculate_all_scores(price_dict)
best_etf = momentum_scorer.get_best_etf(momentum_scores)

print(f"\n动量得分最高: {etf_names[best_etf]}")
print(f"得分: {momentum_scores[best_etf]:.2f}")

# 4. 计算RSRS择时信号
loader.set_benchmark('000300.SH')
index_df = loader.get_benchmark_daily('20230101', '20241010')

signal = rsrs_scorer.generate_signal(
    close_prices=index_df['close'],
    high_prices=index_df['high'],
    low_prices=index_df['low']
)

# 5. 生成最终建议
print(f"\n择时信号: {signal}")

if signal == 'BUY':
    print(f"✅ 建议买入: {etf_names[best_etf]} ({best_etf})")
elif signal == 'SELL':
    print("❌ 建议清仓")
else:
    print("➡️ 维持现状")
```

## 参数优化建议

### 不同市场风格的参数配置

#### 科技牛市（激进）
```python
momentum_scorer = MomentumScorer(window_days=15, min_data_days=20)
rsrs_scorer = RsrsScorer(threshold=0.6)
```

#### 震荡市场（保守）
```python
momentum_scorer = MomentumScorer(window_days=30, min_data_days=35)
rsrs_scorer = RsrsScorer(threshold=0.8, ma_window=60)
```

#### 平衡配置（默认）
```python
momentum_scorer = MomentumScorer(window_days=20, min_data_days=25)
rsrs_scorer = RsrsScorer(threshold=0.7, ma_window=20)
```

## 常见问题

### Q1: 动量得分的合理范围？

没有固定范围，重要的是**相对排名**。通常：
- 正值：上涨趋势
- 负值：下跌趋势
- 绝对值越大，趋势越明显

### Q2: RSRS信号频繁切换怎么办？

调整参数：
- 提高阈值（如0.8）
- 增加均线窗口（如30天）
- 使用修正标准分代替右偏标准分

### Q3: 数据不足导致ETF被跳过？

检查：
- ETF上市时间（新上市的ETF数据少）
- 时间范围是否足够
- 是否包含停牌期

### Q4: 如何自定义ETF池？

两种方式：
1. 直接编辑CSV文件
2. 使用 `add_etf_interactive()` 交互式添加

## 参考资料

- [PRD文档](PRD.md) - 完整的策略原理说明
- [光大证券RSRS研报](https://quant.show/wp-content/uploads/2020/07/887b1b26e88c3f6ce74ce3438907add4.pdf)

