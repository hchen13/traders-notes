# 行业ETF轮动策略

基于斜率动量和RSRS择时的量化交易策略，在2020-2025年回测期间实现五年10倍收益。

## 📊 策略概述

### 核心思想
在一篮子行业ETF中，定期选择表现最好的进行持仓，表现差的踢出去。

### 策略特点
- **动量打分**：线性回归斜率 × R² × 10000，量化趋势稳定性
- **RSRS择时**：阻力支撑相对强度，判断市场强弱
- **双重确认**：买入需要RSRS强势+均线上升，卖出仅需RSRS弱势（快速止损）

### 历史表现（2020-2025）
- 📈 **总收益**：五年10倍（+916%）
- 📊 **年化收益率**：51.39%
- 💎 **夏普比率**：1.46
- ⚠️ **风险提示**：ETF池偏向科技类，存在一定过拟合风险

## 🚀 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

核心依赖：
- `pandas`, `numpy` - 数据处理
- `scikit-learn` - 线性回归
- `tushare` - 数据获取
- `python-dotenv` - 环境变量
- `plotly` - 可视化
- `pytest` - 测试（可选）

### 配置环境

1. 获取Tushare Token（免费注册：https://tushare.pro）
2. 创建 `.env` 文件：

```bash
echo "TUSHARE_TOKEN=你的token" > .env
```

### 运行完整示例

```bash
python sector_etf_rotation_strategy/example_full_workflow.py
```

这将执行：
1. ✅ 初始化所有组件
2. ✅ 生成实盘交易信号
3. ✅ 执行历史回测
4. ✅ 生成可视化报告

## 📚 模块说明

### 核心模块

#### 1. MomentumScorer（动量打分器）
```python
from sector_etf_rotation_strategy import MomentumScorer

scorer = MomentumScorer(window_days=20, min_data_days=25)
score = scorer.calculate_momentum_score(price_series)
```

#### 2. RsrsScorer（RSRS择时器）
```python
from sector_etf_rotation_strategy import RsrsScorer

rsrs = RsrsScorer(indicator_type='right_skew', threshold=0.7)
signal = rsrs.generate_signal(close_prices, high_prices, low_prices)
```

#### 3. EtfPoolManager（ETF池管理器）
```python
from sector_etf_rotation_strategy import EtfPoolManager, TushareLoader

loader = TushareLoader()
pool_manager = EtfPoolManager(loader, 'etf_pool.csv')
pool_manager.display_pool()
```

### 策略模块

#### 4. StrategyRunner（策略执行器）
```python
from sector_etf_rotation_strategy import StrategyRunner

runner = StrategyRunner(
    etf_pool_manager=pool_manager,
    momentum_scorer=scorer,
    rsrs_scorer=rsrs,
    data_loader=loader
)

result = runner.run_daily_strategy('20241010')
```

#### 5. SignalGenerator（信号生成器）
```python
from sector_etf_rotation_strategy import SignalGenerator

signal_gen = SignalGenerator(strategy_runner=runner)
signal = signal_gen.generate_today_signal()
report = signal_gen.format_signal_report(signal)
print(report)
```

### 回测模块

#### 6. Backtester（回测引擎）
```python
from sector_etf_rotation_strategy import Backtester

backtester = Backtester(
    strategy_runner=runner,
    initial_capital=100000.0,
    commission=0.0003
)

result = backtester.run_backtest('20200101', '20250930')
backtester.display_metrics()
```

### 可视化模块

#### 7. VisualizationEngine（可视化引擎）
```python
from sector_etf_rotation_strategy import VisualizationEngine

vis = VisualizationEngine(theme='light')

# K线图
fig = vis.create_candlestick_chart(
    etf_data=df,
    etf_name='人工智能ETF',
    show_volume=True,
    show_regression=True
)
fig.show()

# 回测仪表盘
fig = vis.create_backtest_dashboard(
    backtest_result=result,
    trades=result['trades'],
    equity_curve=result['equity_curve']
)
vis.export_html(fig, 'backtest_dashboard.html')
```

## 📖 使用示例

### 示例1：生成今日交易信号

