# ETF轮动策略回测开发进度

## 开发目标
在play.py中实现极简的ETF轮动策略回测系统，基于次日成交机制。

## 核心参数
- 初始资金: 10万元
- 交易手续费: 万分之5(0.05%)
- 最大持仓: top_k=2个ETF
- ETF池: 通过EtfPoolManager动态获取

## 开发任务清单

### 第1步：创建todo.md文件跟踪进度 ✅
- [x] 创建todo.md
- [x] 设置TodoWrite工具跟踪

### 第2步：实现Portfolio类基础结构 🚧
- [ ] Portfolio类初始化方法
- [ ] 核心属性定义（positions, cash, pending_orders等）
- [ ] 基本数据结构

### 第3步：实现Portfolio属性方法 ⏳
- [ ] equity属性（总资产）
- [ ] upl属性（未实现盈亏）
- [ ] current_positions属性（当前持仓信息）
- [ ] available_cash属性（可用资金）

### 第4步：实现交易标记机制 ⏳
- [ ] open_positions()方法：标记买入订单
- [ ] 避免重复买入同一ETF的逻辑
- [ ] 买入订单数据结构

### 第5步：实现信号检查和卖出标记 ⏳
- [ ] update_position_status()方法：检查SELL信号
- [ ] 标记卖出订单逻辑
- [ ] 卖出订单数据结构

### 第6步：实现次日成交执行逻辑 ⏳
- [ ] update_market_status()方法：执行挂单
- [ ] 根据open价格计算成交
- [ ] 处理交易成本（0.05%手续费）
- [ ] 更新持仓和现金状态

### 第7步：集成到main函数 ⏳
- [ ] 在main()中实例化Portfolio
- [ ] 替换464-483行的简单display循环
- [ ] 实现完整的回测流程

### 第8步：添加结果统计输出 ✅
- [x] 计算总收益率
- [x] 统计交易次数和胜率
- [x] 输出详细回测报告
- [x] 添加基础统计、交易统计、持仓统计、现金统计

### 第9步：集成可视化引擎 ✅
- [x] Portfolio类添加历史数据收集方法
- [x] Portfolio类添加get_equity_series()方法收集每日净值
- [x] Portfolio类添加get_trades_for_analysis()方法转换交易数据
- [x] 集成BacktestDashboard生成完整可视化报告
- [x] 使用TushareLoader获取benchmark数据作为基准
- [x] 使用show()方法直接显示报告，不保存文件

## 🎉 开发完成总结

### 完整功能清单
✅ **数据准备**: ETF池管理、数据加载、对齐处理
✅ **策略计算**: 动量打分、RSRS择时、信号生成
✅ **回测引擎**: Portfolio类管理、次日成交机制、交易记录
✅ **结果统计**: 基础统计、交易统计、持仓统计、现金统计
✅ **可视化报告**: 完整交互式HTML报告、基准对比

### 核心特性
- **极简设计**: 代码简洁，功能完整
- **次日成交**: 信号当天标记，次日实际交易
- **多ETF持仓**: 同时持有top_k个最优ETF
- **实时可视化**: 回测过程和结果的专业图表展示
- **基准对比**: 使用沪深300作为基准指数

### 使用方式
运行`python play.py`即可开始完整的ETF轮动策略回测，并自动生成专业的可视化报告！

## 技术设计要点

### Portfolio类核心设计
- **次日成交机制**: 信号当天标记，次日执行
- **状态分离**: 持仓状态 vs 挂单状态
- **资金管理**: 等分资金，避免重复买入

### 关键方法
- `open_positions()`: 标记买入
- `update_market_status()`: 执行挂单
- `update_position_status()`: 检查信号标记卖出

### 集成策略
- 利用现有的etf_pool_manager, momentum_scores_dict, rsrs_scores_dict, signals_dict
- 在main()循环中添加Portfolio调用
- 保持代码极简，易于理解和调试

## 遇到的问题
*暂无*

## 解决方案记录
*暂无*

---
更新时间: 2025-01-22