# 策略模块使用文档

策略模块提供两个核心组件：
- **StrategyRunner**: 策略执行引擎
- **SignalGenerator**: 实盘信号生成器

## StrategyRunner - 策略执行引擎

### 功能概述

StrategyRunner 协调所有模块，执行完整的策略流程：
1. 获取ETF池数据
2. 计算动量得分
3. 选出最佳ETF
4. 计算RSRS择时信号
5. 生成交易决策

### 快速开始

```python
from sector_etf_rotation_strategy import (
    TushareLoader,
    MomentumScorer,
    RsrsScorer,
    EtfPoolManager,
    StrategyRunner
)

# 初始化所有组件
loader = TushareLoader()
pool_manager = EtfPoolManager(loader, 'etf_pool.csv')
momentum_scorer = MomentumScorer()
rsrs_scorer = RsrsScorer()

# 创建策略执行器
runner = StrategyRunner(
    etf_pool_manager=pool_manager,
    momentum_scorer=momentum_scorer,
    rsrs_scorer=rsrs_scorer,
    data_loader=loader,
    benchmark_code='IXIC'  # 纳斯达克综合指数
)
```

### 执行单日策略

```python
# 执行指定日期的策略
result = runner.run_daily_strategy('20241010')

# 查看结果
print(f"日期: {result['date']}")
print(f"信号: {result['signal']}")  # BUY / SELL / KEEP
print(f"RSRS得分: {result['rsrs_score']:.4f}")

if result['signal'] == 'BUY':
    print(f"推荐买入: {result['selected_etf_name']}")
    print(f"动量得分: {result['momentum_scores'][result['selected_etf']]:.2f}")
```

### 返回结果说明

```python
{
    'date': '20241010',                    # 交易日期
    'signal': 'BUY',                       # 交易信号
    'selected_etf': '159819.SZ',           # 选中的ETF代码
    'selected_etf_name': '人工智能ETF',     # ETF名称
    'momentum_scores': {                   # 所有ETF的动量得分
        '159819.SZ': 156.32,
        '515050.SH': 142.18,
        ...
    },
    'rsrs_score': 0.85,                    # RSRS得分
    'valid_etf_count': 9,                  # 有效ETF数量
    'benchmark_close': 18234.56            # 基准收盘价
}
```

### 生成信号报告

```python
# 执行策略
result = runner.run_daily_strategy('20241010')

# 生成人类可读的报告
report = runner.generate_signal_report(result)
print(report)
```

报告示例：
```
================================================================================
20241010 交易信号报告
================================================================================

【择时信号】 🟢 BUY
  RSRS得分: 0.8500

【推荐操作】 买入
  推荐标的: 人工智能ETF (159819.SZ)
  动量得分: 156.32

【动量排名】 Top 5
  👑 人工智能ETF (159819.SZ): 156.32
  2. 芯片ETF (159995.SZ): 142.18
  3. 5G ETF (515050.SH): 138.76
  ...

【统计信息】
  有效ETF数量: 9
  基准收盘价: 18234.56

================================================================================
⚠️ 风险提示: 本信号仅供参考，不构成投资建议
================================================================================
```

### 多日策略执行（用于回测）

```python
# 执行一段时间的策略
df_results = runner.run_multi_day_strategy(
    start_date='20240901',
    end_date='20240930',
    verbose=True
)

# 查看结果
print(f"\n总交易日: {len(df_results)}")
print("\n信号统计:")
print(df_results['signal'].value_counts())

# 查看买入信号的日期
buy_dates = df_results[df_results['signal'] == 'BUY']
print(f"\n买入信号: {len(buy_dates)} 次")
for _, row in buy_dates.iterrows():
    print(f"  {row['date']}: {row['selected_etf_name']}")
```

### 数据缓存

```python
# 使用缓存加速数据获取
etf_data = runner.get_etf_data(
    etf_code='159819.SZ',
    start_date='20240101',
    end_date='20241010',
    use_cache=True  # 启用缓存
)

# 清空缓存
runner.clear_cache()
```

### 完整示例

