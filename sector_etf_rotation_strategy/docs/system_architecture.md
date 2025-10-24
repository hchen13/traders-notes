# Sector ETF轮动策略系统架构与流程图

## 📋 文档概述

本文档通过图表形式详细展示sector ETF轮动策略系统的架构设计、数据流转、策略执行流程和核心算法实现。

## 🏗️ 系统整体架构

### 系统分层架构图

```mermaid
graph TB
    subgraph "用户界面层"
        CLI[CLI工具]
        VIZ[可视化仪表盘]
        API[API接口]
    end

    subgraph "应用服务层"
        BT[Backtester<br/>回测引擎]
        SR[StrategyRunner<br/>策略执行器]
        BM[BacktestManager<br/>回测管理器]
    end

    subgraph "策略计算层"
        MS[MomentumScorer<br/>动量打分器]
        RS[RsrsScorer<br/>RSRS择时器]
        SG[SignalGenerator<br/>信号生成器]
    end

    subgraph "数据管理层"
        TL[TushareLoader<br/>数据加载器]
        EP[EtfPoolManager<br/>ETF池管理器]
        CM[CacheManager<br/>缓存管理器]
    end

    subgraph "基础设施层"
        TS[Tushare API<br/>数据源]
        FS[文件系统<br/>本地存储]
        DB[(数据库<br/>缓存)]
    end

    %% 连接关系
    CLI --> BT
    VIZ --> BT
    API --> BM

    BT --> SR
    BM --> BT
    SR --> MS
    SR --> RS
    SR --> SG

    MS --> TL
    RS --> TL
    SG --> EP

    TL --> TS
    TL --> CM
    EP --> FS
    CM --> DB

    %% 样式定义
    classDef userLayer fill:#e1f5fe
    classDef appLayer fill:#f3e5f5
    classDef strategyLayer fill:#e8f5e8
    classDef dataLayer fill:#fff3e0
    classDef infraLayer fill:#fce4ec

    class CLI,VIZ,API userLayer
    class BT,SR,BM appLayer
    class MS,RS,SG strategyLayer
    class TL,EP,CM dataLayer
    class TS,FS,DB infraLayer
```

### 核心模块依赖关系图

```mermaid
graph LR
    subgraph "回测引擎核心"
        BT[Backtester]
        SR[StrategyRunner]
    end

    subgraph "策略计算模块"
        MS[MomentumScorer]
        RS[RsrsScorer]
    end

    subgraph "数据管理模块"
        TL[TushareLoader]
        EP[EtfPoolManager]
    end

    subgraph "可视化模块"
        VE[VisualizationEngine]
        RA[RSRSAnalyzer]
    end

    %% 依赖关系
    BT --> SR
    SR --> MS
    SR --> RS
    SR --> TL
    SR --> EP

    BT --> VE
    VE --> RA

    MS --> TL
    RS --> TL

    %% 数据流方向
    TL -.->|数据提供| MS
    TL -.->|数据提供| RS
    EP -.->|ETF配置| SR

    %% 样式
    classDef core fill:#ffcdd2
    classDef strategy fill:#c8e6c9
    classDef data fill:#fff9c4
    classDef viz fill:#bbdefb

    class BT,SR core
    class MS,RS strategy
    class TL,EP data
    class VE,RA viz
```

## 🔄 策略执行流程

### 完整回测流程图

