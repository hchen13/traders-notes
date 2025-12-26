"""
Bitfinex适配器测试模块
"""

import asyncio
import logging


async def test():
    """测试适配器"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    adapter = BitfinexAdapter()

    try:
        await adapter.subscribe("BTC")

        # 等待数据接收
        await asyncio.sleep(5)

        # 获取orderbook
        orderbook = await adapter.get_orderbook("BTC")
        print(f"Orderbook: {len(orderbook['bids'])} bids, {len(orderbook['asks'])} asks")

        # 获取trades
        trades = await adapter.get_trades("BTC")
        print(f"Trades: {len(trades)} trades")

        # 获取最优价格
        ask, bid = await adapter.get_best_prices("BTC")
        print(f"Best: Ask={ask}, Bid={bid}, Spread={ask-bid}")

    except Exception as e:
        print(f"测试失败: {e}")
    finally:
        await adapter.close()


if __name__ == "__main__":
    from . import BitfinexAdapter
    asyncio.run(test())

