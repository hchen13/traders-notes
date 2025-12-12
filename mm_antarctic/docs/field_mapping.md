# API 字段对照表

## 核心原则

采用 OKX 等主流中心化交易所的字段命名规范，确保开发者可以快速上手。

## Ticker 字段对照

| 功能 | 旧字段名 | 新字段名 | 说明 |
|------|----------|----------|------|
| 产品ID | `symbol` | `instId` | 交易对标识符 |
| 最新价 | `last_price` | `last` | 最新成交价 |
| 24h开盘价 | `open_price` | `open24h` | 24小时开盘价 |
| 24h最高价 | `high_24h` | `high24h` | 24小时最高价 |
| 24h最低价 | `low_24h` | `low24h` | 24小时最低价 |
| 成交量 | `volume_24h_base_currency` | `vol24h` | 基础货币成交量 |
| 成交量 | `volume_24h_base_currency` | `volCcy24h` | 基础货币成交量（OKX风格） |
| 成交额 | `volume_24h_usdt` | `volCcyQuote24h` | USDT成交额 |
| 涨跌幅 | `change_percent` | `chgPct24h` | 24小时涨跌幅 |
| 指数价格 | `index_price` | `idxPx` | 基础货币指数价格 |
| 标记价格 | `mark_price` | `markPx` | 合约标记价格 |
| 最优买价 | `bid_price` | `bidPx` | 最优买入价格 |
| 最优卖价 | `ask_price` | `askPx` | 最优卖出价格 |
| 持仓量 | `open_interest_contracts` | `openInt` | 持仓合约数量 |
| 持仓价值 | `open_interest_usdt` | `openIntVal` | USDT持仓价值 |
| 合约面值 | `contract_size` | `ctVal` | 合约面值 |
| 合约乘数 | - | `ctMult` | 合约乘数 |
| 时间戳 | `timestamp` | `ts` | Unix时间戳（秒） |
| 更新时间 | - | `updateMs` | 更新时间（毫秒） |

## Order Book 字段对照

| 功能 | 旧字段名 | 新字段名 | 说明 |
|------|----------|----------|------|
| 价格 | `price` | `px` | 委托价格 |
| 委托数量 | `amount_contracts` | `sz` | 委托数量（张） |
| 基础货币数量 | `amount_btc` | `szCcy` | 委托数量（基础货币） |
| USDT金额 | `amount_usdt` | `szQuote` | 委托数量（USDT） |
| 委托价值 | `total` | `notionalUsd` | 委托价值（USD） |
| 序列ID | `sequence_id` | `seqId` | 订单簿序列号 |
| 校验和 | - | `checksum` | 订单簿校验和 |

## Funding Rate 字段对照

| 功能 | 旧字段名 | 新字段名 | 说明 |
|------|----------|----------|------|
| 产品ID | `symbol` | `instId` | 交易对标识符 |
| 资金费率 | `rate` | `fundingRate` | 资金费率 |
| 下次结算时间 | `next_funding_time` | `nextFundingTime` | 下次资金费率时间 |
| 计费时间 | - | `fundingTime` | 资金费率计费时间 |

## 命名规范总结

### 简洁性
- 使用简洁的缩写：`px`(price), `sz`(size), `vol`(volume)
- 去除不必要的单位后缀：`high24h` vs `high_24h`

### 一致性
- 价格相关：`px` 结尾
- 数量相关：`sz` 结尾
- 时间相关：`ts`(秒), `updateMs`(毫秒)

### 可读性
- 保持字段含义清晰：`last`(最新价), `bidPx`(买价), `askPx`(卖价)
- 明确货币单位：`volCcy24h`(基础货币), `volCcyQuote24h`(计价货币)

## 迁移指南

### 推荐的迁移顺序

1. **优先级高**：核心价格字段
   ```python
   # 旧 → 新
   last_price → last
   bid_price → bidPx
   ask_price → askPx
   ```

2. **优先级中**：成交量相关字段
   ```python
   # 旧 → 新
   volume_24h_base_currency → volCcy24h
   volume_24h_usdt → volCcyQuote24h
   open_interest_contracts → openInt
   ```

3. **优先级低**：辅助字段
   ```python
   # 旧 → 新
   timestamp → ts
   index_price → idxPx
   mark_price → markPx
   ```

### 兼容性处理

```python
# 兼容新旧字段名的函数
def get_price(ticker):
    """获取价格，兼容新旧字段名"""
    return ticker.get('last') or ticker.get('last_price')

def get_volume(ticker):
    """获取成交量，兼容新旧字段名"""
    return ticker.get('vol24h') or ticker.get('volume_24h_base_currency')
```