```mermaid
flowchart TD
    START([开始回测]) --> INIT[初始化回测引擎]
    INIT --> PARAM{设置参数<br/>初始资金、手续费、滑点}
    PARAM --> LOAD[加载ETF池配置]
    LOAD --> DATES[获取交易日历]

    DATES --> LOOP_START{开始日期循环}
    LOOP_START --> DATA_LOAD[加载历史数据<br/>回溯650天]

    DATA_LOAD --> DATA_CHECK{数据完整性检查}
    DATA_CHECK -->|失败| SKIP[跳过该交易日]
    DATA_CHECK -->|成功| MOMENTUM[计算所有ETF动量得分]

    MOMENTUM --> SELECT[选择最佳ETF]
    SELECT --> RSRS[计算RSRS择时信号]
    RSRS --> SIGNAL[生成最终交易信号]

    SIGNAL --> TRADE_CHECK{信号检查}
    TRADE_CHECK -->|SELL| SELL[执行卖出操作]
    TRADE_CHECK -->|BUY| BUY[执行买入操作]
    TRADE_CHECK -->|KEEP| HOLD[保持现状]

    SELL --> RECORD[记录净值和交易]
    BUY --> RECORD
    HOLD --> RECORD
    SKIP --> NEXT_DATE

    RECORD --> NEXT_DATE{是否为最后一天}
    NEXT_DATE -->|否| LOOP_START
    NEXT_DATE -->|是| CALC_METRICS[计算性能指标]

    CALC_METRICS --> RESULT[生成回测报告]
    RESULT --> VIZ[可视化展示]
    VIZ --> END([回测结束])

    %% 样式定义
    classDef startEnd fill:#4caf50,color:#fff
    classDef process fill:#2196f3,color:#fff
    classDef decision fill:#ff9800,color:#fff
    classDef action fill:#9c27b0,color:#fff

    class START,END startEnd
    class INIT,PARAM,LOAD,DATES,DATA_LOAD,MOMENTUM,SELECT,RSRS,SIGNAL,RECORD,CALC_METRICS,RESULT,VIZ process
    class DATA_CHECK,TRADE_CHECK,NEXT_DATE decision
    class SKIP,SELL,BUY,HOLD action
```

### 动量计算详细流程

```mermaid
flowchart TD
    MOMENTUM_START([动量计算开始]) --> LOOP_ETFS{遍历ETF池}

    LOOP_ETFS --> GET_DATA[获取ETF价格数据]
    GET_DATA --> LENGTH_CHECK{数据长度检查<br/>至少25天}

    LENGTH_CHECK -->|不足| CONTINUE_ETFS[跳过该ETF]
    LENGTH_CHECK -->|充足| NORMALIZE[价格归一化<br/>首日价格=1]

    NORMALIZE --> REGRESS[线性回归拟合<br/>y = ax + b]
    REGRESS --> CALC_SLOPE[计算斜率a<br/>趋势强度]
    REGRESS --> CALC_R2[计算R²<br/>趋势稳定性]

    CALC_SLOPE --> SCORE[计算动量得分<br/>得分 = 10000 × 斜率 × R²]
    CALC_R2 --> SCORE

    SCORE --> STORE_SCORE[存储得分]
    CONTINUE_ETFS --> NEXT_ETF{下一个ETF}
    STORE_SCORE --> NEXT_ETF

    NEXT_ETF --> LOOP_ETFS
    LOOP_ETFS -->|所有ETF计算完成| SELECT_BEST[选择最佳ETF<br/>最高得分]

    SELECT_BEST --> MOMENTUM_END([动量计算结束])

    %% 样式
    classDef startEnd fill:#4caf50,color:#fff
    classDef process fill:#2196f3,color:#fff
    classDef decision fill:#ff9800,color:#fff
    classDef data fill:#9c27b0,color:#fff

    class MOMENTUM_START,MOMENTUM_END startEnd
    class GET_DATA,NORMALIZE,REGRESS,CALC_SLOPE,CALC_R2,SCORE,STORE_SCORE,SELECT_BEST process
    class LENGTH_CHECK,NEXT_ETF decision
    class CONTINUE_ETFS data
```

### RSRS择时计算流程

