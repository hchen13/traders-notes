# 行业ETF轮动策略项目需求文档 (PRD)

## 1. 项目概述

### 1.1 项目背景
基于微信文章[《Claude Code 开发100个量化策略：行业ETF轮动策略（五年10倍）》](https://mp.weixin.qq.com/s/F1XeqhM2m594G9BUR0BX0w?poc_token=HC2K6GijfIg8ywn7t_yZxiTx2sd76U0AHZILpi2f)，文章详细描述了一个在2020年1月1日-2025年9月30日回测期间实现五年10倍收益的量化策略。

### 1.2 策略核心思想
**轮动策略定义**：在一篮子资产中，定期挑选表现最好的进行持仓，表现差的就踢出去。

**理论基础**：
- **动量效应**：涨得好的资产短期内往往会继续涨（趋势延续）
- **行业轮动**：经济周期不同阶段，不同行业表现差异巨大
- **相对强弱**：同一时期总有强势板块和弱势板块

### 1.3 策略目标
- **收益目标**：五年10倍收益（年化收益率51.39%）
- **风险控制**：夏普比率1.46，控制最大回撤
- **适用市场**：偏向科技类ETF的AI科技风格市场

### 1.4 重要声明
文章明确指出："需要注意的是，因为股票池是固定的，所以一定程度上有过拟合的问题，股池以偏向科技类ETF居多，适合最近的市场风格，但是未来的市场风格能不能继续这样演绎下去，就见仁见智了。"

## 2. 策略详细设计

### 2.1 策略执行流程

#### 2.1.1 每日策略流程
1. **数据获取**：获取所有行业ETF的OHLCV数据
2. **数据完整性检查**：跳过上市时间不足25天的ETF
3. **动量计算**：为每个ETF计算斜率动量得分
4. **择时判断**：计算RSRS择时信号
5. **持仓决策**：
   - 如果择时信号为BUY：选择动量得分最高的ETF
   - 如果择时信号为SELL：清仓，持有现金
   - 如果择时信号为KEEP：维持当前持仓

### 2.2 斜率动量打分系统

#### 2.2.1 核心算法原理
**创新点**：传统的动量策略只看涨跌幅（如"买入过去20天涨幅最大的"），但此策略使用线性回归斜率来量化"趋势稳定性"。

**核心公式**：
```
最终得分 = 斜率 × R² × 10000
```

**算法逻辑**：
- **ETF-A**: 20天涨了10%，但走势曲折，今天涨明天跌
- **ETF-B**: 20天也涨了10%，但走势流畅，稳步上涨
- 虽然涨幅一样，但ETF-B的趋势更稳定，未来继续上涨的概率更大
- R²越大，说明价格走势越接近一条直线，趋势越清晰

#### 2.2.2 精确实现代码（来自文章）
```python
# 计算斜率动量得分
x = np.arange(1, N_DAYS + 1)  # 时间序列
y = df['close'] / df['close'].iloc[0]  # 价格归一化
lr = LinearRegression()
lr.fit(x.reshape(-1, 1), y)
slope = lr.coef_[0]  # 斜率
r_squared = lr.score(x.reshape(-1, 1), y)  # R²
# 最终得分 = 斜率 × R² × 10000
score = 10000 * slope * r_squared
```

#### 2.2.3 参数设置
- **N_DAYS**: 20天（动量计算窗口）
- **数据要求**: 至少25天历史数据（数据完整性检查）
- **得分放大系数**: 10000倍

### 2.3 RSRS择时系统

#### 2.3.1 理论基础
**RSRS全称**：阻力支撑相对强度
**提出机构**：光大证券2017年研报[《基于阻力支撑相对强度的市场择时》](https://quant.show/wp-content/uploads/2020/07/887b1b26e88c3f6ce74ce3438907add4.pdf)

#### 2.3.2 算法步骤
1. **回归计算**：对过去18天的最高价和最低价做线性回归
2. **斜率含义**：得到的斜率代表"上涨空间相对下跌空间的大小"
3. **标准化**：计算这个斜率在过去600天中的Z-score（标准分）
4. **修正因子**：再乘以R²修正，得到最终的RSRS得分

#### 2.3.3 示例代码（来自文章）
```python
# 计算RSRS指标
high_data = data['high'].values
low_data = data['low'].values
_, slope, r2 = get_ols_regression(low_data, high_data)
# 计算Z-score
rsrs_score = get_zscore(slope_series) * r2
```

#### 2.3.4 信号判断规则
- **RSRS得分 > 0.7**：市场处于强势，支撑远大于阻力，可以买入
- **RSRS得分 < -0.7**：市场处于弱势，阻力远大于支撑，应该清仓
- **-0.7 ≤ RSRS得分 ≤ 0.7**：震荡行情，保持现状

#### 2.3.5 双重确认机制（20日均线过滤）

**优化后的信号判断规则**：
```python
# 均线信号
today_MA = close_data.iloc[MEAN_DIFF_DAY:].mean()  # 当前均线
before_MA = close_data.iloc[:-MEAN_DIFF_DAY].mean()  # 5天前的均线

# 优化的判断逻辑
if rsrs_score > 0.7 and today_MA > before_MA:
    signal = "BUY"      # 买入：RSRS强势 + 均线上升（双重确认）
elif rsrs_score < -0.7:
    signal = "SELL"     # 卖出：RSRS弱势即清仓（单一确认，快速止损）
else:
    signal = "KEEP"     # 维持现状
```

**设计思路**：
- **买入双重确认**：RSRS强势 + 均线上升，避免在下跌趋势中错误买入
- **卖出单一确认**：仅需RSRS信号，快速止损，及时规避风险
- **依据**：参考光大证券研报优化，买入需谨慎，卖出需果断

**相比原文章的改进**：
- 原文章买入和卖出都使用双重确认
- 优化后卖出使用单一确认，能更及时地规避系统性风险
- 实测表明这种优化可以显著降低最大回撤

#### 2.3.6 RSRS参数设置
- **回归窗口**: 18天
- **Z-score计算窗口**: 600天
- **信号阈值**: ±0.7
- **均线过滤**: 20日均线
- **均线比较**: 当前均线 vs 5天前均线

### 2.4 回测结果对比（来自文章）

#### 2.4.1 配置1：RSRS + 均线择时（主策略）
- **回测期间**: 2020年1月1日 - 2025年9月30日
- **单位净值**: 10.162
- **总收益**: 五年10倍
- **年化收益率**: 51.39%
- **夏普比率**: 1.46

#### 2.4.2 配置2：仅RSRS择时（对比策略）
- **总收益**: 五年8倍
- **年化收益率**: 46.12%
- **夏普比率**: 1.36

#### 2.4.3 策略表现分析
文章指出：策略在2023年之前，收益率曲线并没有很陡峭，因为股池大部分是科技类ETF，而科技牛是在2023年ChatGPT横空出世，特别是去年的九二四行情以来，市场风格偏向科技，特别是AI股的炒作。

### 2.5 ETF池设计

#### 2.5.1 ETF池特征
- **数量**: 9个行业ETF
- **特征**: 以科技类ETF居多
- **风险**: 存在过拟合风险，适合特定市场风格

#### 2.5.2 数据完整性处理
文章提到的问题：ETF数据不足，很多行业ETF上市时间不一致，如果在回测时间之后上市的，获取不到数据就会报错。

**解决方案**：加入数据完整性检测，不足25天的ETF跳过评分。

## 3. 模块设计

### 3.1 已实现模块

以下模块已完成实现，详见`sector_etf_rotation_strategy/`目录：

#### 3.1.1 MomentumScorer（动量打分模块）
- **文件**: `strategy/momentum_scorer.py`
- **功能**: 基于线性回归斜率×R²计算动量得分
- **核心方法**:
  - `calculate_momentum_score()`: 计算单个ETF得分
  - `calculate_all_scores()`: 批量计算所有ETF得分
  - `get_best_etf()`: 获取得分最高的ETF
- **参数**: 窗口20天，最少25天数据

#### 3.1.2 RsrsScorer（RSRS择时系统）
- **文件**: `strategy/rsrs_scorer.py`
- **功能**: 计算RSRS指标并生成择时信号
- **特性**: 
  - 支持修正标准分和右偏标准分（默认右偏）
  - 买入双重确认（RSRS + 均线）
  - 卖出单一确认（快速止损）
- **核心方法**:
  - `calculate_rsrs_score()`: 计算RSRS得分序列
  - `generate_signal()`: 生成交易信号（BUY/SELL/KEEP）
- **参数**: N=18, M=600, threshold=0.7

#### 3.1.3 TushareLoader（数据加载器）
- **文件**: `data/tushare_loader.py`
- **功能**: 从Tushare获取ETF和指数数据
- **核心方法**:
  - `get_etf_info()`: 获取ETF基本信息
  - `get_etf_daily()`: 获取ETF日线数据
  - `set_benchmark()`: 设置基准指数
  - `get_benchmark_daily()`: 获取基准数据
- **特性**: 支持数据缓存、自动排序

#### 3.1.4 IndexDataHelper（指数数据辅助）
- **文件**: `data/index_data_helper.py`
- **功能**: 统一获取A股和美股指数数据
- **核心方法**:
  - `normalize_code()`: 标准化指数代码
  - `get_index_daily()`: 获取指数日线数据
  - `validate_index_code()`: 验证指数代码
- **支持**: 纳指、标普500、道琼斯、A股所有指数

### 3.2 待实现模块

#### 3.2.1 EtfPoolManager（ETF池配置管理）

**模块职责**：管理ETF池配置，支持双向查询和交互式选择

**核心功能**：
- 从CSV文件加载/保存ETF池配置
- 根据代码或名称查询ETF信息
- 支持模糊匹配和交互式选择
- 验证ETF代码有效性
- 显示ETF完整信息

**类设计**：
```python
class EtfPoolManager:
    def __init__(self, tushare_loader: TushareLoader, config_file: str = "etf_pool.csv"):
        """初始化ETF池管理器"""
        
    def load_pool(self) -> List[Dict]:
        """从CSV加载ETF池配置"""
        
    def save_pool(self, pool: List[Dict]) -> None:
        """保存ETF池配置到CSV"""
        
    def search_etf_by_name(self, name: str) -> List[Dict]:
        """根据名称模糊查询ETF（可能返回多个）"""
        
    def search_etf_by_code(self, code: str) -> Dict:
        """根据代码精确查询ETF"""
        
    def add_etf_interactive(self, query: str) -> bool:
        """交互式添加ETF到池中"""
        
    def remove_etf(self, etf_code: str) -> bool:
        """从池中移除ETF"""
        
    def list_pool(self) -> List[Dict]:
        """列出当前ETF池"""
        
    def validate_pool(self) -> List[str]:
        """验证池中所有ETF代码有效性"""
```

**CSV文件格式**：
```csv
etf_code,etf_name,index_name,list_date,notes
159819.SZ,人工智能ETF,中证人工智能产业指数,20190812,科技类
515050.SH,5G通信ETF,中证5G通信主题指数,20190916,通信类
159770.SZ,机器人ETF,中证机器人指数,20180913,科技类
...
```

**默认ETF池**（根据文章配图）包含9只行业ETF：

| 序号 | ETF名称 | 行业类型 | 备注 |
|------|---------|----------|------|
| 1 | 人工智能ETF | 科技 | 中证人工智能产业 |
| 2 | 通信ETF | 科技 | 5G/通信行业 |
| 3 | 机器人ETF | 科技 | 智能制造 |
| 4 | 互联网ETF | 科技 | 互联网产业 |
| 5 | 电池ETF | 新能源 | 电池产业链 |
| 6 | 科创芯片ETF | 科技 | 半导体芯片 |
| 7 | 金融科技ETF | 科技 | 金融科技 |
| 8 | 纳指ETF | 科技 | QDII纳斯达克 |
| 9 | 消费ETF | 消费 | 消费行业 |

**特点说明**：
- **风格偏向**：9只ETF中有8只为科技类，1只为消费类
- **市场适应性**：适合AI科技牛市风格（2023年后表现突出）
- **过拟合风险**：固定股票池存在一定过拟合，未来市场风格变化可能影响表现

**ETF代码查询**：
- 具体代码需通过Tushare的`etf_basic`接口根据名称查询
- 同一名称可能有多个ETF，需要交互式选择
- 示例：搜索"人工智能ETF"可能返回多个结果（不同基金公司发行）

**使用流程**：
1. 初始化时加载默认ETF池（或从CSV加载）
2. 用户可通过名称或代码查询ETF信息
3. 名称查询返回多个结果时，展示列表供用户选择
4. 用户确认后添加到ETF池并保存到CSV

#### 3.2.2 StrategyRunner（策略执行引擎）

**模块职责**：协调各模块执行完整的策略流程

**核心功能**：
- 每日策略执行流程
- 数据获取与预处理
- 动量打分与择时判断
- 持仓决策与信号生成
- 结果记录与输出

**类设计**：
```python
class StrategyRunner:
    def __init__(self, 
                 etf_pool_manager: EtfPoolManager,
                 momentum_scorer: MomentumScorer,
                 rsrs_scorer: RsrsScorer,
                 data_loader: TushareLoader):
        """初始化策略执行引擎"""
        
    def run_daily_strategy(self, date: str) -> Dict:
        """
        执行单日策略
        
        Returns:
            Dict: {
                'date': str,
                'signal': str,  # BUY/SELL/KEEP
                'selected_etf': str,  # 如果是BUY，返回选中的ETF代码
                'momentum_scores': Dict[str, float],
                'rsrs_score': float
            }
        """
        
    def generate_signal_report(self, result: Dict) -> str:
        """生成人类可读的信号报告"""
```

**执行流程**：
```
1. 获取ETF池中所有ETF的数据
2. 过滤数据不足的ETF（<25天）
3. 计算所有ETF的动量得分
4. 选出得分最高的ETF
5. 计算RSRS择时信号
6. 根据信号决策：
   - BUY: 返回选中的ETF代码
   - SELL: 清仓
   - KEEP: 维持当前持仓
7. 生成信号报告
```

#### 3.2.3 Backtester（回测框架）

**模块职责**：执行历史回测并计算性能指标

**核心功能**：
- 历史数据回测
- 性能指标计算
- 交易记录管理
- 收益曲线绘制

**类设计**：
```python
class Backtester:
    def __init__(self, 
                 strategy_runner: StrategyRunner,
                 initial_capital: float = 100000.0,
                 commission: float = 0.0003):
        """初始化回测引擎"""
        
    def run_backtest(self, start_date: str, end_date: str) -> Dict:
        """
        执行回测
        
        Returns:
            Dict: {
                'total_return': float,
                'annual_return': float,
                'sharpe_ratio': float,
                'max_drawdown': float,
                'total_trades': int,
                'win_rate': float,
                'trades': List[Dict]
            }
        """
        
    def calculate_metrics(self) -> Dict:
        """计算性能指标"""
        
    def plot_equity_curve(self) -> None:
        """绘制净值曲线"""
        
    def export_trades(self, filename: str) -> None:
        """导出交易记录"""
```

**性能指标**：
- 总收益率
- 年化收益率
- 夏普比率
- 最大回撤
- 交易次数
- 胜率
- 平均盈亏比

#### 3.2.4 SignalGenerator（信号生成器）

**模块职责**：生成每日实盘交易信号

**核心功能**：
- 实时获取最新数据
- 执行策略计算
- 生成交易信号
- 格式化输出信号报告

**类设计**：
```python
class SignalGenerator:
    def __init__(self, strategy_runner: StrategyRunner):
        """初始化信号生成器"""
        
    def generate_today_signal(self) -> Dict:
        """生成今日交易信号"""
        
    def format_signal_report(self, signal: Dict) -> str:
        """格式化信号报告（用于实盘参考）"""
```

**输出示例**：
```
========== 2025-10-12 交易信号 ==========
RSRS择时信号: BUY (0.85)
均线状态: 上升趋势
推荐操作: 买入

推荐标的: 人工智能ETF (159819.SZ)
动量得分: 156.32

其他候选:
- 芯片ETF (159995.SZ): 142.18
- 5G ETF (515050.SH): 138.76

风险提示: 本信号仅供参考，不构成投资建议
========================================
```

#### 3.2.5 VisualizationEngine（可视化引擎）

**模块职责**：使用Plotly Python库构建交互式可视化仪表盘，支持ETF K线分析、动量回归分析、RSRS择时信号和回测结果展示。

**核心功能**：
- ETF K线图表展示（单个/多个同屏对比）
- 动量回归线可视化
- RSRS择时系统分析图表
- 回测结果交互式仪表盘
- 支持导出HTML/PNG格式

**类设计**：
```python
class VisualizationEngine:
    def __init__(self, theme: str = "plotly_white"):
        """
        初始化可视化引擎
        
        Args:
            theme: Plotly主题（plotly, plotly_white, plotly_dark等）
        """
        
    def create_candlestick_chart(self, 
                                 etf_data: pd.DataFrame,
                                 etf_name: str,
                                 show_volume: bool = True,
                                 show_regression: bool = False,
                                 regression_window: int = 20) -> go.Figure:
        """
        创建单个ETF的K线图
        
        Args:
            etf_data: ETF OHLCV数据
            etf_name: ETF名称
            show_volume: 是否显示成交量
            show_regression: 是否显示动量回归线
            regression_window: 回归计算窗口
            
        Returns:
            plotly Figure对象
        """
        
    def create_multi_etf_comparison(self,
                                   etf_data_dict: Dict[str, pd.DataFrame],
                                   mode: str = "normalized") -> go.Figure:
        """
        创建多ETF同屏对比图
        
        Args:
            etf_data_dict: {etf_name: etf_data}字典
            mode: "normalized"（归一化对比）或"grid"（网格布局）
            
        Returns:
            plotly Figure对象
        """
        
    def create_rsrs_analysis_dashboard(self,
                                       price_data: pd.DataFrame,
                                       rsrs_scores: pd.Series,
                                       signals: pd.Series,
                                       slope_series: pd.Series,
                                       r2_series: pd.Series) -> go.Figure:
        """
        创建RSRS择时分析仪表盘

        Args:
            price_data: 价格OHLCV数据（ETF或指数）
            rsrs_scores: RSRS得分序列
            signals: 交易信号序列（BUY/SELL/KEEP）
            slope_series: 斜率序列
            r2_series: R²序列
            
        Returns:
            多子图组合的Figure对象
        """
        
    def create_backtest_dashboard(self,
                                 backtest_result: Dict,
                                 trades: List[Dict],
                                 equity_curve: pd.Series,
                                 benchmark_curve: pd.Series = None) -> go.Figure:
        """
        创建回测结果交互式仪表盘
        
        Args:
            backtest_result: 回测结果字典（包含性能指标）
            trades: 交易记录列表
            equity_curve: 策略净值曲线
            benchmark_curve: 基准指数净值曲线
            
        Returns:
            多子图组合的Figure对象
        """
        
    def add_momentum_regression_line(self,
                                    fig: go.Figure,
                                    data: pd.DataFrame,
                                    window: int = 20) -> go.Figure:
        """
        在K线图上添加动量回归线
        
        Args:
            fig: 现有Figure对象
            data: OHLCV数据
            window: 回归窗口
            
        Returns:
            更新后的Figure对象
        """
        
    def export_html(self, fig: go.Figure, filename: str) -> None:
        """导出为独立HTML文件"""
        
    def export_image(self, fig: go.Figure, filename: str, format: str = "png") -> None:
        """导出为静态图片（需要安装kaleido）"""
```

**1. K线图表模块**

**功能特性**：
- **单个ETF K线展示**
  - 标准candlestick图表（红涨绿跌）
  - 成交量柱状图（双Y轴布局）
  - 日期范围选择器（range selector buttons: 1M, 3M, 6M, 1Y, All）
  - 范围滑块（range slider）
  - Hover信息：日期、开盘、收盘、最高、最低、涨跌幅、成交量

- **多ETF同屏对比**
  - 归一化模式：所有ETF统一起点100，对比相对涨跌
  - 网格布局模式：2x2或3x3子图，每个ETF独立K线图
  - 联动缩放：所有子图X轴同步缩放
  - 统一图例：颜色编码区分不同ETF

- **动量回归线开关**
  - 可选择叠加20日线性回归趋势线
  - 回归线颜色：蓝色（上升趋势）、红色（下降趋势）
  - 显示回归参数：slope（斜率）、R²（拟合度）、score（动量得分）
  - 实时更新：移动窗口计算

**实现示例**：
```python
# 单个ETF K线图
fig = vis_engine.create_candlestick_chart(
    etf_data=df_etf,
    etf_name="人工智能ETF (159819.SZ)",
    show_volume=True,
    show_regression=True,
    regression_window=20
)

# 多ETF归一化对比
fig = vis_engine.create_multi_etf_comparison(
    etf_data_dict={
        "AI ETF": df_ai,
        "芯片ETF": df_chip,
        "5G ETF": df_5g
    },
    mode="normalized"
)

# 多ETF网格布局
fig = vis_engine.create_multi_etf_comparison(
    etf_data_dict=etf_dict,
    mode="grid"
)
```

**交互控制**：
```python
# 添加回归线开关按钮
fig.update_layout(
    updatemenus=[
        dict(
            type="buttons",
            direction="left",
            buttons=[
                dict(label="显示回归线", method="update", args=[{"visible": [True, True, True]}]),
                dict(label="隐藏回归线", method="update", args=[{"visible": [True, True, False]}]),
            ],
            x=0.1, y=1.15
        )
    ]
)
```

**2. RSRS择时分析模块**

**功能特性**：
- **RSRS得分时间序列**
  - 主图：RSRS得分曲线（折线图）
  - 阈值线：+0.7（买入线，绿色虚线）、-0.7（卖出线，红色虚线）
  - 信号标记点：
    * BUY信号：绿色向上三角形
    * SELL信号：红色向下三角形
    * 标注文字显示具体得分
  - 背景区域：买入区（>0.7浅绿）、卖出区（<-0.7浅红）、震荡区（中间灰色）

- **详细分析子图**
  - 子图1：斜率序列变化（18日回归斜率）
  - 子图2：R²序列变化（回归拟合度）
  - 子图3：Z-score分布直方图（正态分布检验）
  - 子图4：20日均线状态（当前均线 vs 5日前均线）

- **统计信息卡片**
  - 当前RSRS得分、信号状态
  - 历史信号统计（BUY/SELL/KEEP次数和占比）
  - 平均持续天数
  - 信号准确率（需结合回测结果）

**布局设计**：
```
┌─────────────────────────────────────────────┐
│  指数K线 + RSRS得分叠加                      │
├─────────────────────────────────────────────┤
│  斜率序列       │  R²序列                    │
├─────────────────┼─────────────────────────────┤
│  Z-score分布    │  均线状态                   │
└─────────────────────────────────────────────┘
```

**实现示例**：
```python
fig = vis_engine.create_rsrs_analysis_dashboard(
    price_data=df_price,  # ETF或指数价格数据
    rsrs_scores=rsrs_scores,
    signals=signals,
    slope_series=slopes,
    r2_series=r2s
)

# 自定义配置
fig.update_layout(
    title="RSRS择时系统分析 - 沪深300指数",
    height=1200,
    showlegend=True
)
```

**3. 回测结果仪表盘**

**整体表现部分**：

- **策略净值曲线对比图**
  - 双线图：策略净值 vs 基准指数
  - 填充区域：超额收益部分（绿色填充）
  - 关键节点标记：最高点、最低点、重大回撤起止点
  - 双Y轴：左侧净值，右侧累计收益率%

- **回撤曲线图**
  - 水下图（underwater plot）：从历史最高点的回撤%
  - 最大回撤标注：时间段、幅度、持续天数
  - 回撤恢复周期分析

- **收益热力图**
  - 月度收益热力图：行（年份）、列（月份）、颜色（收益率%）
  - 年度收益柱状图：每年总收益对比
  - 滚动收益：1月、3月、6月、1年滚动收益分布

- **关键指标卡片**
  - 大数字展示：总收益率、年化收益率、夏普比率、最大回撤
  - 小字补充：卡玛比率、索提诺比率、胜率、盈亏比
  - 颜色编码：绿色（优秀）、黄色（良好）、红色（需改进）

**交易分析部分**：

- **持仓分布分析**
  - 饼图：各ETF持仓天数占比
  - 柱状图：各ETF交易次数
  - 旭日图：持仓 → ETF → 盈亏状态（三层结构）

- **交易时间线**
  - 甘特图：时间轴上显示每笔持仓区间
  - 颜色：盈利（绿色）、亏损（红色）、持有中（蓝色）
  - Hover：买入日期、卖出日期、持有天数、收益率

- **单笔盈亏瀑布图**
  - 瀑布图（waterfall chart）：每笔交易的盈亏贡献
  - 累计显示：起始资金 → 各笔盈亏 → 最终资金
  - 标注：最大单笔盈利、最大单笔亏损

- **胜率和盈亏比统计**
  - 胜率柱状图：按ETF、按月份、按年份分组
  - 盈亏比箱线图：显示分布特征
  - 散点图：单笔收益率 vs 持仓天数

- **ETF轮动频率分析**
  - 热力图：ETF之间的切换频率矩阵
  - 桑基图（Sankey diagram）：轮动流向可视化
  - 时间序列：持仓ETF随时间变化

**布局设计**：
```
┌─────────────────────────────────────────────────────┐
│  关键指标卡片（4列）                                 │
├──────────────────────────┬──────────────────────────┤
│  策略净值 vs 基准         │  回撤曲线                 │
├──────────────────────────┴──────────────────────────┤
│  月度收益热力图                                      │
├──────────────────────────┬──────────────────────────┤
│  持仓分布饼图            │  交易时间线               │
├──────────────────────────┼──────────────────────────┤
│  单笔盈亏瀑布图          │  胜率统计                 │
├──────────────────────────┴──────────────────────────┤
│  ETF轮动桑基图                                       │
└─────────────────────────────────────────────────────┘
```

**实现示例**：
```python
fig = vis_engine.create_backtest_dashboard(
    backtest_result={
        'total_return': 9.162,
        'annual_return': 0.5139,
        'sharpe_ratio': 1.46,
        'max_drawdown': -0.28,
        'win_rate': 0.68,
        'profit_loss_ratio': 2.3,
        'total_trades': 45
    },
    trades=trade_list,
    equity_curve=equity_series,
    benchmark_curve=benchmark_series
)

# 导出为HTML
vis_engine.export_html(fig, "backtest_report_2020-2025.html")
```

**4. 交互式控制组件**

**日期范围控制**：
```python
# Range selector按钮
fig.update_xaxes(
    rangeselector=dict(
        buttons=list([
            dict(count=1, label="1M", step="month", stepmode="backward"),
            dict(count=3, label="3M", step="month", stepmode="backward"),
            dict(count=6, label="6M", step="month", stepmode="backward"),
            dict(count=1, label="1Y", step="year", stepmode="backward"),
            dict(step="all", label="All")
        ])
    ),
    rangeslider=dict(visible=True)
)
```

**ETF筛选下拉框**：
```python
# Multi-select dropdown
fig.update_layout(
    updatemenus=[
        dict(
            buttons=[
                dict(label="全部ETF", method="update", args=[{"visible": [True]*9}]),
                dict(label="仅科技类", method="update", args=[{"visible": [True, True, True, True, False, True, True, True, False]}]),
                dict(label="仅消费类", method="update", args=[{"visible": [False]*8 + [True]}]),
            ],
            direction="down",
            showactive=True,
        )
    ]
)
```

**参数调整滑块**：
```python
# 动量窗口调整
fig.update_layout(
    sliders=[
        dict(
            active=20,
            steps=[dict(label=str(i), method="update", args=[{"window": i}]) for i in range(10, 51, 5)],
            x=0.1, y=0,
            currentvalue=dict(prefix="动量窗口: ", suffix="天"),
        )
    ]
)
```

**导出功能**：
```python
# 导出HTML（包含交互功能）
fig.write_html("report.html", include_plotlyjs='cdn')

# 导出静态图片（需要kaleido）
fig.write_image("report.png", width=1920, height=1080)
fig.write_image("report.pdf")
```

**5. 辅助类设计**

**CandlestickPlotter（K线图绘制器）**：
```python
class CandlestickPlotter:
    """K线图专用绘制器"""
    
    @staticmethod
    def create_basic_candlestick(df: pd.DataFrame) -> go.Candlestick:
        """创建基础K线图trace"""
        
    @staticmethod
    def add_volume_bar(fig: go.Figure, df: pd.DataFrame) -> go.Figure:
        """添加成交量柱状图"""
        
    @staticmethod
    def add_ma_lines(fig: go.Figure, df: pd.DataFrame, periods: List[int]) -> go.Figure:
        """添加均线（可选：5日、10日、20日）"""
```

**RsrsAnalyzer（RSRS可视化分析）**：
```python
class RsrsAnalyzer:
    """RSRS择时系统可视化分析器"""
    
    def plot_rsrs_score_with_signals(self, rsrs_scores, signals) -> go.Figure:
        """绘制RSRS得分和交易信号"""
        
    def plot_slope_r2_analysis(self, slopes, r2s) -> go.Figure:
        """绘制斜率和R²分析"""
        
    def plot_zscore_distribution(self, zscore_series) -> go.Figure:
        """绘制Z-score分布直方图"""
```

**BacktestDashboard（回测结果仪表盘）**：
```python
class BacktestDashboard:
    """回测结果仪表盘"""
    
    def create_metrics_cards(self, metrics: Dict) -> go.Figure:
        """创建指标卡片"""
        
    def create_equity_curve(self, equity, benchmark) -> go.Figure:
        """创建净值曲线对比图"""
        
    def create_drawdown_chart(self, equity: pd.Series) -> go.Figure:
        """创建回撤曲线图"""
        
    def create_monthly_heatmap(self, returns: pd.Series) -> go.Figure:
        """创建月度收益热力图"""
        
    def create_trade_timeline(self, trades: List[Dict]) -> go.Figure:
        """创建交易时间线"""
        
    def create_holdings_distribution(self, trades: List[Dict]) -> go.Figure:
        """创建持仓分布图"""
```

**InteractiveComponents（交互组件管理）**：
```python
class InteractiveComponents:
    """交互式组件管理器"""
    
    @staticmethod
    def add_range_selector(fig: go.Figure, periods: List[str]) -> go.Figure:
        """添加日期范围选择器"""
        
    @staticmethod
    def add_dropdown_menu(fig: go.Figure, options: List[Dict]) -> go.Figure:
        """添加下拉菜单"""
        
    @staticmethod
    def add_slider(fig: go.Figure, param_name: str, range: tuple) -> go.Figure:
        """添加参数调整滑块"""
        
    @staticmethod
    def add_toggle_buttons(fig: go.Figure, button_configs: List[Dict]) -> go.Figure:
        """添加开关按钮组"""
```

**6. 主题和样式配置**

**预设主题**：
```python
THEME_CONFIG = {
    "light": {
        "template": "plotly_white",
        "colors": {
            "up": "#26A69A",      # 上涨（绿色）
            "down": "#EF5350",    # 下跌（红色）
            "buy": "#00E676",     # 买入信号
            "sell": "#FF1744",    # 卖出信号
            "background": "#FFFFFF",
            "grid": "#E0E0E0"
        }
    },
    "dark": {
        "template": "plotly_dark",
        "colors": {
            "up": "#26A69A",
            "down": "#EF5350",
            "buy": "#00E676",
            "sell": "#FF1744",
            "background": "#1E1E1E",
            "grid": "#3E3E3E"
        }
    }
}
```

**统一样式配置**：
```python
DEFAULT_LAYOUT = {
    "font": {"family": "Arial, sans-serif", "size": 12},
    "hovermode": "x unified",
    "dragmode": "zoom",
    "showlegend": True,
    "legend": {"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1},
    "margin": {"l": 50, "r": 50, "t": 80, "b": 50},
}
```

**7. 性能优化策略**

- **数据降采样**：超过5000个数据点时自动降采样
- **延迟加载**：大型仪表盘分模块按需加载
- **WebGL渲染**：大数据量图表使用`scattergl`替代`scatter`
- **压缩导出**：HTML文件使用`include_plotlyjs='cdn'`减小体积

**8. 使用示例**

**完整工作流**：
```python
from sector_etf_rotation_strategy.visualization import VisualizationEngine

# 初始化可视化引擎
vis_engine = VisualizationEngine(theme="light")

# 1. 查看单个ETF K线和动量回归
fig1 = vis_engine.create_candlestick_chart(
    etf_data=loader.get_etf_daily("159819.SZ", "20240101", "20251012"),
    etf_name="人工智能ETF",
    show_regression=True
)
fig1.show()

# 2. 多ETF对比分析
etf_pool = ["159819.SZ", "515050.SH", "159995.SZ"]
etf_data_dict = {
    name: loader.get_etf_daily(code, start, end) 
    for code, name in zip(etf_pool, ["AI", "5G", "芯片"])
}
fig2 = vis_engine.create_multi_etf_comparison(etf_data_dict, mode="normalized")
fig2.show()

# 3. RSRS择时分析
rsrs_result = rsrs_scorer.calculate_rsrs_score(price_data['high'], price_data['low'])
fig3 = vis_engine.create_rsrs_analysis_dashboard(
    price_data=price_data,  # ETF或指数价格数据
    rsrs_scores=rsrs_result['rsrs_scores'],
    signals=rsrs_result['rsrs_scores'],  # 需要基于RSRS得分生成信号
    slope_series=rsrs_result['betas'],
    r2_series=rsrs_result['r_squareds']
)
fig3.show()

# 4. 回测结果仪表盘
backtest_result = backtester.run_backtest("20200101", "20250930")
fig4 = vis_engine.create_backtest_dashboard(
    backtest_result=backtest_result,
    trades=backtest_result['trades'],
    equity_curve=backtest_result['equity_curve'],
    benchmark_curve=benchmark_data
)
fig4.show()

# 导出报告
vis_engine.export_html(fig4, "backtest_report.html")
```

## 4. 技术规格

### 4.1 性能要求
- **回测期间**: 2020年1月1日 - 2025年9月30日（约5年，1200+个交易日）
- **数据处理**: 支持9个ETF的OHLCV数据处理
- **计算效率**: 单日策略计算时间 < 1秒
- **内存使用**: 数据缓存 < 100MB

### 4.2 数据规格
- **数据源**: Tushare Pro
- **数据频率**: 日频
- **数据格式**: pandas DataFrame
- **索引**: datetime格式
- **列要求**: open, high, low, close, volume

### 4.3 约束条件
- **最小数据要求**: 每个ETF至少25天历史数据
- **数据连续性**: 需要处理节假日和停牌
- **异常处理**: 数据获取失败时的降级处理
- **缓存策略**: 本地缓存7天有效期

### 4.4 依赖库
- **pandas**: 数据处理
- **numpy**: 数值计算
- **scikit-learn**: 线性回归
- **tushare**: 数据源
- **plotly**: 交互式可视化
- **matplotlib**: 可视化（备选）

## 5. 风险分析

### 5.1 策略风险
1. **过拟合风险**: ETF池偏向科技类，存在风格漂移风险
2. **市场风格变化**: 未来市场风格可能影响策略表现
3. **参数敏感性**: 策略参数需要根据市场环境调整
4. **数据质量**: 依赖准确的历史数据

### 5.2 技术风险
1. **数据源风险**: Tushare API稳定性和限制
2. **计算精度**: 浮点数计算精度问题
3. **异常处理**: 网络异常、数据缺失等
4. **性能风险**: 大量数据处理时的性能瓶颈

### 5.3 风险缓解措施
1. **参数验证**: 设置合理的参数范围
2. **异常监控**: 完善的异常处理和日志
3. **数据备份**: 多数据源备选方案
4. **性能优化**: 缓存和批量处理

## 6. 测试计划

### 6.1 单元测试
- **MomentumScorer模块**
  - 测试动量得分计算准确性
  - 测试数据不足时的异常处理
  - 测试边界条件（最小数据量）

- **RsrsScorer模块**
  - 测试RSRS得分计算
  - 测试信号生成逻辑
  - 测试双重确认机制

- **DataLoader模块**
  - 测试数据获取功能
  - 测试缓存机制
  - 测试数据完整性验证

### 6.2 集成测试
- **策略流程测试**
  - 完整的每日策略执行流程
  - 模块间数据传递
  - 异常情况处理

### 6.3 回测验证
- **历史回测**
  - 2020-2025年完整回测
  - 性能指标计算
  - 与文章结果对比验证

- **参数敏感性测试**
  - 动量窗口变化影响
  - RSRS参数变化影响
  - 信号阈值变化影响

### 6.4 验收标准
1. **功能正确性**: 所有核心功能按设计实现
2. **性能达标**: 回测结果与文章描述一致
3. **异常处理**: 优雅处理各种异常情况
4. **代码质量**: 符合代码规范，注释完整
5. **文档完整**: 包含完整的使用文档和API文档

## 7. 项目交付物

### 7.1 代码交付
- **核心模块**: MomentumScorer, RsrsScorer, DataLoader
- **配置文件**: 参数配置和设置
- **测试代码**: 完整的单元测试和集成测试
- **示例代码**: 基础使用示例和回测示例

### 7.2 文档交付
- **PRD文档**: 本需求文档
- **API文档**: 详细的API接口说明
- **使用指南**: 策略使用和配置说明
- **测试报告**: 测试结果和验证报告

### 7.3 验证交付
- **回测报告**: 完整的历史回测结果
- **性能分析**: 策略性能指标和分析
- **风险评估**: 策略风险分析和建议

## 8. 实现状态与开发计划

### 8.1 已完成模块 ✅

| 模块 | 文件路径 | 状态 | 完成时间 |
|------|---------|------|---------|
| MomentumScorer | `strategy/momentum_scorer.py` | ✅ 已完成 | 2025-10 |
| RsrsScorer | `strategy/rsrs_scorer.py` | ✅ 已完成 | 2025-10 |
| TushareLoader | `data/tushare_loader.py` | ✅ 已完成 | 2025-10 |
| IndexDataHelper | `data/index_data_helper.py` | ✅ 已完成 | 2025-10 |

**核心算法已实现**：
- ✅ 斜率动量打分算法（slope × R² × 10000）
- ✅ RSRS择时系统（支持修正标准分和右偏标准分）
- ✅ 优化的信号判断逻辑（买入双重确认、卖出单一确认）
- ✅ ETF和指数数据获取（支持A股和美股）

### 8.2 待开发模块 ⏳

| 模块 | 优先级 | 预计工作量 | 依赖 |
|------|-------|----------|------|
| EtfPoolManager | 高 | 2-3天 | TushareLoader |
| StrategyRunner | 高 | 2-3天 | 所有核心模块 |
| Backtester | 中 | 3-4天 | StrategyRunner |
| SignalGenerator | 低 | 1-2天 | StrategyRunner |
| VisualizationEngine | 中 | 3-4天 | Backtester, RsrsScorer |

### 8.3 开发路线图

#### Phase 1: ETF池管理 (Week 1)
- [ ] EtfPoolManager模块实现
  - [ ] CSV读写功能
  - [ ] ETF查询功能（代码/名称双向查询）
  - [ ] 模糊匹配和交互式选择
  - [ ] 默认ETF池配置
- [ ] 单元测试
- [ ] 使用示例和文档

#### Phase 2: 策略执行引擎 (Week 2)
- [ ] StrategyRunner模块实现
  - [ ] 每日策略执行流程
  - [ ] 数据预处理和验证
  - [ ] 信号生成和记录
- [ ] 集成测试
- [ ] 简单回测验证

#### Phase 3: 回测框架 (Week 3)
- [ ] Backtester模块实现
  - [ ] 历史回测引擎
  - [ ] 性能指标计算
  - [ ] 净值曲线绘制
  - [ ] 交易记录导出
- [ ] 2020-2025年完整回测
- [ ] 性能分析报告
- [ ] 参数敏感性测试

#### Phase 4: 实盘信号生成 (Week 4)
- [ ] SignalGenerator模块实现
  - [ ] 每日信号生成
  - [ ] 格式化报告输出
  - [ ] 多ETF候选展示
- [ ] 实盘使用文档
- [ ] 用户指南编写

#### Phase 5: 可视化引擎 (Week 5)
- [ ] VisualizationEngine模块实现
  - [ ] K线图表模块（单个/多个同屏）
  - [ ] 动量回归线可视化
  - [ ] RSRS择时分析仪表盘
  - [ ] 回测结果交互式仪表盘
- [ ] 辅助类实现
  - [ ] CandlestickPlotter（K线图绘制器）
  - [ ] RsrsAnalyzer（RSRS可视化分析）
  - [ ] BacktestDashboard（回测仪表盘）
  - [ ] InteractiveComponents（交互组件）
- [ ] 主题和样式配置
- [ ] 导出功能（HTML/PNG）
- [ ] 可视化示例和文档
- [ ] 项目交付准备

### 8.4 技术债务与优化项

- [ ] 添加数据缓存机制（减少API调用）
- [ ] 支持多进程并行计算（提升回测速度）
- [ ] 增加更多择时指标（MACD、布林带等）
- [ ] 支持自定义参数优化
- [ ] 添加风险管理模块（止损、仓位管理）
- [ ] Web界面或CLI工具

## 9. 附录

### 9.1 参考资料
- 微信文章：《Claude Code 开发100个量化策略：行业ETF轮动策略（五年10倍）》
- 光大证券研报：《基于阻力支撑相对强度的市场择时》（2017年）
- Tushare Pro API文档

### 9.2 术语说明
- **RSRS**: Resistance Support Relative Strength (阻力支撑相对强度)
- **Z-score**: 标准分数，用于数据标准化
- **R²**: 决定系数，衡量回归模型拟合度
- **OHLCV**: Open, High, Low, Close, Volume (开盘价、最高价、最低价、收盘价、成交量)

---

## 文档信息

**文档版本**: v3.1  
**创建日期**: 2025-10-10  
**最后更新**: 2025-10-13  
**基于文章**: 《Claude Code 开发100个量化策略：行业ETF轮动策略（五年10倍）》  
**文档状态**: 核心模块已完成，ETF池管理、回测框架和可视化引擎待开发

### 版本历史

**v3.1 (2025-10-13)**
- ✅ 新增VisualizationEngine可视化引擎模块完整设计
- ✅ 补充K线图表、RSRS分析、回测仪表盘可视化需求
- ✅ 新增交互式控制组件设计（日期选择、参数调整等）
- ✅ 新增辅助类设计（CandlestickPlotter、RsrsAnalyzer、BacktestDashboard、InteractiveComponents）
- ✅ 补充主题样式配置和性能优化策略
- ✅ 添加完整可视化使用示例
- ✅ 更新依赖库列表（添加plotly）
- ✅ 更新待开发模块表格和开发路线图（Phase 5）

**v3.0 (2025-10-12)**
- ✅ 更新RSRS信号判断逻辑（优化为买入双重确认、卖出单一确认）
- ✅ 补充默认ETF池配置（9只行业ETF列表）
- ✅ 新增EtfPoolManager模块设计
- ✅ 新增StrategyRunner、Backtester、SignalGenerator模块设计
- ✅ 删除已实现模块的示例代码
- ✅ 更新实现状态和开发路线图
- ✅ 重构文档结构，聚焦于实际需要实现的内容

**v2.0 (2025-10-10)**
- 初始PRD创建
- 策略原理分析
- API设计规范

### 核心变更说明

1. **RSRS信号优化**：卖出信号改为单一确认（仅需RSRS < -0.7），不再需要均线确认，实现快速止损
2. **ETF池明确**：根据文章配图补充了具体的9只ETF列表
3. **模块设计完善**：新增5个待实现模块的详细设计（含可视化引擎）
4. **可视化需求补充**：基于Plotly的交互式可视化仪表盘完整设计
5. **文档结构优化**：移除冗余的示例代码，聚焦于实际开发需求