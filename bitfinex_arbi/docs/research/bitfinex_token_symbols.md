# Bitfinex代币符号规则

## 概述

说明Bitfinex上代币符号的命名规则，特别是USDT（USDt）相关符号。

---

## 代币符号类型

### 1. 现货交易对符号

**格式**: `t[基础货币][报价货币]`

**示例**:
- `tBTCUSD` - 比特币对美元
- `tETHUSD` - 以太坊对美元
- `tBTCUST` - 比特币对Tether USDt

**数据来源**: Bitfinex官方API文档

---

### 2. 保证金交易对符号

**格式**: `f[货币]`

**示例**:
- `fUSD` - 美元保证金
- `fBTC` - 比特币保证金

---

## USDT（USDt）相关符号

### UST vs USDt

**关键发现**: 在Bitfinex上，UST是USDt的映射符号

| 符号 | 名称 | 说明 |
|------|------|------|
| USDt | Tether USDt | Tether Limited发行的美元稳定币，与美元1:1挂钩 |
| UST | USDt映射 | UST在Bitfinex上映射为USDt，两者是同一个资产 |
| USD | 美元 | 法定货币 |

**重要说明**: tBTCUST和tBTCUSDt都代表比特币对Tether USDt的交易对，只是符号表示不同。

---

## 常见稳定币符号

| 符号 | 名称 | 说明 |
|------|------|------|
| USDt | Tether USDt | 与美元1:1挂钩的稳定币 |
| USDF | Falcon USD | 稳定币 |
| USDQ | Quantoz USD | 稳定币 |
| USDR | USDR | 稳定币 |
| USTBL | USTBL | 稳定币 |
| CNHT | Tether CNHt | 人民币稳定币 |
| MXNT | Tether MXNt | 墨西哥比索稳定币 |
| JPY | 日元 | 法定货币 |

---

## 符号命名规则总结

### 现货交易对
- **格式**: `t` + 基础货币 + 报价货币
- **示例**: `tBTCUSD`, `tETHUSD`, `tBTCUST`

### 保证金交易对
- **格式**: `f` + 货币
- **示例**: `fUSD`, `fBTC`

### 期货交易对
- **格式**: `t` + 基础货币 + `F0` + `:` + 报价货币 + `F0`
- **示例**: `tBTCF0:USTF0`, `tETHF0:USDtF0`

---

## API数据来源

### 货币映射API
- **端点**: `https://api-pub.bitfinex.com/v2/conf/pub:map:currency:sym`
- **用途**: 获取所有货币符号的映射关系
- **返回示例**: `[["UST", "USDt"], ["JPY", "JPY"], ...]`

### 交易对列表API
- **端点**: `https://api-pub.bitfinex.com/v2/conf/pub:list:pair:exchange`
- **用途**: 获取所有现货交易对列表
- **返回示例**: `["BTCUSD", "BTCUST", "ETHUSD", "ETHUST", ...]`

---

## 重要提示

### UST = USDt
- 两者代表同一个资产：Tether USDt
- 在API调用和显示时可以互换使用
- 都是与美元1:1挂钩的稳定币

### 稳定币风险
- USDt声称与美元挂钩，但仍存在脱锚风险
- 建议关注USDt的官方储备和合规情况

---

## 相关文档

- Bitfinex API文档: https://docs.bitfinex.com
- 交易对符号说明: https://docs.bitfinex.com/docs/introduction
- 数量和价格精度规则: [数量和价格精度规则](./bitfinex_precision_rules.md)

---

**版本**: 1.0  
**创建日期**: 2024年12月25日  
**数据来源**: Bitfinex官方API和文档

