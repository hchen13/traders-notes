# Binance SDK

一个极简的Binance永续合约SDK，专注于orderbook和trades数据的订阅、缓存和获取。

## 功能特性

- 通过WebSocket实时订阅orderbook深度数据和trades聚合交易数据
- 本地缓存orderbook和trades数据，支持时间窗口内的历史数据查询
- 通过REST API获取交易对信息和精度规则
- 推送间隔统计功能
- 简洁的API设计，与Bitfinex SDK保持一致的使用体验

## 安装依赖

```bash
pip install websockets aiohttp
```

## 基本使用

```python
import asyncio
from binance import BinanceAdapter

async def main():
    # 创建适配器实例
    adapter = BinanceAdapter()
    
    try:
        # 订阅BTC永续合约数据
        await adapter.subscribe("BTC")
        
        # 等待数据接收
        await asyncio.sleep(5)
        
        # 获取orderbook数据
        orderbook = await adapter.get_orderbook("BTC")
        print(f"Bids: {orderbook['bids']}")
        print(f"Asks: {orderbook['asks']}")
        
        # 获取最近的trades
        trades = await adapter.get_trades("BTC", limit=5)
        print(f"Recent trades: {trades}")
        
        # 获取最优买卖价格
        ask, bid = await adapter.get_best_prices("BTC")
        print(f"Best ask: {ask}, best bid: {bid}")
        
        # 获取交易对信息
        symbol_info = adapter.get_symbol_info("BTCUSDT")
        print(f"Price precision: {symbol_info['price_precision']}")
        
    finally:
        # 关闭连接
        await adapter.close()

asyncio.run(main())
```

## API 参考

### 类: BinanceAdapter

#### 初始化参数

- `trades_window` (float, 默认60.0): trades缓存时间窗口(秒)，保留最近n秒内的所有trades

#### 主要方法

##### `async connect(max_retries=3)`
建立WebSocket连接。

##### `async subscribe(symbol: str, market_type="perp")`
订阅指定交易对的orderbook和trades数据。
- `symbol`: 资产名称，如 'BTC'
- `market_type`: 'perp' (永续合约) 或 'spot' (现货)

##### `async fetch_exchange_info()`
通过REST API获取交易规则和交易对信息并缓存。

##### `def get_symbol_info(symbol: str)`
从缓存中获取特定交易对的精度信息（同步方法）。

##### `async get_orderbook(asset: str, market_type="perp")`
获取缓存的orderbook数据。

##### `async get_trades(asset: str, limit=None, market_type="perp")`
获取时间窗口内的trades数据，可限制返回数量。

##### `async get_best_prices(asset: str, market_type="perp")`
获取最优买卖价，返回(ask_price, bid_price)元组。

##### `def is_orderbook_fresh(asset: str, market_type="perp")`
检查orderbook缓存是否新鲜。

##### `def get_push_stats()`
获取推送统计信息，包括平均间隔、最短间隔、最长间隔等。

##### `def reset_push_stats()`
重置推送统计。

##### `async close()`
关闭WebSocket连接，清理资源。

## 数据格式

### Orderbook数据

```python
{
    'bids': [[price, quantity], ...],  # 买方深度，按价格降序
    'asks': [[price, quantity], ...],  # 卖方深度，按价格升序
    'timestamp': 1234567890.123      # 时间戳(秒)
}
```

### Trades数据

```python
{
    'id': 123456,           # 归集成交ID
    'timestamp': 1234567890, # 成交时间(毫秒)
    'price': 50000.0,        # 成交价格
    'quantity': 0.1,         # 成交量
    'side': 'buy'           # 交易方向，'buy'或'sell'
}
```

## 与Bitfinex SDK的差异

1. **订阅方式**: Binance通过发送JSON消息进行订阅，而Bitfinex是在连接时指定订阅
2. **数据格式**: Binance返回的数据格式与Bitfinex不同
3. **交易对命名**: Binance使用大写字母(如BTCUSDT)，而Bitfinex使用前缀(tBTCF0:USTF0)
4. **REST API**: Binance SDK额外实现了通过REST API获取交易对信息的功能

## 测试

运行测试脚本：

```bash
python test_binance.py
```

## 注意事项

1. Binance WebSocket连接需要定期处理ping/pong消息以保持连接
2. 每个连接最多可以订阅1024个数据流
3. WebSocket服务器每秒最多接受10个订阅消息
4. 交易对symbol在WebSocket中使用小写，但在REST API中使用大写
