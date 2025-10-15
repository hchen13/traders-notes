# 快速开始指南

5分钟上手行业ETF轮动策略！

## 🎯 目标

完成这个指南后，你将能够：
- ✅ 生成今日交易信号
- ✅ 执行历史回测
- ✅ 查看可视化报告

## 📋 准备工作

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

或直接安装核心库：
```bash
pip install pandas numpy scikit-learn tushare plotly python-dotenv
```

### 2. 获取Tushare Token

1. 访问 https://tushare.pro
2. 免费注册账号
3. 在"个人中心"获取Token

### 3. 配置环境

在项目根目录创建 `.env` 文件：

```bash
echo "TUSHARE_TOKEN=你的token" > .env
```

## 🚀 第一次运行

### 方式1：运行完整示例（推荐）

```bash
cd sector_etf_rotation_strategy
python example_full_workflow.py
```

这会自动完成所有步骤，生成信号报告、回测结果和可视化图表。

### 方式2：逐步执行

#### 步骤1：初始化

```python
from sector_etf_rotation_strategy import *

# 创建默认ETF池
EtfPoolManager.create_default_pool('etf_pool.csv')

# 初始化组件
loader = TushareLoader()
pool_manager = EtfPoolManager(loader, 'etf_pool.csv')
momentum_scorer = MomentumScorer()
rsrs_scorer = RsrsScorer()

# 创建策略执行器
runner = StrategyRunner(
    etf_pool_manager=pool_manager,
    momentum_scorer=momentum_scorer,
    rsrs_scorer=rsrs_scorer,
    data_loader=loader
)
```

#### 步骤2：生成交易信号

```python
# 创建信号生成器
signal_gen = SignalGenerator(runner)

# 生成今日信号（或指定日期）
signal = signal_gen.generate_today_signal('20241010')

# 显示报告
report = signal_gen.format_signal_report(signal)
print(report)

# 保存报告
signal_gen.save_signal_report(signal)
```

#### 步骤3：执行回测

```python
# 创建回测器
backtester = Backtester(
    strategy_runner=runner,
    initial_capital=100000.0
)

# 执行回测（示例：2024年9月）
result = backtester.run_backtest(
    start_date='20240901',
    end_date='20240930',
    verbose=True
)

# 显示性能指标
backtester.display_metrics()

# 导出结果
backtester.export_trades('trades.csv')
backtester.export_metrics('metrics.json')
```

#### 步骤4：可视化

```python
# 创建可视化引擎
vis = VisualizationEngine(theme='light')

# 生成回测仪表盘
fig = vis.create_backtest_dashboard(
    backtest_result=result,
    trades=result['trades'],
    equity_curve=result['equity_curve']
)

# 保存为HTML（用浏览器打开查看）
vis.export_html(fig, 'backtest_dashboard.html')
```

## 📊 查看结果

运行完成后，会生成以下文件：

### 信号报告
```
signal_20241010.txt      # 详细信号报告
signal_20241010.md       # Markdown格式
```

打开查看今日推荐操作。

### 回测结果
```
trades.csv               # 交易记录
metrics.json             # 性能指标
backtest_dashboard.html  # 交互式仪表盘
```

用浏览器打开 `backtest_dashboard.html` 查看：
- 📈 净值曲线
- 📊 回撤曲线
- 🔄 持仓分布
- 💰 交易统计

## 💡 常见问题

### Q1: 提示"Tushare token未找到"

**解决**：
1. 确认已创建 `.env` 文件
2. 检查Token是否正确
3. 重启Python进程

### Q2: 提示"未找到ETF数据"

**解决**：
1. 检查网络连接
2. 确认Tushare账号权限
3. 尝试更换日期（该日期可能是非交易日）

### Q3: 回测速度慢

**原因**：需要下载大量历史数据

**优化**：
1. 先用短期测试（如1个月）
2. 数据会自动缓存，第二次运行会快很多

### Q4: 可视化图表无法显示

**解决**：
1. 确认已安装 plotly：`pip install plotly`
2. 用浏览器打开生成的 .html 文件
3. 检查是否有网络连接（CDN加载plotly.js）

## 🎓 下一步

掌握基础后，可以尝试：

### 1. 自定义ETF池

```python
# 查询并添加ETF
pool_manager.search_etf_by_name('半导体')
pool_manager.add_etf_interactive('159995.SZ')  # 芯片ETF
```

### 2. 调整策略参数

```python
# 改为30天动量
momentum_scorer = MomentumScorer(window_days=30)

# 提高RSRS阈值
rsrs_scorer = RsrsScorer(threshold=0.8)
```

### 3. 长期回测

```python
# 完整5年回测（2020-2025）
result = backtester.run_backtest(
    start_date='20200101',
    end_date='20250930',
    verbose=True
)
```

### 4. 参数优化

尝试不同参数组合，找到最优配置：
- 动量窗口：10天、20天、30天
- RSRS阈值：0.6、0.7、0.8
- 均线周期：10日、20日、60日

## 📚 进阶学习

- 阅读 `PRD.md` 了解策略原理
- 查看 `README.md` 了解完整功能
- 研究各模块源码学习实现细节

## 🆘 获取帮助

- 📖 查看项目文档
- 💬 提交 GitHub Issue
- 📧 联系项目维护者

---

**祝你使用愉快！记住：投资有风险，策略仅供学习参考。** 🚀

