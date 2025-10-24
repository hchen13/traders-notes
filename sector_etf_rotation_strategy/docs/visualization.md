# 可视化模块使用文档

基于Plotly的交互式可视化引擎，提供完整的ETF分析和回测结果可视化功能。

## 安装依赖

```bash
pip install plotly kaleido
```

## VisualizationEngine - 可视化引擎

### 快速开始

```python
from sector_etf_rotation_strategy import VisualizationEngine, TushareLoader

# 初始化
vis = VisualizationEngine(theme="light")  # 或 "dark"
loader = TushareLoader()

# 获取数据
etf_data = loader.get_etf_daily('159819.SZ', '20240101', '20241010')

# 创建K线图
fig = vis.create_candlestick_chart(
    etf_data=etf_data,
    etf_name="人工智能ETF",
    show_volume=True,
    show_regression=True
)

# 显示
fig.show()

# 或导出为HTML
vis.export_html(fig, "etf_chart.html")
```

## 主要功能

### 1. ETF K线图

#### 基础K线图

```python
fig = vis.create_candlestick_chart(
    etf_data=df,
    etf_name="人工智能ETF",
    show_volume=True
)
```

#### 添加均线

```python
fig = vis.create_candlestick_chart(
    etf_data=df,
    etf_name="人工智能ETF",
    show_volume=True,
    ma_periods=[5, 10, 20]  # 5日、10日、20日均线
)
```

#### 添加动量回归线

```python
fig = vis.create_candlestick_chart(
    etf_data=df,
    etf_name="人工智能ETF",
    show_volume=True,
    show_regression=True,
    regression_window=20
)
```

### 2. 多ETF对比

#### 归一化对比

```python
# 准备多个ETF数据
etf_dict = {
    "AI ETF": df_ai,
    "芯片ETF": df_chip,
    "5G ETF": df_5g
}

# 归一化对比（起点=100）
fig = vis.create_multi_etf_comparison(
    etf_data_dict=etf_dict,
    mode="normalized"
)
fig.show()
```

#### 网格布局对比

```python
# 每个ETF独立K线图
fig = vis.create_multi_etf_comparison(
    etf_data_dict=etf_dict,
    mode="grid"
)
fig.show()
```

**特性**：
- ✅ 自动计算网格布局（最多4×3）
- ✅ 自动调整Y轴范围，防止K线截断（10% margin）
- ✅ 所有子图共享X轴（光标同步）
- ✅ 自动跳过周末和节假日

### 3. RSRS择时分析

```python
from sector_etf_rotation_strategy import RsrsScorer

# 计算RSRS
rsrs = RsrsScorer()
result = rsrs.calculate_rsrs_score(
    high_prices=price_data['high'],
    low_prices=price_data['low']
)
rsrs_scores = result['rsrs_scores']
slopes = result['betas']  # 斜率序列
r2s = result['r_squareds']  # R²序列

# 创建RSRS分析仪表盘
fig = vis.create_rsrs_analysis_dashboard(
    price_data=price_data,  # ETF或指数价格数据
    rsrs_scores=rsrs_scores,
    signals=signals,  # BUY/SELL/KEEP序列
    slope_series=slopes,
    r2_series=r2s,
    threshold=0.7
)
fig.show()
```

### 4. 回测结果仪表盘

```python
from sector_etf_rotation_strategy import Backtester

# 执行回测
backtester = Backtester(runner)
result = backtester.run_backtest('20200101', '20250930')

# 创建回测仪表盘
fig = vis.create_backtest_dashboard(
    backtest_result=result,
    trades=result['trades'],
    equity_curve=result['equity_curve'],
    benchmark_curve=benchmark_data  # 可选
)
fig.show()

# 导出为HTML
vis.export_html(fig, "backtest_dashboard.html")
```

## 完整示例

### 示例1：ETF分析流程

