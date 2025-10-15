# 交易策略实验室 (Traders Notes)

这是一个灵活的量化交易策略研发和实验项目，致力于基于科学理论和严谨验证开发高质量的交易策略。项目采用去中心化的模块化架构，按需创建研究模块。

## 项目特色

- **灵活架构**: 按需创建独立的研究模块，不受预设目录结构限制
- **科学性导向**: 所有策略基于扎实的金融经济学理论
- **专业团队**: 配备量化金融分析师、交易工程师、需求分析师等专业AI代理
- **完整流程**: 从策略构思到生产部署的全流程支持
- **风险控制**: 将风险管理作为策略设计的核心要素

## 技术栈

- **Python 3.9+**: 主要开发语言
- **Pine Script**: TradingView快速原型
- **pandas/numpy**: 数据处理
- **TA-Lib**: 技术分析
- **scikit-learn**: 机器学习
- **Plotly**: 交互式可视化
- **Tushare**: 中国金融数据

## 快速开始

```bash
# 环境设置
python -m venv venv
source venv/bin/activate  # Linux/Mac
pip install -r requirements.txt
```

## 项目结构

项目采用去中心化的灵活架构，目前包含：

```
traders-notes/
├── interweaving_theory/          # 缠论策略研究模块
│   ├── README.md                 # 模块详细说明
│   ├── strategy.py               # 主策略实现
│   ├── signals.py                # 信号生成器
│   ├── segments.py               # 线段分析
│   ├── fractals.py               # 分型分析
│   ├── centers.py                # 中枢分析
│   ├── divergence.py             # 背驰分析
│   └── example.py                # 使用示例
├── sector_etf_rotation_strategy/ # 行业ETF轮动策略模块
│   ├── PRD.md                    # 产品需求文档
│   ├── data/                     # 数据加载模块
│   │   ├── tushare_loader.py     # Tushare数据接口
│   │   └── index_data_helper.py  # 指数数据辅助
│   ├── modules/                  # 策略核心模块
│   │   ├── momentum_scorer.py    # 动量打分系统
│   │   └── rsrs_scorer.py        # RSRS择时系统
│   ├── visualization/            # 可视化引擎 ✨ NEW
│   │   ├── visualization_engine.py  # 主引擎
│   │   ├── candlestick_plotter.py   # K线图绘制
│   │   ├── rsrs_analyzer.py         # RSRS可视化
│   │   ├── backtest_dashboard.py    # 回测仪表盘
│   │   ├── interactive_components.py # 交互组件
│   │   ├── example.py               # 使用示例
│   │   └── README.md                # 可视化文档
│   └── tests/                    # 单元测试
├── docs/                         # 项目级文档
│   ├── interweaving_theory.md    # 缠论相关文档
│   └── rsrs_indicator.md         # RSRS指标文档
├── README.md                     # 项目总体说明
├── requirements.txt              # Python依赖
├── CLAUDE.md                     # AI开发指导文档
└── .gitignore                    # Git忽略规则
```

## 使用示例

### 缠论策略模块

```python
# 进入缠论模块目录
cd interweaving_theory

# 查看使用示例
python example.py

# 在代码中导入使用
from strategy import InterweavingStrategy
```

### 行业ETF轮动策略模块

```python
# 可视化引擎使用
from sector_etf_rotation_strategy.visualization import VisualizationEngine

# 初始化可视化引擎
vis_engine = VisualizationEngine(theme="light")

# 创建K线图
fig = vis_engine.create_candlestick_chart(
    etf_data=df,
    etf_name="AI ETF",
    show_volume=True,
    show_regression=True
)
fig.show()

# 创建RSRS分析仪表盘
fig = vis_engine.create_rsrs_analysis_dashboard(
    index_data=index_data,
    rsrs_scores=rsrs_scores,
    signals=signals,
    slope_series=slopes,
    r2_series=r2s
)

# 导出为HTML报告
vis_engine.export_html(fig, "analysis_report.html")
```

查看更多示例：
```bash
cd sector_etf_rotation_strategy/visualization
python example.py
```

## 开发团队

项目配备专业AI代理团队：
- **量化金融分析师**: 理论分析和市场研究
- **量化交易工程师**: 策略实现和系统开发
- **需求分析师**: 需求梳理和技术架构
- **测试工程师**: 测试方案和质量保证

## 联系方式

更多详情请参考 [CLAUDE.md](./CLAUDE.md) 获取完整的开发指导。