```mermaid
flowchart TD
    RSRS_START([RSRS计算开始]) --> WINDOW[获取18天窗口数据<br/>最高价和最低价]

    WINDOW --> REGRESS_RSRS[OLS回归分析<br/>最低价 → 最高价]
    REGRESS_RSRS --> GET_SLOPE[提取斜率β]
    REGRESS_RSRS --> GET_R2[提取R²]

    GET_SLOPE --> STORE_SLOPE[存储斜率序列]
    GET_R2 --> STORE_R2[存储R²序列]

    STORE_SLOPE --> CHECK_WINDOW{是否计算完<br/>所有时间点}
    STORE_R2 --> CHECK_WINDOW

    CHECK_WINDOW -->|否| WINDOW
    CHECK_WINDOW -->|是| ZSCORE[Z-score标准化<br/>600天滚动窗口]

    ZSCORE --> CALC_FINAL[计算最终RSRS得分]
    CALC_FINAL --> MA_FILTER[均线趋势过滤<br/>20日均线vs5日前均线]

    MA_FILTER --> SIGNAL_DECISION{信号决策}
    SIGNAL_DECISION -->|RSRS>0.7 且 均线上升| BUY_SIGNAL[买入信号<br/>双重确认]
    SIGNAL_DECISION -->|RSRS<-0.7| SELL_SIGNAL[卖出信号<br/>单一确认]
    SIGNAL_DECISION -->|其他情况| KEEP_SIGNAL[持有信号]

    BUY_SIGNAL --> RSRS_END([RSRS计算结束])
    SELL_SIGNAL --> RSRS_END
    KEEP_SIGNAL --> RSRS_END

    %% 样式
    classDef startEnd fill:#4caf50,color:#fff
    classDef process fill:#2196f3,color:#fff
    classDef decision fill:#ff9800,color:#fff
    classDef signal fill:#e91e63,color:#fff

    class RSRS_START,RSRS_END startEnd
    class WINDOW,REGRESS_RSRS,GET_SLOPE,GET_R2,STORE_SLOPE,STORE_R2,ZSCORE,CALC_FINAL,MA_FILTER process
    class CHECK_WINDOW,SIGNAL_DECISION decision
    class BUY_SIGNAL,SELL_SIGNAL,KEEP_SIGNAL signal
```

## 💰 交易执行流程

### 交易执行逻辑图

```mermaid
flowchart TD
    TRADE_START([收到交易信号]) --> SIGNAL_TYPE{信号类型}

    SIGNAL_TYPE -->|SELL| CHECK_POSITION{检查当前持仓}
    SIGNAL_TYPE -->|BUY| CHECK_TARGET{检查目标ETF}
    SIGNAL_TYPE -->|KEEP| NO_ACTION[无操作]

    CHECK_POSITION -->|有持仓| GET_PRICE_SELL[获取当前价格]
    CHECK_POSITION -->|无持仓| NO_ACTION

    GET_PRICE_SELL --> PRICE_CHECK_SELL{价格有效性检查}
    PRICE_CHECK_SELL -->|异常| LOG_SKIP[记录跳过交易]
    PRICE_CHECK_SELL -->|正常| CALC_SELL[计算卖出收入]

    CALC_SELL --> EXECUTE_SELL[执行卖出操作]
    EXECUTE_SELL --> UPDATE_STATE_SELL[更新持仓状态]
    UPDATE_STATE_SELL --> RECORD_TRADE_SELL[记录交易]

    CHECK_TARGET -->|目标ETF存在| SAME_POSITION{是否已持有该ETF}
    CHECK_TARGET -->|目标ETF不存在| NO_ACTION

    SAME_POSITION -->|不同ETF| SELL_FIRST[先卖出当前持仓]
    SAME_POSITION -->|相同ETF| NO_ACTION
    SAME_POSITION -->|无持仓| GET_PRICE_BUY[获取目标价格]

    SELL_FIRST --> GET_PRICE_BUY
    GET_PRICE_BUY --> PRICE_CHECK_BUY{价格有效性检查}

    PRICE_CHECK_BUY -->|异常| LOG_SKIP
    PRICE_CHECK_BUY -->|正常| CALC_BUY[计算可买份额]

    CALC_BUY --> FUNDS_CHECK{资金充足性检查}
    FUNDS_CHECK -->|不足| LOG_INSUFFICIENT[记录资金不足]
    FUNDS_CHECK -->|充足| EXECUTE_BUY[执行买入操作]

    EXECUTE_BUY --> UPDATE_STATE_BUY[更新持仓状态]
    UPDATE_STATE_BUY --> RECORD_TRADE_BUY[记录交易]

    RECORD_TRADE_SELL --> TRADE_END([交易执行结束])
    RECORD_TRADE_BUY --> TRADE_END
    LOG_SKIP --> TRADE_END
    LOG_INSUFFICIENT --> TRADE_END
    NO_ACTION --> TRADE_END

    %% 样式
    classDef startEnd fill:#4caf50,color:#fff
    classDef process fill:#2196f3,color:#fff
    classDef decision fill:#ff9800,color:#fff
    classDef action fill:#9c27b0,color:#fff
    classDef warning fill:#f44336,color:#fff

    class TRADE_START,TRADE_END startEnd
    class GET_PRICE_SELL,GET_PRICE_BUY,CALC_SELL,CALC_BUY,EXECUTE_SELL,EXECUTE_BUY,UPDATE_STATE_SELL,UPDATE_STATE_BUY process
    class SIGNAL_TYPE,CHECK_POSITION,CHECK_TARGET,SAME_POSITION,PRICE_CHECK_SELL,PRICE_CHECK_BUY,FUNDS_CHECK decision
    class SELL_FIRST,NO_ACTION action
    class LOG_SKIP,LOG_INSUFFICIENT warning
```