```python
from sector_etf_rotation_strategy import *

# 初始化
loader = TushareLoader()
vis = VisualizationEngine(theme="light")

# 获取数据
etf_data = loader.get_etf_daily('159819.SZ', '20240101', '20241010')

# 创建完整的K线分析图
fig = vis.create_candlestick_chart(
    etf_data=etf_data,
    etf_name="人工智能ETF (159819.SZ)",
    show_volume=True,
    show_regression=True,
    regression_window=20,
    ma_periods=[5, 10, 20]
)

# 导出
vis.export_html(fig, "ai_etf_analysis.html")
print("✅ K线图已保存")
```

### 示例2：多ETF对比

```python
from sector_etf_rotation_strategy import *

# 初始化
loader = TushareLoader()
vis = VisualizationEngine()

# 获取多个ETF数据
etf_codes = {
    '159819.SZ': 'AI ETF',
    '515050.SH': '5G ETF',
    '159770.SZ': '机器人ETF'
}

etf_dict = {}
for code, name in etf_codes.items():
    df = loader.get_etf_daily(code, '20240101', '20241010')
    if not df.empty:
        etf_dict[name] = df

# 归一化对比
fig = vis.create_multi_etf_comparison(etf_dict, mode="normalized")
vis.export_html(fig, "etf_comparison.html")

# 网格对比
fig = vis.create_multi_etf_comparison(etf_dict, mode="grid")
vis.export_html(fig, "etf_grid.html")
```

### 示例3：完整回测分析

```python
from sector_etf_rotation_strategy import *

# 1. 执行策略和回测
loader = TushareLoader()
pool_manager = EtfPoolManager(loader, 'etf_pool.csv')
runner = StrategyRunner(
    etf_pool_manager=pool_manager,
    momentum_scorer=MomentumScorer(),
    rsrs_scorer=RsrsScorer(),
    data_loader=loader
)

backtester = Backtester(runner, initial_capital=100000.0)
result = backtester.run_backtest('20200101', '20250930', verbose=True)

# 2. 创建可视化
vis = VisualizationEngine(theme="light")

# 回测仪表盘
fig = vis.create_backtest_dashboard(
    backtest_result=result,
    trades=result['trades'],
    equity_curve=result['equity_curve']
)
vis.export_html(fig, "backtest_dashboard.html")

print("✅ 回测仪表盘已生成")
```

## 导出功能

### 导出为HTML

```python
# 导出为可交互的HTML文件（推荐）
vis.export_html(fig, "chart.html", include_plotlyjs='cdn')

# 完全离线版本（文件较大）
vis.export_html(fig, "chart.html", include_plotlyjs=True)
```

### 导出为图片

需要安装 kaleido：
```bash
pip install kaleido
```

```python
# 导出为PNG
vis.export_image(fig, "chart.png", format="png", width=1920, height=1080)

# 导出为PDF
vis.export_image(fig, "chart.pdf", format="pdf")
```

## 主题切换

```python
# 明亮主题
vis = VisualizationEngine(theme="light")

# 暗黑主题
vis = VisualizationEngine(theme="dark")

# 运行时切换
vis.set_theme("dark")

# 获取当前主题颜色
colors = vis.get_theme_colors()
```

## 交互功能

所有图表都包含丰富的交互功能：

### 1. 日期范围选择
- 点击图表上方的按钮：1M, 3M, 6M, 1Y, All
- 拖动下方的范围滑块

### 2. 缩放和平移
- 鼠标滚轮：缩放
- 鼠标拖动：平移
- 双击：重置视图

### 3. 数据悬停
- 鼠标悬停在数据点上查看详细信息
- K线图显示：日期、OHLC、涨跌幅、成交量

### 4. 图例控制
- 点击图例项：隐藏/显示对应数据
- 双击图例项：单独显示该数据

## 技术说明

### 数据格式要求

#### ETF数据DataFrame格式

必须包含以下列：
```python
df.columns = ['trade_date', 'open', 'high', 'low', 'close', 'volume']
```

如果使用日期作为索引：
```python
df.index = pd.DatetimeIndex  # 日期索引
df.columns = ['open', 'high', 'low', 'close', 'volume']
```

#### trade_date格式转换

```python
# TushareLoader返回的是字符串格式 'YYYYMMDD'
# 可视化引擎会自动转换，但也可以手动转换：

df['trade_date'] = pd.to_datetime(df['trade_date'], format='%Y%m%d')
df = df.set_index('trade_date')
```

