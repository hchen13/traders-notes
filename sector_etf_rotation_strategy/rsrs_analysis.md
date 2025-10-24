# RSRS指标Z-score标准化分析

## 问题概述

用户观察到：Z-score窗口设置为600，但RSRS得分序列中只有18个NaN值，而不是预期的600个NaN值。

## 分析结果

### 1. NaN值来源分解

通过详细的代码分析，确认了NaN值的分布：

- **前17个NaN**: 来自RSRS回归窗口限制（rsrs_window=18）
- **第18个NaN**: 来自原始数据中的NaN值（索引153位置）
- **总计18个NaN**: 而不是预期的600个

### 2. 关键发现

**当前实现的行为**:
```python
# _calculate_zscore方法中使用min_periods=1
rolling_mean = series.rolling(window=actual_window, min_periods=1).mean()
rolling_std = series.rolling(window=actual_window, min_periods=1).std()
```

**标准实现应该是**:
```python
# 标准做法使用min_periods=window
rolling_mean = series.rolling(window=actual_window, min_periods=actual_window).mean()
rolling_std = series.rolling(window=actual_window, min_periods=actual_window).std()
```

### 3. 两种实现的对比

| 实现方式 | min_periods | NaN数量 | 开始有效计算的时间点 |
|---------|-------------|---------|-------------------|
| 当前实现 | 1 | 18 | 索引18开始 |
| 标准实现 | window (600) | 616 | 索引600开始 |

### 4. 技术分析视角

#### 当前实现的特点：
- **优点**:
  - 数据利用率高，早期就能产生信号
  - 适合短期交易策略
  - 减少了数据预热期

- **缺点**:
  - 早期z-score基于少量数据，统计意义不强
  - 可能产生不稳定信号
  - 不符合标准的技术分析做法

#### 标准实现的特点：
- **优点**:
  - 统计意义更强，基于充分样本
  - 信号更稳定可靠
  - 符合技术分析标准做法

- **缺点**:
  - 需要更长的数据预热期（600天）
  - 早期数据无法利用
  - 可能错过早期交易机会

### 5. RSRS指标的理论背景

RSRS（相对强弱择时）指标通常使用：
- **回归窗口**: 18-25天（短期回归）
- **标准化窗口**: 600天（长期统计，约2.5年交易数据）

600天窗口的选择是为了获得充分的统计样本，确保z-score的稳定性和可靠性。

## 建议

### 选项1：保持当前实现
如果策略目标是：
- 需要早期信号
- 数据量有限
- 偏向短期交易

### 选项2：改为标准实现
如果策略目标是：
- 追求信号稳定性
- 符合标准技术分析
- 有充足的历史数据

### 选项3：提供配置选项
让用户可以选择使用哪种实现方式：
```python
def __init__(self, rsrs_window=18, zscore_window=600, min_periods=None):
    if min_periods is None:
        min_periods = zscore_window  # 标准实现
    self.min_periods = min_periods
```

## 推荐方案

**建议采用选项3**，提供配置灵活性，因为：
1. 不同策略需求不同
2. 保持了向后兼容性
3. 用户可以根据具体情况选择
4. 更符合量化开发的最佳实践