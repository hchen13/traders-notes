# Antarctic Exchange SDK API 参考文档

## 概述

Antarctic Exchange SDK 是一个基于 Python 的交易所接口，提供对 Antarctic Exchange 的程序化访问。SDK 采用主流中心化交易所（如 OKX）的字段命名规范，确保开发者可以轻松上手。

## 快速开始

```python
from mm_antarctic.sdk import Antarctic

# 创建客户端实例
ax = Antarctic()

# 连接（可跳过登录）
ax.connect(skip_login=True)

# 获取行情数据
ticker = ax.get_ticker("BTCUSDT")
print(f"BTC最新价: {ticker['last']} USDT")
```

## API 字段规范

### 命名规范

- **产品ID**: 采用 OKX 风格，如 `BTC-USDT-SWAP`
- **价格字段**: 简洁驼峰命名，如 `last`、`bidPx`、`askPx`
- **数量字段**: 明确单位，如 `vol24h`（24小时成交量）、`volCcyQuote24h`（24小时成交额）
- **时间字段**: Unix 时间戳，秒级为 `ts`，毫秒级为 `updateMs`

## 主要接口

### 1. 行情数据 (Ticker)

#### 方法：`get_ticker(symbol: str) -> dict`

获取单个交易对的实时行情数据。

**返回字段：**

| 字段 | 类型 | 描述 | 示例 |
|------|------|------|------|
| `instId` | str | 产品ID | `BTCUSDT` |
| `last` | float | 最新成交价 | `91531.75` |
| `open24h` | float | 24小时开盘价 | `89827.59` |
| `high24h` | float | 24小时最高价 | `93526.09` |
| `low24h` | float | 24小时最低价 | `89279.36` |
| `vol24h` | float | 24小时成交量（基础货币） | `1016.4774` |
| `volCcy24h` | float | 24小时成交量（基础货币） | `1016.4774` |
| `volCcyQuote24h` | float | 24小时成交额（USDT） | `93340055.0` |
| `change24h` | float | 24小时涨跌额 | `0.0189` |
| `chgPct24h` | float | 24小时涨跌幅（%） | `1.89` |
| `idxPx` | float | 指数价格 | `91522.20` |
| `markPx` | float | 标记价格 | `91523.57` |
| `bidPx` | float | 最优买价 | `91531.86` |
| `askPx` | float | 最优卖价 | `91535.30` |
| `openInt` | int | 持仓量（张） | `15935307` |
| `openIntVal` | float | 持仓量（USDT） | `145857383.0` |
| `ctVal` | float | 合约面值 | `0.0001` |
| `ctMult` | float | 合约乘数 | `0.0001` |
| `ts` | int | 数据时间戳（秒） | `1765553150` |
| `updateMs` | int | 数据更新时间（毫秒） | `1765553150000` |

**使用示例：**

```python
ticker = ax.get_ticker("BTCUSDT")

print(f"产品: {ticker['instId']}")
print(f"最新价: {ticker['last']} USDT")
print(f"24h涨跌: {ticker['chgPct24h']:.2f}%")
print(f"成交量: {ticker['vol24h']:.4f} BTC")
print(f"成交额: {ticker['volCcyQuote24h']:,.0f} USDT")
print(f"持仓量: {ticker['openInt']:,} 张")
```

### 2. 订单簿数据 (Order Book)

#### 方法：`get_orderbook(symbol: str, depth: int = 300) -> dict`

获取订单簿深度数据。

**返回字段：**

| 字段 | 类型 | 描述 |
|------|------|------|
| `instId` | str | 产品ID |
| `ts` | int | 数据时间戳（秒） |
| `asks` | list | 卖方深度 |
| `bids` | list | 买方深度 |
| `seqId` | str/int | 序列ID |
| `checksum` | str/int | 校验和 |

**深度档位字段（asks/bids）：**

| 字段 | 类型 | 描述 | 示例 |
|------|------|------|------|
| `px` | float | 价格 | `91535.30` |
| `sz` | int | 委托数量（张） | `1000` |
| `szCcy` | float | 委托数量（基础货币） | `0.1` |
| `szQuote` | float | 委托数量（USDT） | `9153.53` |
| `notionalUsd` | float | 委托价值（USDT） | `9153.53` |

**使用示例：**

```python
orderbook = ax.get_orderbook("BTCUSDT", depth=5)

print(f"最优买价: {orderbook['bids'][0]['px']}")
print(f"最优卖价: {orderbook['asks'][0]['px']}")

# 买盘深度
for bid in orderbook['bids'][:3]:
    print(f"买价: {bid['px']}, 数量: {bid['sz']} 张 ({bid['szCcy']:.4f} BTC)")
```

