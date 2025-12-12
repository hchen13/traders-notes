# Antarctic SDK 测试

## 公开数据接口测试

运行 `test_public_data.py` 来测试不需要登录的公开数据接口：

```bash
python tests/test_public_data.py
```

### 测试范围

- ✅ `get_orderbook()` - 订单簿深度数据（支持多种单位显示）
- ✅ `get_funding_rate()` - 资金费率信息
- ✅ `get_ticker()` - 市场行情摘要
- ✅ 多交易对切换功能

### 技术特性

- **API优先**: 直接调用后端API，速度快且稳定
- **混合策略**: API失败时自动回退到DOM解析
- **单位转换**: 完整的合约交易数据单位转换
- **无浏览器模式**: 支持 `skip_login=True` 进行纯API调用

### 数据单位说明

订单簿数据支持多种单位显示：
- `amount_contracts`: 原始合约张数（API返回）
- `amount_btc`: 等值基础币数量（合约张数 × 面值）
- `amount_usdt`: USDT金额（与页面显示一致）
- `total`: 总额（USDT）