### 资金管理流程图

```mermaid
flowchart LR
    subgraph "买入资金计算"
        CASH[当前现金] --> COST_RATE[计算成本率<br/>1 + 手续费 + 滑点]
        PRICE[目标价格] --> MAX_SHARES[计算最大可买份额<br/>现金 / (价格 × 成本率)]
        COST_RATE --> MAX_SHARES
        MAX_SHARES --> ADJUST[调整为100份倍数]
        ADJUST --> MIN_CHECK{份额>=100?}
        MIN_CHECK -->|是| CALC_COST[计算交易成本]
        MIN_CHECK -->|否| REJECT[拒绝交易]
    end

    subgraph "卖出收入计算"
        SHARES[持有份额] --> REVENUE_RATE[计算收入率<br/>1 - 手续费 - 滑点]
        SELL_PRICE[卖出价格] --> GROSS_REVENUE[计算毛收入<br/>份额 × 价格]
        REVENUE_RATE --> NET_REVENUE[计算净收入<br/>毛收入 × 收入率]
        GROSS_REVENUE --> NET_REVENUE
        NET_REVENUE --> CALC_PROFIT[计算盈亏<br/>净收入 - 持仓成本]
    end

    CALC_COST --> UPDATE_CASH[更新现金余额]
    CALC_PROFIT --> UPDATE_CASH

    UPDATE_CASH --> END([资金更新完成])
    REJECT --> END

    %% 样式
    classDef buy fill:#4caf50,color:#fff
    classDef sell fill:#f44336,color:#fff
    classDef common fill:#2196f3,color:#fff
    classDef result fill:#ff9800,color:#fff

    class CASH,COST_RATE,PRICE,MAX_SHARES,ADJUST,CALC_COST buy
    class SHARES,REVENUE_RATE,SELL_PRICE,GROSS_REVENUE,NET_REVENUE,CALC_PROFIT sell
    class UPDATE_CASH,END common
    class MIN_CHECK,REJECT result
```

## 📊 数据流转图

### 数据获取与处理流程

