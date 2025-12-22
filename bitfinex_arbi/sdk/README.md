# Bitfinex SDK

专为统计套利策略设计的高性能Bitfinex WebSocket数据订阅SDK

## 项目概述

Bitfinex SDK是一个轻量级、高性能的Python库，专门设计用于获取Bitfinex交易所的实时市场数据。它提供了简洁易用的接口来订阅orderbook和trades数据，并内置了智能缓存和自动重连机制，特别适合高频交易和统计套利策略的需求。

## 核心特性

### 🚀 高性能数据获取
- **实时WebSocket连接**: 基于asyncio的高性能异步架构
- **智能缓存机制**: 自动管理orderbook和trades数据的缓存
- **内存优化**: 高效的数据结构，避免内存泄漏

### 📊 完整的市场数据
- **Orderbook数据**: 实时买卖盘数据，支持自定义深度
- **Trades数据**: 实时成交数据，支持时间窗口查询
- **多交易对支持**: 同时订阅多个交易对的数据

### 🔧 开发者友好
- **简洁API**: 优雅的接口设计，几行代码即可开始使用
- **错误处理**: 完善的异常处理和错误恢复机制
- **类型提示**: 完整的类型注解，提供更好的IDE支持

### 🛡️ 稳定可靠
- **自动重连**: 网络中断时自动重连并恢复订阅
- **心跳检测**: 持续监控连接状态
- **数据验证**: 确保数据的完整性和一致性

## 安装要求

```bash
# Python版本要求
Python >= 3.8

# 安装依赖
pip install -r requirements.txt
```

## 快速开始

### 基础使用

```python
import asyncio
from bitfinex import BitfinexSDK

async def main():
    # 创建SDK实例
    sdk = BitfinexSDK(orderbook_length=25, trades_window=60)

    try:
        # 连接到Bitfinex
        await sdk.connect()

        # 订阅BTCUSDT的orderbook和trades数据
        await sdk.watch('BTCUSDT')

        # 等待数据加载
        await asyncio.sleep(2)

        # 获取orderbook数据
        orderbook = sdk.get_orderbook('BTCUSDT')
        print(f"最优买价: {orderbook['bids'][0]}")
        print(f"最优卖价: {orderbook['asks'][0]}")

        # 获取最新交易
        trades = sdk.get_trades('BTCUSDT', limit=5)
        print(f"最新5笔交易: {trades}")

    finally:
        await sdk.disconnect()

asyncio.run(main())
```

### 上下文管理器

```python
async def main():
    # 使用上下文管理器自动管理连接
    async with BitfinexSDK() as sdk:
        await sdk.watch('BTCUSDT')
        await asyncio.sleep(1)

        # 获取数据
        latest_price = sdk.get_latest_price('BTCUSDT')
        print(f"最新价格: {latest_price}")

    # 自动断开连接
```

### 多交易对订阅

```python
async def main():
    sdk = BitfinexSDK()

    async with sdk:
        # 订阅多个交易对
        symbols = ['BTCUSDT', 'ETHUSDT', 'ETHBTC']
        for symbol in symbols:
            await sdk.watch(symbol)

        await asyncio.sleep(2)

        # 监控所有交易对
        for symbol in symbols:
            best_bid = sdk.get_best_bid(symbol)
            best_ask = sdk.get_best_ask(symbol)
            print(f"{symbol}: 买价 {best_bid}, 卖价 {best_ask}")
```

## API参考

### BitfinexSDK类

#### 初始化

```python
BitfinexSDK(orderbook_length: int = 25, trades_window: int = 60)
```

**参数:**
- `orderbook_length`: orderbook缓存的最大深度 (默认25)
- `trades_window`: trades缓存的时间窗口，秒 (默认60)

#### 核心方法

##### 连接管理
```python
async def connect() -> None
async def disconnect() -> None
```

##### 数据订阅
```python
async def watch(symbol: str) -> None
async def watch_orderbook(symbol: str, precision: str = 'P0', length: str = None) -> None
async def watch_trades(symbol: str) -> None
```

