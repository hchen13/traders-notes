# CLI 命令行工具使用指南

> 行业ETF轮动策略的命令行接口

---

## 目录

- [简介](#简介)
- [安装与配置](#安装与配置)
- [快速开始](#快速开始)
- [命令详解](#命令详解)
  - [signal - 生成交易信号](#signal-生成交易信号)
  - [pool - 管理ETF池](#pool-管理etf池)
  - [backtest - 执行回测](#backtest-执行回测)
- [使用场景](#使用场景)
- [常见问题](#常见问题)
- [最佳实践](#最佳实践)

---

## 简介

`cli.py` 是行业ETF轮动策略的命令行工具，提供了三个核心功能：

- 📊 **生成交易信号** - 快速生成今日或指定日期的交易信号
- 🎯 **管理ETF池** - 添加、删除、查看ETF标的
- 📈 **执行回测** - 在历史数据上测试策略表现

### 特点

✅ **简单易用** - 命令直观，参数清晰  
✅ **即开即用** - 自动初始化配置  
✅ **多种格式** - 支持detailed/simple/markdown输出  
✅ **导出友好** - 可导出CSV/JSON格式数据  

---

## 安装与配置

### 1. 环境准备

确保已安装所有依赖：

```bash
cd sector_etf_rotation_strategy
pip install -r requirements.txt
```

### 2. 配置Tushare Token

编辑 `data/tushare_loader.py` 或设置环境变量：

```bash
export TUSHARE_TOKEN="your_token_here"
```

### 3. 设置CLI快捷命令（推荐）

项目提供了CLI包装脚本，可以简化命令调用：

```bash
# CLI脚本已经是可执行的
cd sector_etf_rotation_strategy
./cli --help

# 如果遇到权限问题，运行：
chmod +x cli
```

**使用方式对比**：

| 传统方式 | 简化方式 |
|---------|---------|
| `python cli.py pool list` | `./cli pool list` |
| `python cli.py signal` | `./cli signal` |
| `python cli.py pool add 芯片` | `./cli pool add 芯片` |

### 4. 测试安装

```bash
./cli --help
```

如果看到帮助信息，说明安装成功！

**注意**：
- CLI脚本仅在项目目录下可用（不是全局命令）
- 脚本会自动激活虚拟环境（如果存在）
- 本文档后续示例将使用简化语法 `./cli`

---

## 快速开始

### 第一次使用

```bash
# 1. 查看ETF池（首次会自动创建）
./cli pool list

# 2. 生成今日交易信号
./cli signal

# 3. 执行一个简单回测
./cli backtest --start 20240901 --end 20240930
```

### 日常使用

```bash
# 每日早上运行
./cli signal --format markdown --save
```

---

## 命令详解

### signal - 生成交易信号

生成指定日期（默认今日）的交易信号，包括市场择时、动量评分和持仓建议。

#### 基本用法

```bash
python cli.py signal [选项]
```

#### 选项说明

| 选项 | 说明 | 默认值 |
|------|------|--------|
| `--date YYYYMMDD` | 指定日期 | 今天 |
| `--format FORMAT` | 报告格式 | detailed |
| `--save` | 保存到文件 | 否 |
| `--config FILE` | ETF池配置 | etf_pool.csv |

#### 报告格式

1. **detailed** - 详细格式（默认）
   - 市场择时信号（RSRS）
   - 前5名动量评分
   - 持仓建议
   - 风险提示

2. **simple** - 简洁格式
   - 仅核心信息
   - 适合快速查看

3. **markdown** - Markdown格式
   - 结构化文档
   - 易于分享和存档
   - 适合生成报告

#### 使用示例

**示例1：生成今日信号**

```bash
python cli.py signal
```

输出：
```
初始化组件...

生成 20241016 的交易信号...

==================== 交易信号报告 ====================
日期: 2024-10-16

【市场择时】
RSRS信号: BUY
市场状态: 建议持仓

【动量排名 TOP 5】
1. 512480 (半导体ETF) - 动量得分: 0.85
2. 159995 (芯片ETF) - 动量得分: 0.82
3. 515790 (光伏ETF) - 动量得分: 0.78
4. 516160 (新能源车ETF) - 动量得分: 0.75
5. 512010 (医药ETF) - 动量得分: 0.72

【持仓建议】
✅ 建议持仓以下ETF:
  - 512480 (半导体ETF)
  - 159995 (芯片ETF)
  - 515790 (光伏ETF)

【风险提示】
- 建议持仓比例: 60-80%
- 剩余资金保持现金
=====================================================
```

**示例2：生成指定日期信号**

```bash
python cli.py signal --date 20241010
```

**示例3：生成Markdown报告并保存**

```bash
python cli.py signal --format markdown --save
```

会保存到：`signals/signal_20241016.md`

**示例4：使用自定义ETF池**

```bash
python cli.py signal --config my_pool.csv
```

#### 输出文件结构

启用 `--save` 后，文件保存位置：

```
signals/
├── signal_20241016_detailed.txt    # detailed格式
├── signal_20241016_simple.txt      # simple格式
└── signal_20241016.md              # markdown格式
```

---

### pool - 管理ETF池

管理策略使用的ETF标的池，包括查看、添加、删除和验证操作。

#### 基本用法

```bash
python cli.py pool <操作> [选项]
```

#### 操作类型

| 操作 | 说明 |
|------|------|
| `list` | 列出所有ETF |
| `add` | 添加ETF |
| `remove` | 删除ETF |
| `validate` | 验证ETF池 |
| `fix` | 修复ETF池数据 |

#### 选项说明

| 选项 | 说明 | 使用场景 |
|------|------|----------|
| `query` | ETF代码或名称（位置参数） | add/remove操作 |
| `--config FILE` | 配置文件 | 所有操作 |
| `--dry-run` | 仅预览，不实际修改 | fix操作 |
| `--force` | 不询问确认，直接修复 | fix操作 |
| `--backup` | 修复时备份原文件（默认不备份） | fix操作 |

#### 使用示例

**示例1：查看ETF池**

```bash
python cli.py pool list
```

输出：
```
==================== ETF池信息 ====================
共 10 个ETF

代码      名称           行业        上市日期
----------------------------------------------------
512480   半导体ETF      科技        20200716
159995   芯片ETF        科技        20201215
515790   光伏ETF        新能源      20210118
516160   新能源车ETF    新能源      20210629
512010   医药ETF        医药        20130916
...
====================================================
```

**示例2：搜索并添加ETF（新语法）**

```bash
./cli pool add 芯片
```

交互式添加：
```
搜索 '芯片' 相关ETF...

找到以下ETF:
1. 159995.SZ - 芯片ETF
2. 512480.SH - 半导体ETF
3. 515180.SH - 碳中和ETF

请选择要添加的ETF (输入序号，0取消): 1
✅ 成功添加: 159995.SZ - 芯片ETF
```

也可以直接指定代码：
```bash
./cli pool add 159995.SZ
```

**示例3：删除ETF（新语法）**

```bash
./cli pool remove 512480.SH
```

确认提示：
```
✅ 已删除: 512480.SH
```

**示例4：验证ETF池**

```bash
./cli pool validate
```

检查项：
```
验证ETF池...

✅ 配置文件格式正确
✅ 所有ETF代码有效
✅ 数据完整性检查通过

验证完成！
```

**示例5：修复ETF池数据（新功能）**

```bash
./cli pool fix
```

修复过程：
```
开始验证ETF池...
共 9 个ETF需要验证

[1/9] 验证 515980.SH... ✅
[2/9] 验证 515880.SH... ✅
[3/9] 验证 562500.SH... ✅
[4/9] 验证 517200.SH... ✅
[5/9] 验证 159755.SZ... ✅
[6/9] 验证 588200.SH... ✅
[7/9] 验证 159851.SZ... ✅
[8/9] 验证 513110.SH... ✅
[9/9] 验证 159928.SZ... ✅

✅ 所有 9 个ETF代码有效

修复预览:
====================================================================================================
代码            字段            当前值                          修复后值                        
----------------------------------------------------------------------------------------------------
515880.SH      etf_name       5G通信ETF                       通信ETF                         
515880.SH      index_name     中证5G通信主题指数               中证全指通信设备指数                
====================================================================================================

是否应用修复? [y/N]: y
✅ 修复完成！已更新 9 个ETF
```

**注意**：默认不备份原文件，如需备份请使用`--backup`选项。

**示例6：预览修复（不实际修改）**

```bash
./cli pool fix --dry-run
```

**示例7：强制修复（不询问）**

```bash
./cli pool fix --force
```

**示例8：修复并备份**

```bash
./cli pool fix --backup
```

#### ETF池配置文件格式

`etf_pool.csv` 格式：

```csv
ts_code,name,list_date
512480.SH,半导体ETF,20200716
159995.SZ,芯片ETF,20201215
515790.SH,光伏ETF,20210118
```

---

### backtest - 执行回测

在历史数据上回测策略表现，输出详细的绩效指标和交易记录。

#### 基本用法

```bash
python cli.py backtest --start YYYYMMDD --end YYYYMMDD [选项]
```

#### 必选参数

| 参数 | 说明 |
|------|------|
| `--start DATE` | 开始日期 (YYYYMMDD) |
| `--end DATE` | 结束日期 (YYYYMMDD) |

#### 可选参数

| 选项 | 说明 | 默认值 |
|------|------|--------|
| `--capital FLOAT` | 初始资金 | 100000.0 |
| `--commission FLOAT` | 手续费率 | 0.0003 |
| `--export PREFIX` | 导出文件前缀 | 不导出 |
| `--config FILE` | ETF池配置 | etf_pool.csv |

#### 使用示例

**示例1：基本回测**

```bash
python cli.py backtest --start 20240901 --end 20240930
```

输出：
```
初始化组件...

执行回测: 20240901 - 20240930

[进度条显示...]
回测进度: 100% ████████████████████ 30/30 天

==================== 回测结果 ====================

【基本信息】
回测期间: 2024-09-01 至 2024-09-30
交易天数: 22天
初始资金: ¥100,000.00
期末资金: ¥108,560.00

【收益指标】
总收益率: 8.56%
年化收益率: 127.34%
最大回撤: -3.21%
夏普比率: 2.35

【交易统计】
交易次数: 8次
胜率: 75.00%
平均盈利: 1,245.60
平均亏损: -456.30
盈亏比: 2.73

【持仓分析】
持仓天数: 18天
持仓比例: 81.82%
换手率: 85.71%

====================================================
```

**示例2：自定义参数回测**

```bash
python cli.py backtest \
  --start 20240101 \
  --end 20241015 \
  --capital 500000 \
  --commission 0.0005
```

**示例3：回测并导出结果**

```bash
python cli.py backtest \
  --start 20240901 \
  --end 20240930 \
  --export backtest_sep
```

导出文件：
```
backtest_sep_trades.csv      # 交易记录
backtest_sep_daily.csv       # 每日净值
backtest_sep_metrics.json    # 绩效指标
```

**示例4：长期回测**

```bash
python cli.py backtest \
  --start 20230101 \
  --end 20241015 \
  --capital 1000000 \
  --export backtest_2023_2024
```

#### 导出文件说明

**1. 交易记录 (`*_trades.csv`)**

```csv
date,action,ts_code,name,price,shares,amount,commission
20240902,BUY,512480.SH,半导体ETF,1.245,8000,9960.00,2.99
20240905,SELL,512480.SH,半导体ETF,1.289,8000,10312.00,3.09
```

**2. 每日记录 (`*_daily.csv`)**

```csv
date,portfolio_value,cash,position_value,daily_return,cumulative_return
20240901,100000.00,100000.00,0.00,0.00,0.00
20240902,100957.01,40037.01,60920.00,0.96%,0.96%
```

**3. 绩效指标 (`*_metrics.json`)**

```json
{
  "total_return": 0.0856,
  "annual_return": 1.2734,
  "max_drawdown": -0.0321,
  "sharpe_ratio": 2.35,
  "win_rate": 0.75,
  "trade_count": 8,
  "start_date": "20240901",
  "end_date": "20240930"
}
```

---

## 使用场景

### 场景1：每日交易决策

**早盘前（9:00前）**

```bash
# 生成今日信号
python cli.py signal --format markdown --save

# 查看结果
cat signals/signal_$(date +%Y%m%d).md
```

**盘中（可选）**

```bash
# 检查ETF池是否需要调整
python cli.py pool validate
```

### 场景2：策略研究

**步骤1：回测验证**

```bash
# 回测最近3个月
python cli.py backtest \
  --start 20240716 \
  --end 20241015 \
  --export q3_2024
```

**步骤2：分析结果**

```python
import pandas as pd

# 读取交易记录
trades = pd.read_csv('q3_2024_trades.csv')
print(trades.describe())

# 读取每日净值
daily = pd.read_csv('q3_2024_daily.csv')
daily.plot(x='date', y='cumulative_return')
```

**步骤3：优化ETF池**

```bash
# 根据回测结果调整
python cli.py pool remove --code 512XXX
python cli.py pool add --query 新能源
```

### 场景3：自动化运行

**创建定时任务**

`crontab -e`:

```bash
# 每个交易日早上8:30生成信号
30 8 * * 1-5 cd /path/to/project && python cli.py signal --format markdown --save

# 每周五晚上回测
0 20 * * 5 cd /path/to/project && python cli.py backtest --start $(date -d '1 month ago' +%Y%m%d) --end $(date +%Y%m%d) --export weekly
```

**Shell脚本**

`daily_signal.sh`:

```bash
#!/bin/bash
cd /path/to/project

# 生成信号
python cli.py signal --format markdown --save

# 发送邮件通知
mail -s "今日交易信号" your@email.com < signals/signal_$(date +%Y%m%d).md
```

### 场景4：多策略测试

测试不同ETF池配置：

```bash
# 科技主题
python cli.py backtest --start 20240901 --end 20240930 \
  --config tech_pool.csv --export tech

# 消费主题  
python cli.py backtest --start 20240901 --end 20240930 \
  --config consumer_pool.csv --export consumer

# 综合配置
python cli.py backtest --start 20240901 --end 20240930 \
  --config balanced_pool.csv --export balanced
```

---

## 常见问题

### Q1: 首次运行报错找不到ETF池？

**A:** CLI会自动创建默认ETF池，如果报错检查：

```bash
# 检查配置文件
ls -la etf_pool.csv

# 手动创建
python -c "from sector_etf_rotation_strategy import EtfPoolManager; EtfPoolManager.create_default_pool('etf_pool.csv')"
```

### Q2: Tushare Token错误？

**A:** 配置Tushare Token：

```bash
# 方法1: 环境变量
export TUSHARE_TOKEN="your_token_here"

# 方法2: 修改代码
# 编辑 data/tushare_loader.py
```

### Q3: 生成信号失败"数据不足"？

**A:** 可能原因：

1. **网络问题** - 检查网络连接
2. **Token额度** - Tushare积分不足
3. **日期错误** - 指定的是非交易日

```bash
# 使用最近的交易日
python cli.py signal --date 20241015  # 确保是交易日
```

### Q4: 回测速度慢？

**A:** 优化方法：

```bash
# 1. 减小回测时间范围
python cli.py backtest --start 20241001 --end 20241015

# 2. 减少ETF池大小
python cli.py pool list  # 查看当前ETF数量

# 3. 使用缓存（下次会快很多）
```

### Q5: 如何查看详细错误信息？

**A:** 使用Python直接运行：

```bash
python -u cli.py signal 2>&1 | tee signal.log
```

### Q6: 导出的CSV乱码？

**A:** 使用UTF-8编码打开：

```python
import pandas as pd
df = pd.read_csv('backtest_trades.csv', encoding='utf-8')
```

---

## 最佳实践

### 1. 日常使用建议

✅ **每日流程**

```bash
# 1. 早上9:00前生成信号
python cli.py signal --format markdown --save

# 2. 查看信号
cat signals/signal_$(date +%Y%m%d).md

# 3. 根据信号执行交易（人工确认）
```

✅ **每周检查**

```bash
# 周五晚上回测本周表现
python cli.py backtest --start $(date -d '1 week ago' +%Y%m%d) --end $(date +%Y%m%d)
```

✅ **每月复盘**

```bash
# 月末回测整月
python cli.py backtest --start 20240901 --end 20240930 --export monthly_sep

# 优化ETF池
python cli.py pool validate
```

### 2. 数据管理

**目录结构**

```
project/
├── cli.py
├── etf_pool.csv          # ETF池配置
├── signals/              # 信号存档
│   ├── signal_20241001.md
│   ├── signal_20241002.md
│   └── ...
├── backtest/             # 回测结果
│   ├── monthly_sep_trades.csv
│   ├── monthly_sep_daily.csv
│   └── monthly_sep_metrics.json
└── logs/                 # 日志文件
    └── cli_2024.log
```

**备份重要数据**

```bash
# 每月备份
tar -czf backup_$(date +%Y%m).tar.gz etf_pool.csv signals/ backtest/
```

### 3. 性能优化

**使用数据缓存**

```python
# 在 tushare_loader.py 中启用缓存
loader = TushareLoader(cache_dir='.cache')
```

**并行回测**

```bash
# 同时回测多个配置
python cli.py backtest --start 20240901 --end 20240930 --config pool1.csv &
python cli.py backtest --start 20240901 --end 20240930 --config pool2.csv &
wait
```

### 4. 安全建议

⚠️ **不要将Token提交到版本控制**

```bash
# .gitignore
.env
*.token
config/secrets.py
```

⚠️ **定期更新依赖**

```bash
pip list --outdated
pip install --upgrade tushare pandas
```

⚠️ **验证信号结果**

```bash
# 对比多日信号
diff signals/signal_20241015.md signals/signal_20241016.md
```

### 5. 脚本示例

**自动化交易信号脚本**

`auto_signal.sh`:

```bash
#!/bin/bash

# 配置
PROJECT_DIR="/path/to/project"
EMAIL="your@email.com"
LOG_FILE="logs/cli_$(date +%Y%m%d).log"

cd $PROJECT_DIR

# 生成信号
echo "$(date): 生成交易信号..." >> $LOG_FILE
python cli.py signal --format markdown --save >> $LOG_FILE 2>&1

if [ $? -eq 0 ]; then
    echo "$(date): 信号生成成功" >> $LOG_FILE
    # 发送邮件
    mail -s "交易信号 $(date +%Y-%m-%d)" $EMAIL < signals/signal_$(date +%Y%m%d).md
else
    echo "$(date): 信号生成失败" >> $LOG_FILE
    # 发送告警
    echo "CLI执行失败，请检查日志" | mail -s "告警: 信号生成失败" $EMAIL
fi
```

**周度回测脚本**

`weekly_backtest.sh`:

```bash
#!/bin/bash

START_DATE=$(date -d '1 week ago' +%Y%m%d)
END_DATE=$(date +%Y%m%d)
EXPORT_PREFIX="weekly_$(date +%Y%m%d)"

python cli.py backtest \
  --start $START_DATE \
  --end $END_DATE \
  --export $EXPORT_PREFIX

# 生成报告
python analyze_backtest.py $EXPORT_PREFIX
```

---

## 相关文档

- [快速开始](quickstart.md) - 完整的安装和配置指南
- [策略文档](strategy.md) - 策略原理和参数说明
- [回测文档](backtest.md) - 回测系统详细说明
- [数据文档](data.md) - 数据获取和处理

---

## 总结

CLI工具提供了策略的完整命令行接口：

| 命令 | 用途 | 频率 |
|------|------|------|
| `signal` | 生成交易信号 | 每日 |
| `pool` | 管理ETF池 | 按需 |
| `backtest` | 执行回测 | 每周/每月 |

**推荐工作流**：

```bash
# 每日
python cli.py signal --save

# 每周
python cli.py backtest --start $(date -d '1 week ago' +%Y%m%d) --end $(date +%Y%m%d)

# 每月
python cli.py pool validate
python cli.py backtest --start $(date -d '1 month ago' +%Y%m%d) --end $(date +%Y%m%d) --export monthly
```

---

*文档更新日期: 2024-10-16*

