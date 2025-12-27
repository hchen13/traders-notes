"""
Binance Orderbook调试脚本

用于监控和调试orderbook维护逻辑，检测bids变空等异常情况。
"""

import asyncio
import json
import logging
import time
from datetime import datetime
from collections import defaultdict
from logger_config import setup_logging
from sdk.bitfinex import BitfinexAdapter
import websockets

# 设置日志
logger = setup_logging()

channel_map = {}


async def main():
    """主函数"""
    asset = "BTC"
    
    logger.info("=" * 60)
    logger.info("Bitfinex Orderbook调试工具")
    logger.info("=" * 60)
    
    # 创建适配器
    adapter = BitfinexAdapter()
    
    try:
        # 订阅数据
        logger.info(f"订阅 {asset} 数据流...")
        await adapter.subscribe(asset, market_type="spot")
        
        # 等待初始数据
        logger.info(f"等待{adapter.get_symbol(asset, 'spot')}初始数据同步...")
        await asyncio.sleep(3)
        
        while True:
            await asyncio.sleep(1)
            is_fresh = adapter.is_orderbook_fresh(asset, 'spot')
            if not is_fresh:
                logger.warning(f"{adapter.get_symbol(asset, 'spot')} orderbook数据可能过时")
        
    except KeyboardInterrupt:
        logger.info("\n用户中断")
    except Exception as e:
        logger.error(f"运行错误: {e}", exc_info=True)
    finally:
        await adapter.close()
        logger.info("连接已关闭")


async def alt():
    url = "wss://api-pub.bitfinex.com/ws/2"
    async with websockets.connect(url, ping_interval=20, ping_timeout=10, close_timeout=1, max_size=2**20, compression=None) as ws:
        await ws.send(json.dumps({
            "event": "subscribe",
            "channel": "book",
            "symbol": "tBTCUST",
            "prec": "P0",
            "freq": "F0",
            "len": 25
        }))

        # 用于记录interval的列表
        intervals = []
        # 用于接收消息和统计interval的标志
        stop_event = asyncio.Event()

        async def receive_messages():
            """接收WebSocket消息并记录interval"""
            nonlocal intervals
            last_received_time = None
            while not stop_event.is_set():
                try:
                    message = await ws.recv()
                    data = json.loads(message)
                    if isinstance(data, dict) and data.get('event') == 'subscribed':
                        chan_id = data.get('chanId')
                        chan_name = data.get('channel')
                        symbol = data.get('symbol')
                        if chan_id and symbol:
                            logger.info(f"订阅确认: 频道{chan_name} ({chan_id}) -> {symbol}")
                            channel_map[chan_id] = (symbol, chan_name)
                            continue
                    if isinstance(data, list) and len(data) > 1:
                        chan_id = data[0]
                        channel_info = channel_map.get(chan_id)
                        if not channel_info:
                            continue
                        symbol, chan_name = channel_info
                        if chan_name == 'book':
                            if last_received_time is None:
                                last_received_time = time.time()
                                continue
                            interval = time.time() - last_received_time
                            intervals.append(interval)
                            if interval > 1:
                                logger.warning(f"{chan_name} interval too long: {interval * 1000:.0f}ms")
                            last_received_time = time.time()
                except Exception as e:
                    logger.error(f"接收消息错误: {e}")
                    break

        async def report_stats():
            """每5秒输出平均interval"""
            nonlocal intervals
            while not stop_event.is_set():
                await asyncio.sleep(5)
                if intervals:
                    avg_interval = sum(intervals) / len(intervals) * 1000  # 转换为毫秒
                    logger.info(f"平均interval: {avg_interval:.2f}ms (基于 {len(intervals)} 条记录)")
                    intervals = []  # 重置统计
                else:
                    logger.info("当前周期内无数据")

        # 并发运行两个任务
        try:
            await asyncio.gather(
                receive_messages(),
                report_stats()
            )
        except asyncio.CancelledError:
            stop_event.set()
            logger.info("任务已取消")


if __name__ == "__main__":
    try:
        # asyncio.run(main())
        asyncio.run(alt())
    except KeyboardInterrupt:
        print("\n程序已中断")