### 3. 资金费率 (Funding Rate)

#### 方法：`get_funding_rate(symbol: str) -> dict`

获取永续合约资金费率信息。

**返回字段：**

| 字段 | 类型 | 描述 | 示例 |
|------|------|------|------|
| `instId` | str | 产品ID | `BTCUSDT` |
| `fundingRate` | float | 资金费率 | `0.000211` |
| `nextFundingTime` | int | 下次资金费率时间（秒） | `1765555200` |
| `fundingTime` | int | 资金费率计费时间（秒） | `1765555200` |
| `countdown` | int | 距离下次结算倒计时（秒） | `2048` |

**使用示例：**

```python
funding = ax.get_funding_rate("BTCUSDT")

print(f"资金费率: {funding['fundingRate'] * 100:.4f}%")
print(f"距离下次结算: {funding['countdown']} 秒")
```

## 数据单位说明

### 基础货币与计价货币

- **基础货币**: 交易对的前半部分，如 BTC-USDT 中的 BTC
- **计价货币**: 交易对的后半部分，如 BTC-USDT 中的 USDT

### 合约交易相关

- **合约张数**: 永续合约的最小交易单位
- **合约面值**: 每张合约代表的基础货币数量
  - BTCUSDT: `0.0001 BTC/张`
  - ETHUSDT: `0.001 ETH/张`
  - SOLUSDT: `0.01 SOL/张`

### 成交量与成交额

- **成交量 (vol24h)**: 以基础货币为单位的24小时交易数量
- **成交额 (volCcyQuote24h)**: 以计价货币（USDT）为单位的24小时交易金额
- **计算公式**: `成交额 = 成交量 × 最新价格`

### 持仓量

- **持仓量 (openInt)**: 以合约张数为单位的持仓数量
- **持仓价值 (openIntVal)**: 以USDT为单位的持仓价值
- **计算公式**: `持仓价值 = 持仓张数 × 合约面值 × 标记价格`

## 错误处理

### 常见错误码

| 错误类型 | 描述 | 处理方式 |
|----------|------|----------|
| `requests.RequestException` | 网络连接错误 | 检查网络连接，重试请求 |
| `Exception` | API返回错误 | 检查错误信息，确认参数正确 |
| `KeyError` | 字段不存在 | 检查API版本，确认字段名称 |

**错误处理示例：**

```python
try:
    ticker = ax.get_ticker("BTCUSDT")
    print(ticker['last'])
except requests.RequestException as e:
    print(f"网络错误: {e}")
except KeyError as e:
    print(f"字段不存在: {e}")
except Exception as e:
    print(f"其他错误: {e}")
```

## 最佳实践

### 1. 连接管理

```python
# 使用上下文管理器确保连接正确关闭
with Antarctic() as ax:
    ax.connect(skip_login=True)
    ticker = ax.get_ticker("BTCUSDT")
```

### 2. 数据缓存

```python
import time

# 缓存行情数据，避免频繁请求
last_update = 0
cached_ticker = None

def get_cached_ticker(symbol, ttl=1):
    global last_update, cached_ticker

    now = time.time()
    if now - last_update > ttl:
        cached_ticker = ax.get_ticker(symbol)
        last_update = now

    return cached_ticker
```

### 3. 数据验证

```python
def validate_ticker(ticker):
    """验证行情数据的完整性"""
    required_fields = ['instId', 'last', 'vol24h', 'ts']

    for field in required_fields:
        if field not in ticker:
            raise ValueError(f"缺少必需字段: {field}")

    if ticker['last'] <= 0:
        raise ValueError("价格数据异常")

    return True
```

## 兼容性说明

### 字段映射

为了兼容不同的使用场景，SDK支持以下字段映射：

| 旧字段名 | 新字段名 | 说明 |
|----------|----------|------|
| `symbol` | `instId` | 产品ID |
| `last_price` | `last` | 最新价 |
| `volume_24h_base_currency` | `volCcy24h` | 24小时成交量 |
| `volume_24h_usdt` | `volCcyQuote24h` | 24小时成交额 |
| `open_interest_contracts` | `openInt` | 持仓量（张） |
| `open_interest_usdt` | `openIntVal` | 持仓量（USDT） |

### 版本升级

从旧版本升级时，建议：

1. 逐步替换旧字段名为新字段名
2. 使用字段映射确保兼容性
3. 更新错误处理逻辑

## 技术支持

- **文档更新**: 随SDK版本同步更新
- **字段变更**: 遵循主流交易所命名规范
- **问题反馈**: 提交issue或联系开发团队