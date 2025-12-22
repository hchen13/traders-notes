"""
测试Binance适配器
"""

import asyncio
import logging
import sys
import os

# 添加当前目录到Python路径
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)

from __init__ import BinanceAdapter


async def test_binance_adapter():
    """测试Binance适配器的基本功能"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    adapter = BinanceAdapter()
    
    try:
        print("测试开始...")
        
        # 1. 测试获取交易对信息
        print("\n1. 测试获取交易对信息...")
        await adapter.fetch_exchange_info()
        btc_info = adapter.get_symbol_info("BTCUSDT")
        print(f"BTCUSDT 信息: {btc_info}")
        
        # 2. 测试订阅
        print("\n2. 测试订阅BTC数据流...")
        await adapter.subscribe("BTC")
        
        # 等待数据接收
        print("等待数据接收...")
        await asyncio.sleep(10)
        
        # 3. 测试获取orderbook
        print("\n3. 测试获取orderbook数据...")
        orderbook = await adapter.get_orderbook("BTC")
        print(f"Orderbook: {len(orderbook['bids'])} bids, {len(orderbook['asks'])} asks")
        if orderbook['bids']:
            print(f"最高买价: {orderbook['bids'][0][0]}")
        if orderbook['asks']:
            print(f"最低卖价: {orderbook['asks'][0][0]}")
        
        # 4. 测试获取trades
        print("\n4. 测试获取trades数据...")
        trades = await adapter.get_trades("BTC", limit=5)  # 只获取最近5条
        print(f"Trades: {len(trades)} trades")
        if trades:
            print(f"最新交易: 价格={trades[-1]['price']}, 数量={trades[-1]['quantity']}")
        
        # 5. 测试获取最优价格
        print("\n5. 测试获取最优价格...")
        ask, bid = await adapter.get_best_prices("BTC")
        print(f"最优买价: {bid}, 最优卖价: {ask}, 价差: {ask - bid}")
        
        # 6. 测试推送统计
        print("\n6. 测试推送统计...")
        stats = adapter.get_push_stats()
        print(f"推送统计: {stats}")
        
        print("\n测试完成!")
        
    except Exception as e:
        print(f"测试失败: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await adapter.close()


if __name__ == "__main__":
    asyncio.run(test_binance_adapter())