```python
from sector_etf_rotation_strategy import *

# 初始化
loader = TushareLoader()
pool_manager = EtfPoolManager(loader, 'etf_pool.csv')
runner = StrategyRunner(
    etf_pool_manager=pool_manager,
    momentum_scorer=MomentumScorer(),
    rsrs_scorer=RsrsScorer(),
    data_loader=loader
)

# 生成信号
signal_gen = SignalGenerator(runner)
signal = signal_gen.generate_today_signal()
print(signal_gen.format_signal_report(signal))
```

### 示例2：执行回测

```python
# 创建回测器
backtester = Backtester(
    strategy_runner=runner,
    initial_capital=100000.0
)

# 执行回测
result = backtester.run_backtest(
    start_date='20200101',
    end_date='20250930',
    verbose=True
)

# 显示结果
backtester.display_metrics()
backtester.export_trades('trades.csv')
```

### 示例3：可视化分析

```python
# 创建可视化引擎
vis = VisualizationEngine(theme='light')

# 多ETF对比
etf_data_dict = {
    'AI ETF': loader.get_etf_daily('159819.SZ', '20240101', '20241010'),
    '5G ETF': loader.get_etf_daily('515050.SH', '20240101', '20241010'),
}
fig = vis.create_multi_etf_comparison(etf_data_dict, mode='normalized')
fig.show()

# 回测仪表盘
fig = vis.create_backtest_dashboard(
    backtest_result=result,
    trades=result['trades'],
    equity_curve=result['equity_curve']
)
vis.export_html(fig, 'dashboard.html')
```

## 🎯 默认ETF池

策略默认包含9个行业ETF（可自定义）：

| ETF名称 | 代码 | 类型 |
|---------|------|------|
| 人工智能ETF | 159819.SZ | 科技 |
| 5G通信ETF | 515050.SH | 科技 |
| 机器人ETF | 159770.SZ | 科技 |
| 互联网ETF | 159792.SZ | 科技 |
| 电池ETF | 159755.SZ | 新能源 |
| 科创芯片ETF | 588590.SH | 科技 |
| 金融科技ETF | 159851.SZ | 科技 |
| 纳指ETF | 513100.SH | 科技 |
| 消费ETF | 159928.SZ | 消费 |

**特点**：8个科技类 + 1个消费类，适合AI科技牛市风格。

## ⚙️ 参数配置

### 动量打分参数
- `window_days`: 20天（动量计算窗口）
- `min_data_days`: 25天（最小数据要求）

### RSRS择时参数
- `indicator_type`: 'right_skew'（右偏标准分）
- `rsrs_window`: 18天（回归窗口）
- `zscore_window`: 600天（Z-score窗口）
- `threshold`: 0.7（信号阈值）
- `ma_window`: 20天（均线窗口）

### 回测参数
- `initial_capital`: 100000.0（初始资金）
- `commission`: 0.0003（万三手续费）
- `slippage`: 0.0001（万一滑点）

## 📁 项目结构

```
sector_etf_rotation_strategy/
├── README.md                  # 本文件
├── __init__.py               # 主包
├── cli.py                    # 命令行工具
├── example_full_workflow.py  # 完整工作流示例
├── etf_pool.csv             # ETF池配置
│
├── docs/                     # 📖 文档目录
│   ├── quickstart.md        # 快速开始指南
│   ├── PRD.md               # 产品需求文档
│   ├── data.md              # 数据模块文档
│   ├── core.md              # 核心算法文档
│   ├── strategy.md          # 策略模块文档
│   ├── backtest.md          # 回测模块文档
│   └── visualization.md     # 可视化文档
│
├── data/                     # 数据模块
│   ├── tushare_loader.py    # Tushare数据加载器
│   └── index_data_helper.py # 指数数据辅助
│
├── core/                     # 核心算法模块
│   ├── momentum_scorer.py   # 动量打分器
│   ├── rsrs_scorer.py       # RSRS择时器
│   └── etf_pool_manager.py  # ETF池管理器
│
├── strategy/                 # 策略模块
│   ├── strategy_runner.py   # 策略执行引擎
│   └── signal_generator.py  # 信号生成器
│
├── backtest/                 # 回测模块
│   └── backtester.py        # 回测引擎
│
├── visualization/            # 可视化模块
│   ├── visualization_engine.py    # 可视化引擎
│   ├── candlestick_plotter.py    # K线图绘制器
│   ├── rsrs_analyzer.py          # RSRS分析器
│   ├── backtest_dashboard.py     # 回测仪表盘
│   └── interactive_components.py # 交互组件
│
└── tests/                    # 测试文件
    ├── interactive_test.py
    └── test_visualization.py
```