```python
from sector_etf_rotation_strategy import *

# 1. 初始化
loader = TushareLoader()
pool_manager = EtfPoolManager(loader, 'etf_pool.csv')
runner = StrategyRunner(
    etf_pool_manager=pool_manager,
    momentum_scorer=MomentumScorer(),
    rsrs_scorer=RsrsScorer(),
    data_loader=loader
)

# 2. 执行策略
result = runner.run_daily_strategy('20241010')

# 3. 生成报告
report = runner.generate_signal_report(result)
print(report)

# 4. 保存结果
import json
with open('signal_20241010.json', 'w', encoding='utf-8') as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
```

## SignalGenerator - 信号生成器

### 功能概述

SignalGenerator 为实盘交易生成每日信号，提供多种报告格式。

### 快速开始

```python
from sector_etf_rotation_strategy import SignalGenerator

# 初始化（基于StrategyRunner）
signal_gen = SignalGenerator(strategy_runner=runner)

# 生成今日信号
signal = signal_gen.generate_today_signal()

# 显示报告
report = signal_gen.format_signal_report(signal, style='detailed')
print(report)
```

### 生成信号

```python
# 生成今日信号（自动使用当前日期）
signal = signal_gen.generate_today_signal()

# 生成指定日期信号
signal = signal_gen.generate_today_signal('20241010')

# 生成最新交易日信号（自动查找最近7天）
signal = signal_gen.generate_latest_signal()
```

### 报告格式

#### 1. 详细报告（detailed）

```python
report = signal_gen.format_signal_report(signal, style='detailed')
```

包含完整的信号分析、操作建议和动量排名。

#### 2. 简洁报告（simple）

```python
report = signal_gen.format_signal_report(signal, style='simple')
```

输出示例：
```
[20241010] BUY | 买入: 人工智能ETF (159819.SZ) | RSRS: 0.8500
```

#### 3. Markdown报告（markdown）

```python
report = signal_gen.format_signal_report(signal, style='markdown')
```

适合发布到文档或博客。

### 保存报告

```python
# 保存详细报告
signal_gen.save_signal_report(
    signal,
    filename='signal_20241010.txt',
    style='detailed'
)

# 保存Markdown报告
signal_gen.save_signal_report(
    signal,
    filename='signal_20241010.md',
    style='markdown'
)
```

### 获取信号摘要

```python
# 获取简化的信号摘要（用于程序化处理）
summary = signal_gen.get_signal_summary(signal)

print(summary)
# {
#     'date': '20241010',
#     'signal': 'BUY',
#     'rsrs_score': 0.85,
#     'valid_etf_count': 9,
#     'target_etf': '159819.SZ',
#     'target_etf_name': '人工智能ETF',
#     'momentum_score': 156.32
# }
```

### 自动化工作流

```python
# 每日自动生成信号的脚本
from sector_etf_rotation_strategy import *
from datetime import datetime

def daily_signal_workflow():
    # 初始化
    loader = TushareLoader()
    pool_manager = EtfPoolManager(loader, 'etf_pool.csv')
    runner = StrategyRunner(
        etf_pool_manager=pool_manager,
        momentum_scorer=MomentumScorer(),
        rsrs_scorer=RsrsScorer(),
        data_loader=loader
    )
    signal_gen = SignalGenerator(runner)
    
    # 生成信号
    try:
        signal = signal_gen.generate_latest_signal()
        
        # 保存多种格式
        date_str = signal['date']
        signal_gen.save_signal_report(signal, f'signals/signal_{date_str}.txt', 'detailed')
        signal_gen.save_signal_report(signal, f'signals/signal_{date_str}.md', 'markdown')
        
        # 如果是买入信号，发送通知（示例）
        if signal['signal'] == 'BUY':
            send_notification(f"买入信号: {signal['selected_etf_name']}")
        
        print(f"✅ 信号生成完成: {date_str}")
        
    except Exception as e:
        print(f"❌ 信号生成失败: {e}")

# 运行
daily_signal_workflow()
```

### 完整示例：每日信号邮件