##### 数据获取
```python
def get_orderbook(symbol: str) -> Dict[str, List[Tuple[float, float]]]
def get_bids(symbol: str, length: int = None) -> List[Tuple[float, float]]
def get_asks(symbol: str, length: int = None) -> List[Tuple[float, float]]
def get_trades(symbol: str, limit: int = None) -> List[Dict[str, Any]]
def get_recent_trades(symbol: str, seconds: int = None) -> List[Dict[str, Any]]
```

##### 价格查询
```python
def get_best_bid(symbol: str) -> Optional[Tuple[float, float]]
def get_best_ask(symbol: str) -> Optional[Tuple[float, float]]
def get_spread(symbol: str) -> Optional[float]
def get_mid_price(symbol: str) -> Optional[float]
def get_latest_price(symbol: str) -> Optional[float]
```

##### 状态查询
```python
def is_ready(symbol: str) -> bool
def get_watch_list() -> List[str]
def get_statistics() -> Dict[str, Any]
```

## 数据格式

### Orderbook数据

```python
orderbook = {
    'bids': [(price, size), ...],  # 买单，按价格降序
    'asks': [(price, size), ...],  # 卖单，按价格升序
    'timestamp': datetime
}
```

### Trades数据

```python
trade = {
    'id': int,                    # 交易ID
    'timestamp': str,             # ISO格式时间戳
    'price': float,               # 价格
    'size': float,                # 数量
    'side': str                   # 'BUY' or 'SELL'
}
```

## 高级功能

### 回调函数

```python
async def on_orderbook_update(data):
    print(f"Orderbook更新: {data}")

async def on_trades_update(data):
    print(f"Trades更新: {data}")

async def on_error(error_code, error_msg):
    print(f"错误: {error_code} - {error_msg}")

# 添加回调
sdk.add_orderbook_callback(on_orderbook_update)
sdk.add_trades_callback(on_trades_update)
sdk.add_error_callback(on_error)
```

### 性能监控

```python
# 获取SDK统计信息
stats = sdk.get_statistics()
print(f"连接状态: {stats['connected']}")
print(f"订阅列表: {stats['watch_list']}")
print(f"Orderbook统计: {stats['orderbook_stats']}")
print(f"Trades统计: {stats['trades_stats']}")
```

## 项目结构

```
bitfinex_sdk/
├── __init__.py              # SDK主入口
├── websocket_client.py      # WebSocket连接管理
├── orderbook_manager.py     # Orderbook数据管理
├── trades_manager.py        # Trades数据管理
├── message_handler.py       # 消息处理器
├── data_types.py           # 数据类型定义
├── exceptions.py           # 自定义异常
├── utils.py                # 工具函数
├── example.py              # 使用示例
└── README.md               # 说明文档
```

## 测试

运行测试脚本:

```bash
cd sdk
python test_sdk.py
```

测试包括:
- 基本功能测试
- 多symbol订阅测试
- 上下文管理器测试
- 错误处理测试

## 性能指标

- **连接延迟**: < 100ms (正常网络环境下)
- **数据延迟**: < 10ms (消息处理延迟)
- **内存使用**: < 50MB (正常负载下)
- **并发连接**: 支持最多25个频道/连接
- **重连时间**: < 5秒 (网络故障后)

## 注意事项

1. **网络要求**: 需要稳定的网络连接到Bitfinex API
2. **速率限制**: 遵循Bitfinex的API速率限制 (20连接/分钟)
3. **内存管理**: 长时间运行时注意监控内存使用
4. **错误处理**: 建议在关键操作中添加适当的错误处理

## 故障排除

### 常见问题

1. **连接失败**
   - 检查网络连接
   - 确认防火墙设置
   - 验证Bitfinex API服务状态

2. **数据缺失**
   - 检查交易对符号是否正确
   - 确认订阅已成功建立
   - 验证数据准备状态

3. **性能问题**
   - 减少订阅的交易对数量
   - 调整缓存参数
   - 监控系统资源使用

## 许可证

MIT License

## 贡献

欢迎提交Issue和Pull Request来改进这个SDK。

## 更新日志

### v1.0.0
- 初始版本发布
- 支持orderbook和trades数据订阅
- 实现自动重连机制
- 提供完整的测试套件