```mermaid
flowchart TD
    subgraph "数据源"
        TS[Tushare API]
        LOCAL[本地文件]
        CACHE[缓存系统]
    end

    subgraph "数据加载"
        TL[TushareLoader]
        EP[EtfPoolManager]
    end

    subgraph "数据处理"
        QFQ[前复权处理]
        VALID[数据验证]
        CLEAN[数据清洗]
    end

    subgraph "数据存储"
        MEMORY[内存缓存]
        DISK[磁盘存储]
        DB_CACHE[(数据库缓存)]
    end

    subgraph "数据使用"
        MS[MomentumScorer]
        RS[RsrsScorer]
        BT[Backtester]
    end

    %% 数据流
    TS --> TL
    LOCAL --> EP
    CACHE --> TL

    TL --> QFQ
    EP --> VALID

    QFQ --> CLEAN
    VALID --> CLEAN

    CLEAN --> MEMORY
    MEMORY --> DB_CACHE
    MEMORY --> DISK

    MEMORY --> MS
    MEMORY --> RS
    MEMORY --> BT

    %% 缓存回读
    DB_CACHE -.->|缓存命中| TL
    DISK -.->|文件读取| EP

    %% 样式
    classDef source fill:#e3f2fd
    classDef load fill:#f1f8e9
    classDef process fill:#fff3e0
    classDef storage fill:#fce4ec
    classDef usage fill:#f3e5f5

    class TS,LOCAL,CACHE source
    class TL,EP load
    class QFQ,VALID,CLEAN process
    class MEMORY,DISK,DB_CACHE storage
    class MS,RS,BT usage
```

### 缓存系统架构

```mermaid
graph TB
    subgraph "缓存策略"
        L1[L1缓存<br/>内存缓存]
        L2[L2缓存<br/>本地文件]
        L3[L3缓存<br/>数据库]
    end

    subgraph "缓存管理"
        CM[CacheManager]
        EVICTION[缓存淘汰策略]
        REFRESH[缓存刷新机制]
    end

    subgraph "缓存键管理"
        KEY_GEN[缓存键生成<br/>ETF代码_起止日期]
        KEY_VALID[键有效性检查]
        KEY_EXPIRE[键过期管理]
    end

    subgraph "缓存操作"
        GET[缓存读取]
        SET[缓存写入]
        DEL[缓存删除]
        CLEAR[缓存清理]
    end

    %% 连接关系
    CM --> L1
    CM --> L2
    CM --> L3

    CM --> EVICTION
    CM --> REFRESH

    KEY_GEN --> KEY_VALID
    KEY_VALID --> KEY_EXPIRE

    GET --> L1
    GET --> L2
    GET --> L3

    SET --> L1
    SET --> L2
    SET --> L3

    DEL --> L1
    DEL --> L2
    DEL --> L3

    CLEAR --> L1
    CLEAR --> L2
    CLEAR --> L3

    %% 样式
    classDef cache fill:#e8f5e8
    classDef manage fill:#fff2cc
    classDef key fill:#ffe6cc
    classDef operation fill:#dae8fc

    class L1,L2,L3 cache
    class CM,EVICTION,REFRESH manage
    class KEY_GEN,KEY_VALID,KEY_EXPIRE key
    class GET,SET,DEL,CLEAR operation
```

## 🎯 算法实现细节

### 动量打分算法流程

```mermaid
graph TD
    INPUT[输入价格序列] --> WINDOW[提取最近N天数据<br/>默认N=20]
    WINDOW --> NORM[价格归一化处理<br/>首日价格=1.0]

    NORM --> REGRESS[线性回归分析]
    subgraph "回归分析详情"
        X[X轴：1,2,3,...,N]
        Y[Y轴：归一化价格]
        MODEL[模型：y = ax + b]
        REGRESS --> X
        REGRESS --> Y
        REGRESS --> MODEL
    end

    MODEL --> SLOPE[提取斜率a<br/>衡量趋势强度]
    MODEL --> R2[提取R²值<br/>衡量拟合优度]

    SLOPE --> SCORE[计算动量得分]
    R2 --> SCORE

    SCORE --> FORMULA[得分 = 10000 × a × R²]
    FORMULA --> OUTPUT[输出动量得分]

    %% 注释
    note right of SCORE
        <b>设计理念</b><br/>
        • 斜率a：正值上涨，负值下跌<br/>
        • R²值：接近1表示趋势稳定<br/>
        • 乘以10000：便于比较
    end note

    %% 样式
    classDef input fill:#e1f5fe
    classDef process fill:#e8f5e8
    classDef math fill:#fff3e0
    classDef output fill:#f3e5f5

    class INPUT input
    class WINDOW,NORM,REGRESS,SCORE process
    class X,Y,MODEL,SLOPE,R2,FORMULA math
    class OUTPUT output
```

