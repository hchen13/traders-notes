# ETF池子回测系统

## 概述

这个系统允许对不同的ETF池子进行独立的回测，并将结果保存为Markdown格式报告。

## 文件说明

- `run_pool_backtest.py`: 单个ETF池子回测脚本
- `batch_backtest_pools.py`: 批量回测多个ETF池子脚本
- `.results/`: Markdown报告输出目录
- `.etf_pools/`: ETF池子配置文件目录

## 使用方法

### 1. 单个ETF池子回测

```bash
# 基本用法
python run_pool_backtest.py --pool_file .etf_pools/pool_01_tech_leaders.csv

# 自定义参数
python run_pool_backtest.py \
    --pool_file .etf_pools/pool_01_tech_leaders.csv \
    --start_date 20230101 \
    --end_date 20231231 \
    --initial_cash 100000 \
    --top_k 3
```

#### 参数说明：

- `--pool_file`: ETF池子文件路径（必需）
- `--initial_cash`: 初始资金（默认100000）
- `--commission_rate`: 手续费率（默认0.0005）
- `--top_k`: 最大持仓ETF数量（默认3）
- `--start_date`: 回测开始日期（默认20100101）
- `--end_date`: 回测结束日期（默认当前日期）

### 2. 批量回测多个ETF池子

```bash
# 回测所有池子
python batch_backtest_pools.py

# 回测指定范围的池子
python batch_backtest_pools.py --start_pool 01 --end_pool 05

# 自定义回测参数
python batch_backtest_pools.py \
    --start_pool 01 \
    --end_pool 10 \
    --start_date 20230101 \
    --end_date 20231231 \
    --initial_cash 100000 \
    --top_k 3
```

#### 参数说明：

- `--start_pool`: 开始池子编号（默认01）
- `--end_pool`: 结束池子编号（默认20）
- `--start_date`: 回测开始日期（默认20230101）
- `--end_date`: 回测结束日期（默认当前日期）
- `--initial_cash`: 初始资金（默认100000）
- `--top_k`: 最大持仓ETF数量（默认3）

## ETF池子文件格式

ETF池子文件位于`.etf_pools/`目录下，文件命名格式为`pool_XX_strategy.csv`，其中XX是池子编号。

CSV格式包含以下列：
```
etf_code,etf_name,index_code,index_name,list_date,notes
```

## 输出结果

### Markdown报告

回测结果会保存为Markdown格式，存储在`.results/`目录中，文件名格式为：
```
pool_XX_backtest_YYYYMMDD_HHMMSS.md
```

### 报告内容

每个Markdown报告包含：

1. **回测配置**: 参数设置、ETF池子信息
2. **绩效指标**: 年化收益率、夏普比率、最大回撤等
3. **风险分析**: 波动率、Beta、Alpha等
4. **交易统计**: 交易次数、胜率、平均持仓天数等
5. **权益曲线**: 文本形式的权益曲线数据

## 使用示例

### 示例1：回测科技类ETF池

```bash
# 回测科技龙头池（最近2年）
python run_pool_backtest.py \
    --pool_file .etf_pools/pool_01_tech_leaders.csv \
    --start_date 20220101 \
    --initial_cash 100000
```

### 示例2：批量比较不同策略

```bash
# 回测前5个池子，比较表现
python batch_backtest_pools.py \
    --start_pool 01 \
    --end_pool 05 \
    --start_date 20230101
```

## 注意事项

1. **数据缓存**: 回测前需要确保ETF的K线数据已缓存。可以使用CLI工具预先缓存：
   ```bash
   cd ..
   python cli.py cache etf --code 515980.SH
   ```

2. **环境要求**: 确保在正确的Python虚拟环境中运行脚本

3. **结果目录**: `.results/`目录会自动创建，用于存储Markdown报告

4. **备份文件**: 每次回测都会生成独立的报告文件，不会覆盖之前的结果

## 与原版区别

相比`run_backtest.py`，池子回测系统的主要区别：

1. **指定ETF池**: 通过`--pool_file`参数指定特定的ETF池子
2. **Markdown输出**: 生成Markdown格式报告而非HTML
3. **结果组织**: 报告按池子编号命名，便于管理
4. **批量支持**: 支持批量回测多个池子进行比较

## 故障排除

### 常见错误

1. **"没有成功加载任何ETF数据"**: 需要先缓存ETF的K线数据
2. **"ETF池文件不存在"**: 检查文件路径是否正确
3. **"ModuleNotFoundError"**: 确保在正确的Python环境中运行

### 检查步骤

1. 确认ETF池文件存在且格式正确
2. 确认相关ETF的K线数据已缓存
3. 检查虚拟环境是否正确激活
4. 查看错误信息获取更多详情