### Y轴范围优化

为了更好的显示效果，图表会自动优化Y轴范围：
- 数据占据约90%的垂直空间
- 上下各留5%的边距
- 避免数据贴近坐标轴边缘

手动设置Y轴范围：
```python
fig.update_yaxes(range=[min_value, max_value])
```

### 跳过非交易日

图表自动跳过周末和节假日，不显示空白：
```python
fig.update_xaxes(
    rangebreaks=[
        dict(bounds=["sat", "mon"]),  # 周末
        dict(values=CHINA_HOLIDAYS)    # 中国节假日
    ]
)
```

## 常见问题

### Q1: 图表不显示？

检查：
```python
# 1. 数据是否为空
if df.empty:
    print("数据为空")

# 2. 数据格式是否正确
print(df.columns)
print(df.index)

# 3. 在Jupyter中需要调用.show()
fig.show()

# 4. 或导出为HTML查看
vis.export_html(fig, "test.html")
```

### Q2: 导出图片失败？

```bash
# 安装kaleido
pip install kaleido

# 或使用conda
conda install -c conda-forge python-kaleido
```

### Q3: 图表太慢？

优化方法：
1. 减少数据点数量（使用采样）
2. 关闭不必要的功能（如成交量、回归线）
3. 使用WebGL渲染（大数据量）

### Q4: 如何自定义颜色？

```python
# 获取当前主题颜色
colors = vis.get_theme_colors()

# 修改图表颜色
fig.update_traces(
    increasing_line_color='green',
    decreasing_line_color='red'
)
```

### Q5: 多个图表如何组合？

```python
from plotly.subplots import make_subplots

# 创建子图布局
fig = make_subplots(
    rows=2, cols=1,
    subplot_titles=('ETF1', 'ETF2')
)

# 添加数据到不同子图
fig.add_trace(trace1, row=1, col=1)
fig.add_trace(trace2, row=2, col=1)
```

## 最佳实践

### 1. 批量生成图表

```python
def generate_all_charts(etf_codes, start_date, end_date):
    loader = TushareLoader()
    vis = VisualizationEngine()
    
    for code in etf_codes:
        try:
            df = loader.get_etf_daily(code, start_date, end_date)
            fig = vis.create_candlestick_chart(
                etf_data=df,
                etf_name=f"{code}",
                show_volume=True
            )
            vis.export_html(fig, f"charts/{code}.html")
            print(f"✅ {code} 完成")
        except Exception as e:
            print(f"❌ {code} 失败: {e}")

# 使用
etf_codes = ['159819.SZ', '515050.SH', '159770.SZ']
generate_all_charts(etf_codes, '20240101', '20241010')
```

### 2. 定期更新图表

```python
from datetime import datetime, timedelta

def update_daily_charts():
    end_date = datetime.now().strftime('%Y%m%d')
    start_date = (datetime.now() - timedelta(days=90)).strftime('%Y%m%d')
    
    # 生成图表
    generate_all_charts(etf_codes, start_date, end_date)
    
    print(f"✅ 图表已更新至 {end_date}")

# 可以配合cron或Windows任务计划定期执行
```

### 3. 组合分析报告

```python
def create_analysis_report(etf_code, start_date, end_date):
    loader = TushareLoader()
    vis = VisualizationEngine()
    
    # 1. K线图
    etf_data = loader.get_etf_daily(etf_code, start_date, end_date)
    fig1 = vis.create_candlestick_chart(
        etf_data=etf_data,
        etf_name=etf_code,
        show_volume=True,
        show_regression=True,
        ma_periods=[5, 10, 20]
    )
    vis.export_html(fig1, f"report_{etf_code}_kline.html")
    
    # 2. 可以继续添加其他分析...
    
    print(f"✅ {etf_code} 分析报告已生成")
```

## 参考资料

- [Plotly Python文档](https://plotly.com/python/)
- [回测文档](backtest.md) - 回测结果可视化
- [策略文档](strategy.md) - 策略执行和信号