### RSRS择时算法流程

```mermaid
graph TD
    INPUT_PRICE[输入OHLC价格数据] --> EXTRACT[提取高低价序列]

    EXTRACT --> ROLLING[滚动窗口处理]
    subgraph "滚动窗口参数"
        WINDOW_SIZE[窗口大小：18天]
        STEP_SIZE[步长：1天]
        ROLLING --> WINDOW_SIZE
        ROLLING --> STEP_SIZE
    end

    ROLLING --> OLS[OLS回归分析<br/>最低价 → 最高价]
    OLS --> BETA[提取斜率β<br/>支撑阻力强度]
    OLS --> RSQUARED[提取R²<br/>回归拟合度]

    BETA --> BETA_SERIES[构建斜率时间序列]
    RSQUARED --> R2_SERIES[构建R²时间序列]

    BETA_SERIES --> ZSCORE[Z-score标准化]
    subgraph "标准化参数"
        Z_WINDOW[标准化窗口：600天]
        ZSCORE --> Z_WINDOW
    end

    ZSCORE --> Z_SERIES[Z-score时间序列]

    Z_SERIES --> CALC_RSRS[计算RSRS得分]
    R2_SERIES --> CALC_RSRS
    BETA_SERIES --> CALC_RSRS

    CALC_RSRS --> FORMULA_RSRS[RSRS得分 = Z-score × R² × β]
    FORMULA_RSRS --> FILTER[均线趋势过滤]

    FILTER --> SIGNAL_GEN[生成交易信号]
    SIGNAL_GEN --> OUTPUT_SIGNAL[输出最终信号]

    %% 决策逻辑子图
    subgraph "信号生成逻辑"
        DECISION{决策判断}
        BUY_COND[RSRS > 0.7 且 MA上升]
        SELL_COND[RSRS < -0.7]

        SIGNAL_GEN --> DECISION
        DECISION --> BUY_COND
        DECISION --> SELL_COND
        BUY_COND --> BUY_SIG[买入信号]
        SELL_COND --> SELL_SIG[卖出信号]
        DECISION --> KEEP_SIG[持有信号]
    end

    %% 样式
    classDef input fill:#e1f5fe
    classDef process fill:#e8f5e8
    classDef math fill:#fff3e0
    classDef decision fill:#ffecb3
    classDef output fill:#f3e5f5

    class INPUT_PRICE input
    class EXTRACT,ROLLING,OLS,ZSCORE,CALC_RSRS,FILTER process
    class WINDOW_SIZE,STEP_SIZE,BETA,RSQUARED,Z_WINDOW,FORMULA_RSRS math
    class DECISION decision
    class OUTPUT_SIGNAL,BUY_SIG,SELL_SIG,KEEP_SIG output
```

## 📈 性能指标计算流程

### 回测性能分析流程

