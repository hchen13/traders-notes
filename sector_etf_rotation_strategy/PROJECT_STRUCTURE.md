# 项目结构说明

## 核心目录

### `backtest/` - 回测引擎（新增）
模块化的回测系统核心
- `__init__.py` - 模块初始化
- `portfolio.py` - 投资组合管理类
- `data_preparation.py` - 数据准备类
- `scoring.py` - 打分计算引擎
- `backtester.py` - 主回测引擎类

### `core/` - 核心模块
策略的基础组件
- `momentum_scorer.py` - 动量打分器
- `rsrs_scorer.py` - RSRS打分器
- `etf_pool_manager.py` - ETF池管理

### `data/` - 数据层
数据加载和处理
- `tushare_loader.py` - Tushare 数据加载器
- `index_data_helper.py` - 指数数据助手

### `analytics/` - 分析模块
回测分析和统计
- `metrics.py` - 性能指标计算
- `trades.py` - 交易统计分析

### `visualization/` - 可视化
交互式图表和报告生成
- `backtest_dashboard.py` - 回测仪表板
- `candlestick_plotter.py` - K线图绘制
- `visualization_engine.py` - 可视化引擎

### `strategy/` - 策略
交易信号生成和执行
- `signal_generator.py` - 信号生成器
- `strategy_runner.py` - 策略运行器

### `tests/` - 测试
单元测试和集成测试
- `test_visualization.py` - 可视化测试
- `test_refactoring.py` - 重构验证测试
- `interactive_test.py` - 交互式测试

### `utils/` - 工具
辅助工具函数
- `cache_manager.py` - 缓存管理

### `docs/` - 文档
完整的项目文档
- 详细的API文档和使用指南

## 入口文件

### `run_backtest.py` （推荐）
精简的回测入口脚本（106行）
- 参数配置
- 组件初始化
- 执行完整的回测流程

```bash
python run_backtest.py
```

### `play.py` （保留）
原始的回测脚本（1129行）
- 保留用于参考或向后兼容

### `cli.py`
命令行工具接口

## 配置文件

- `etf_pool.csv` - ETF池配置
- `.env` - 环境变量配置

## 输出文件

- `backtest_complete_report.html` - 回测报告（生成）
- `rsrs_analysis.md` - RSRS分析结果

## 快速开始

### 方法1：使用新的入口脚本（推荐）
```bash
cd sector_etf_rotation_strategy
python run_backtest.py
```

### 方法2：自定义回测
```python
from backtest import Backtester
from data.tushare_loader import TushareLoader
from core.etf_pool_manager import EtfPoolManager
from core.momentum_scorer import MomentumScorer
from core.rsrs_scorer import RsrsScorer

# 初始化组件
loader = TushareLoader()
etf_pool_manager = EtfPoolManager(loader, config_file="etf_pool.csv")
momentum_scorer = MomentumScorer(window_days=20, min_data_days=25)
rsrs_scorer = RsrsScorer(rsrs_window=20, ma_window=20, ...)

# 创建回测引擎
backtester = Backtester(
    loader=loader,
    etf_pool_manager=etf_pool_manager,
    momentum_scorer=momentum_scorer,
    rsrs_scorer=rsrs_scorer,
    params={'initial_cash': 100000, 'top_k': 2, ...}
)

# 执行回测
backtester.prepare_data(start_date="20100101", end_date="20251024")
backtester.calculate_scores()
backtester.run()
backtester.generate_report()
backtester.print_summary()
```

## 模块依赖关系

```
run_backtest.py
    ↓
backtest/backtester.py (主回测引擎)
    ├── backtest/portfolio.py (投资组合)
    ├── backtest/data_preparation.py (数据准备)
    ├── backtest/scoring.py (打分计算)
    ├── data/tushare_loader.py (数据加载)
    ├── core/ (打分器)
    ├── analytics/ (分析模块)
    └── visualization/ (可视化)
```

## 重要特性

- ✅ **模块化架构** - 清晰的职责划分
- ✅ **完整的回测** - 包括数据准备、打分、执行、报告
- ✅ **性能分析** - 30+专业指标
- ✅ **交易分析** - 单笔盈亏、胜率、交易对统计
- ✅ **可视化报告** - 交互式仪表板
- ✅ **数据缓存** - 自动缓存Tushare数据
- ✅ **次日成交** - 模拟真实交易环境

## 版本信息

- Python: 3.11+
- 主要依赖: pandas, numpy, plotly, tushare