## 🔧 自定义配置

### 修改ETF池

编辑 `etf_pool.csv`：

```csv
etf_code,etf_name,index_name,list_date,notes
159819.SZ,人工智能ETF,中证人工智能产业指数,20190812,科技类
515050.SH,5G通信ETF,中证5G通信主题指数,20190916,通信类
...
```

或使用交互式添加：

```python
pool_manager.add_etf_interactive('芯片')  # 按名称搜索
pool_manager.add_etf_interactive('159995.SZ')  # 按代码添加
```

### 调整参数

```python
# 自定义动量参数
momentum_scorer = MomentumScorer(
    window_days=30,      # 改为30天动量
    min_data_days=35
)

# 自定义RSRS参数
rsrs_scorer = RsrsScorer(
    indicator_type='modified',  # 改用修正标准分
    threshold=0.8,              # 提高阈值
    rsrs_window=20,
    zscore_window=500
)
```

## 📊 输出文件

运行策略后会生成以下文件：

### 信号报告
- `signal_YYYYMMDD.txt` - 详细信号报告
- `signal_YYYYMMDD.md` - Markdown格式报告

### 回测结果
- `backtest_trades.csv` - 交易记录
- `backtest_daily.csv` - 每日净值记录
- `backtest_metrics.json` - 性能指标

### 可视化图表
- `etf_candlestick.html` - ETF K线图
- `etf_comparison.html` - 多ETF对比图
- `backtest_dashboard.html` - 回测仪表盘

## ⚠️ 风险提示

1. **过拟合风险**：ETF池偏向科技类，存在风格漂移风险
2. **市场变化**：策略在2023年后表现突出（AI科技牛市），未来市场风格变化可能影响表现
3. **参数敏感性**：策略参数需要根据市场环境调整
4. **数据质量**：依赖准确的历史数据

**本项目仅供学习研究使用，不构成任何投资建议。投资有风险，入市需谨慎。**

## 📚 文档

### 快速开始
- [快速开始指南](docs/quickstart.md) - 5分钟上手

### 模块文档
- [数据模块](docs/data.md) - TushareLoader 和 IndexDataHelper
- [核心算法](docs/core.md) - MomentumScorer、RsrsScorer、EtfPoolManager
- [策略模块](docs/strategy.md) - StrategyRunner 和 SignalGenerator
- [回测模块](docs/backtest.md) - Backtester 使用指南
- [可视化](docs/visualization.md) - VisualizationEngine 使用指南

### 设计文档
- [PRD需求文档](docs/PRD.md) - 完整的策略原理和设计

## 📚 参考资料

- 原始文章：[《Claude Code 开发100个量化策略：行业ETF轮动策略（五年10倍）》](https://mp.weixin.qq.com/s/F1XeqhM2m594G9BUR0BX0w)
- 光大证券研报：[《基于阻力支撑相对强度的市场择时》](https://quant.show/wp-content/uploads/2020/07/887b1b26e88c3f6ce74ce3438907add4.pdf)（2017年）
- Tushare API文档：https://tushare.pro/document/2

## 📝 开发日志

- **v1.0.0** (2025-10-13)
  - ✅ 完成所有核心模块开发
  - ✅ 实现完整的回测框架
  - ✅ 集成Plotly交互式可视化
  - ✅ 提供完整的使用示例和文档

## 📧 联系方式

- 项目地址：https://github.com/your-repo/traders-notes
- 问题反馈：GitHub Issues

## 📄 许可证

本项目采用 MIT 许可证。详见 LICENSE 文件。