```mermaid
flowchart TD
    TRADE_RECORDS[交易记录] --> PAIR_TRADES[配对交易分析]
    DAILY_RECORDS[每日净值记录] --> RETURN_CALC[收益率计算]

    PAIR_TRADES --> TRADE_METRICS[交易指标计算]
    subgraph "交易指标"
        TOTAL_TRADES[总交易次数]
        WIN_RATE[胜率]
        AVG_PROFIT[平均盈亏]
        HOLDING_DAYS[平均持仓天数]

        TRADE_METRICS --> TOTAL_TRADES
        TRADE_METRICS --> WIN_RATE
        TRADE_METRICS --> AVG_PROFIT
        TRADE_METRICS --> HOLDING_DAYS
    end

    RETURN_CALC --> RETURN_METRICS[收益指标计算]
    subgraph "收益指标"
        TOTAL_RETURN[总收益率]
        ANNUAL_RETURN[年化收益率]
        CUMULATIVE[累计净值曲线]

        RETURN_METRICS --> TOTAL_RETURN
        RETURN_METRICS --> ANNUAL_RETURN
        RETURN_METRICS --> CUMULATIVE
    end

    RETURN_CALC --> RISK_METRICS[风险指标计算]
    subgraph "风险指标"
        MAX_DRAWDOWN[最大回撤]
        SHARPE_RATIO[夏普比率]
        VOLATILITY[波动率]

        RISK_METRICS --> MAX_DRAWDOWN
        RISK_METRICS --> SHARPE_RATIO
        RISK_METRICS --> VOLATILITY
    end

    TRADE_METRICS --> FINAL_REPORT[最终回测报告]
    RETURN_METRICS --> FINAL_REPORT
    RISK_METRICS --> FINAL_REPORT

    FINAL_REPORT --> VISUALIZATION[可视化展示]

    %% 样式
    classDef data fill:#e1f5fe
    classDef calculation fill:#e8f5e8
    classDef metrics fill:#fff3e0
    classDef report fill:#f3e5f5

    class TRADE_RECORDS,DAILY_RECORDS data
    class PAIR_TRADES,RETURN_CALC calculation
    class TRADE_METRICS,RETURN_METRICS,RISK_METRICS metrics
    class FINAL_REPORT,VISUALIZATION report
```

### 夏普比率计算详解

```mermaid
graph TD
    DAILY_RETURNS[每日收益率序列] --> RF_RATE[无风险利率<br/>默认3%年化]

    RF_RATE --> DAILY_RF[日化无风险利率<br/>3% / 252]
    DAILY_RETURNS --> EXCESS_RET[超额收益率计算<br/>日收益率 - 日化无风险利率]
    DAILY_RF --> EXCESS_RET

    EXCESS_RET --> MEAN_EXCESS[平均超额收益率]
    EXCESS_RET --> STD_EXCESS[超额收益率标准差]

    MEAN_EXCESS --> SHARPE_DAILY[日化夏普比率<br/>平均超额收益 / 标准差]
    STD_EXCESS --> SHARPE_DAILY

    SHARPE_DAILY --> ANNUALIZE[年化处理]
    ANNUALIZE --> SQRT_FACTOR[乘以√252<br/>252个交易日]

    SQRT_FACTOR --> SHARPE_FINAL[最终夏普比率]

    %% 注释
    note right of SHARPE_FINAL
        <b>夏普比率含义</b><br/>
        • > 1.0：良好表现<br/>
        • > 2.0：优秀表现<br/>
        • > 3.0：极佳表现<br/>
        • < 0：风险调整后亏损
    end note

    %% 样式
    classDef input fill:#e1f5fe
    classDef process fill:#e8f5e8
    classDef math fill:#fff3e0
    classDef result fill:#f3e5f5

    class DAILY_RETURNS input
    class RF_RATE,DAILY_RF,EXCESS_RET,MEAN_EXCESS,STD_EXCESS,SHARPE_DAILY,ANNUALIZE,SQRT_FACTOR process
    class SHARPE_FINAL result
```

## 🔧 系统配置与参数

### 策略参数配置图