```python
from sector_etf_rotation_strategy import *
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

def send_daily_signal_email():
    # 生成信号
    loader = TushareLoader()
    pool_manager = EtfPoolManager(loader, 'etf_pool.csv')
    runner = StrategyRunner(
        etf_pool_manager=pool_manager,
        momentum_scorer=MomentumScorer(),
        rsrs_scorer=RsrsScorer(),
        data_loader=loader
    )
    signal_gen = SignalGenerator(runner)
    
    signal = signal_gen.generate_latest_signal()
    
    # 生成报告
    txt_report = signal_gen.format_signal_report(signal, 'detailed')
    html_report = signal_gen.format_signal_report(signal, 'markdown')
    
    # 发送邮件（示例）
    msg = MIMEMultipart('alternative')
    msg['Subject'] = f"ETF轮动策略 - {signal['date']} 交易信号"
    msg['From'] = 'your_email@example.com'
    msg['To'] = 'recipient@example.com'
    
    # 添加文本和HTML部分
    part1 = MIMEText(txt_report, 'plain', 'utf-8')
    msg.attach(part1)
    
    # 发送邮件（需配置SMTP服务器）
    # smtp.send_message(msg)
    
    print("✅ 邮件已发送")
```

## 策略参数配置

### 不同市场环境的配置

#### 牛市配置（激进）
```python
runner = StrategyRunner(
    etf_pool_manager=pool_manager,
    momentum_scorer=MomentumScorer(window_days=15),
    rsrs_scorer=RsrsScorer(threshold=0.6),
    data_loader=loader
)
```

#### 熊市配置（保守）
```python
runner = StrategyRunner(
    etf_pool_manager=pool_manager,
    momentum_scorer=MomentumScorer(window_days=30),
    rsrs_scorer=RsrsScorer(threshold=0.8, ma_window=60),
    data_loader=loader
)
```

#### 震荡市配置（平衡）
```python
runner = StrategyRunner(
    etf_pool_manager=pool_manager,
    momentum_scorer=MomentumScorer(window_days=20),
    rsrs_scorer=RsrsScorer(threshold=0.7),
    data_loader=loader
)
```

## 常见问题

### Q1: 策略执行失败怎么办？

检查：
- 网络连接是否正常
- Tushare Token是否有效
- 日期是否为交易日
- ETF池是否有足够的有效数据

### Q2: 如何自定义Benchmark？

```python
runner = StrategyRunner(
    etf_pool_manager=pool_manager,
    momentum_scorer=MomentumScorer(),
    rsrs_scorer=RsrsScorer(),
    data_loader=loader,
    benchmark_code='000300.SH'  # 使用沪深300
)
```

### Q3: 信号频繁切换怎么办？

调整RSRS阈值：
```python
rsrs_scorer = RsrsScorer(threshold=0.8)  # 提高阈值
```

### Q4: 如何并行处理多个策略？

```python
from concurrent.futures import ThreadPoolExecutor

def run_strategy_for_date(date):
    result = runner.run_daily_strategy(date)
    return result

dates = ['20241001', '20241002', '20241003']

with ThreadPoolExecutor(max_workers=3) as executor:
    results = list(executor.map(run_strategy_for_date, dates))
```

## 最佳实践

### 1. 错误处理

```python
def safe_run_strategy(runner, date, retries=3):
    for i in range(retries):
        try:
            return runner.run_daily_strategy(date)
        except Exception as e:
            print(f"尝试 {i+1}/{retries} 失败: {e}")
            if i < retries - 1:
                import time
                time.sleep(5)
    return None
```

### 2. 日志记录

```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('strategy.log'),
        logging.StreamHandler()
    ]
)

try:
    result = runner.run_daily_strategy('20241010')
    logging.info(f"策略执行成功: {result['signal']}")
except Exception as e:
    logging.error(f"策略执行失败: {e}")
```

### 3. 结果持久化

```python
import pandas as pd
from datetime import datetime

def save_signal_to_database(signal):
    # 转换为DataFrame
    df = pd.DataFrame([{
        'timestamp': datetime.now(),
        'trade_date': signal['date'],
        'signal': signal['signal'],
        'etf_code': signal.get('selected_etf'),
        'etf_name': signal.get('selected_etf_name'),
        'rsrs_score': signal['rsrs_score'],
        'momentum_score': signal['momentum_scores'].get(signal.get('selected_etf'))
    }])
    
    # 追加到CSV
    df.to_csv('signals_history.csv', mode='a', header=False, index=False)
```

## 参考资料

- [核心模块文档](core.md) - 动量和RSRS算法详解
- [回测文档](backtest.md) - 历史回测使用
- [PRD文档](PRD.md) - 完整策略原理