```mermaid
graph TB
    subgraph "动量策略参数"
        MOM_WINDOW[动量窗口：20天]
        MOM_MIN_DAYS[最少数据：25天]
        MOM_FACTOR[放大因子：10000]
    end

    subgraph "RSRS策略参数"
        RSRS_WINDOW[RSRS窗口：18天]
        ZSCORE_WINDOW[Z-score窗口：600天]
        RSRS_THRESHOLD[信号阈值：0.7]
        MA_WINDOW[均线窗口：20天]
        MA_DIFF[均线比较天数：5天]
    end

    subgraph "交易参数"
        INITIAL_CAPITAL[初始资金：10万]
        COMMISSION[手续费：0.03%]
        SLIPPAGE[滑点：0.01%]
        MIN_SHARES[最小份额：100份]
    end

    subgraph "风控参数"
        MAX_POSITION[最大仓位：100%]
        HARD_STOP[硬性止损：8%]
        DATA_VALID[数据验证：25天]
    end

    subgraph "缓存参数"
        CACHE_EXPIRE[缓存过期：1天]
        MAX_CACHE_SIZE[最大缓存：1000条]
        CLEANUP_INTERVAL[清理间隔：1小时]
    end

    %% 参数关系
    MOM_WINDOW --> MOM_MIN_DAYS
    RSRS_THRESHOLD --> MA_WINDOW
    COMMISSION --> SLIPPAGE
    INITIAL_CAPITAL --> MAX_POSITION

    %% 样式
    classDef momentum fill:#4caf50,color:#fff
    classDef rsrs fill:#2196f3,color:#fff
    classDef trade fill:#ff9800,color:#fff
    classDef risk fill:#f44336,color:#fff
    classDef cache fill:#9c27b0,color:#fff

    class MOM_WINDOW,MOM_MIN_DAYS,MOM_FACTOR momentum
    class RSRS_WINDOW,ZSCORE_WINDOW,RSRS_THRESHOLD,MA_WINDOW,MA_DIFF rsrs
    class INITIAL_CAPITAL,COMMISSION,SLIPPAGE,MIN_SHARES trade
    class MAX_POSITION,HARD_STOP,DATA_VALID risk
    class CACHE_EXPIRE,MAX_CACHE_SIZE,CLEANUP_INTERVAL cache
```

### ETF池配置管理

```mermaid
graph LR
    subgraph "ETF池来源"
        DEFAULT[默认ETF池]
        CSV_FILE[CSV配置文件]
        DYNAMIC[动态筛选]
    end

    subgraph "ETF池管理"
        MANAGER[EtfPoolManager]
        VALIDATOR[ETF验证器]
        UPDATER[ETF更新器]
    end

    subgraph "ETF筛选条件"
        MIN_AUM[最小规模：2亿]
        MIN_AGE[上市时间：1年]
        LIQUIDITY[流动性要求]
        SECTOR[行业分布]
    end

    subgraph "ETF输出"
        CODE_LIST[ETF代码列表]
        NAME_MAP[代码名称映射]
        SECTOR_MAP[行业分类映射]
    end

    DEFAULT --> MANAGER
    CSV_FILE --> MANAGER
    DYNAMIC --> UPDATER

    MANAGER --> VALIDATOR
    VALIDATOR --> MIN_AUM
    VALIDATOR --> MIN_AGE
    VALIDATOR --> LIQUIDITY
    VALIDATOR --> SECTOR

    UPDATER --> MANAGER

    MANAGER --> CODE_LIST
    MANAGER --> NAME_MAP
    MANAGER --> SECTOR_MAP

    %% 样式
    classDef source fill:#e1f5fe
    classDef manage fill:#e8f5e8
    classDef filter fill:#fff3e0
    classDef output fill:#f3e5f5

    class DEFAULT,CSV_FILE,DYNAMIC source
    class MANAGER,VALIDATOR,UPDATER manage
    class MIN_AUM,MIN_AGE,LIQUIDITY,SECTOR filter
    class CODE_LIST,NAME_MAP,SECTOR_MAP output
```

## 📝 总结

### 系统架构特点

1. **分层设计清晰**：从数据层到应用层，职责分离明确
2. **模块化程度高**：各功能模块独立，便于维护和扩展
3. **数据流管理完善**：多层缓存机制，提高系统效率
4. **策略实现准确**：严格按照理论算法实现，保证正确性

### 流程设计优势

1. **容错性强**：多层次异常处理，确保系统稳定
2. **执行效率高**：合理的计算顺序和缓存策略
3. **可扩展性好**：模块化设计便于新功能添加
4. **监控完整**：详细的日志和记录，便于问题排查

### 性能优化方向

1. **并行计算**：动量得分计算可以并行化
2. **数据预加载**：批量获取减少API调用
3. **智能缓存**：基于使用频率的缓存策略
4. **增量计算**：避免重复计算已处理的数据

这个架构设计为sector ETF轮动策略提供了坚实的技术基础，通过持续的优化和改进，可以进一步提升系统的性能和稳定性。