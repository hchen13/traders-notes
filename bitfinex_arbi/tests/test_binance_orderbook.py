#!/usr/bin/env python3
"""
Binance Orderbook 测试脚本

测试增量深度流的正确维护
参考: https://developers.binance.com/docs/zh-CN/derivatives/usds-margined-futures/websocket-market-streams/How-to-manage-a-local-order-book-correctly
"""

import asyncio
import logging
import sys
import os
import time
from datetime import datetime

# 添加父目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sdk.binance import BinanceAdapter


async def test_orderbook():
    """测试orderbook增量更新"""
    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    logger = logging.getLogger(__name__)
    
    adapter = BinanceAdapter()
    symbol = "BTCUSDT"
    
    print("=" * 60)
    print("Binance Orderbook 增量深度测试")
    print("=" * 60)
    
    try:
        # 订阅
        print(f"\n[1] 订阅 {symbol}...")
        await adapter.subscribe("BTC")
        print(f"    ✓ 订阅成功")
        print(f"    订阅频道: @depth@100ms, @aggTrade")
        
        # 等待初始化
        print(f"\n[2] 等待orderbook初始化...")
        await asyncio.sleep(3)
        
        # 检查缓存状态
        if symbol in adapter.cache:
            orderbook = adapter.cache[symbol].get('orderbook')
            if orderbook:
                print(f"    ✓ Orderbook已初始化")
                print(f"    买档数量: {len(orderbook.get('bids', []))}")
                print(f"    卖档数量: {len(orderbook.get('asks', []))}")
            else:
                print(f"    ✗ Orderbook为空")
                return
        else:
            print(f"    ✗ 缓存中没有{symbol}")
            return
        
        # 检查深度状态
        if symbol in adapter._depth_state:
            state = adapter._depth_state[symbol]
            print(f"\n[3] 深度状态:")
            print(f"    初始化完成: {state['initialized']}")
            print(f"    快照已接收: {state['snapshot_received']}")
            print(f"    最后更新ID: {state['last_update_id']}")
        
        # 实时监控
        print(f"\n[4] 开始实时监控 (30秒)...")
        print("-" * 60)
        print(f"{'时间':<12} {'Best Bid':<15} {'Best Ask':<15} {'Spread':<12} {'更新频率'}")
        print("-" * 60)
        
        last_bid = None
        last_ask = None
        update_count = 0
        start_time = time.time()
        last_log_time = start_time
        
        for _ in range(300):  # 30秒，每100ms检查一次
            await asyncio.sleep(0.1)
            
            orderbook = adapter.cache[symbol].get('orderbook')
            if not orderbook:
                continue
            
            bids = orderbook.get('bids', [])
            asks = orderbook.get('asks', [])
            
            if not bids or not asks:
                continue
            
            best_bid = bids[0][0]
            best_ask = asks[0][0]
            
            # 检测变化
            if best_bid != last_bid or best_ask != last_ask:
                update_count += 1
                last_bid = best_bid
                last_ask = best_ask
            
            # 每秒打印一次状态
            current_time = time.time()
            if current_time - last_log_time >= 1.0:
                spread = best_ask - best_bid
                elapsed = current_time - start_time
                freq = update_count / elapsed if elapsed > 0 else 0
                
                time_str = datetime.now().strftime('%H:%M:%S')
                print(f"{time_str:<12} ${best_bid:<14.2f} ${best_ask:<14.2f} ${spread:<11.2f} {freq:.1f}/s")
                
                last_log_time = current_time
        
        print("-" * 60)
        
        # 统计
        print(f"\n[5] 统计:")
        total_time = time.time() - start_time
        stats = adapter.get_push_stats()
        
        print(f"    运行时间: {total_time:.1f}秒")
        print(f"    检测到价格变化次数: {update_count}")
        print(f"    Orderbook推送频率: {1/stats['orderbook_avg_interval']:.1f}Hz" if stats['orderbook_avg_interval'] > 0 else "    Orderbook推送频率: N/A")
        print(f"    Trades推送频率: {1/stats['trades_avg_interval']:.2f}Hz" if stats['trades_avg_interval'] > 0 else "    Trades推送频率: N/A")
        
        # 最终orderbook状态
        print(f"\n[6] 最终Orderbook状态:")
        orderbook = adapter.cache[symbol].get('orderbook')
        bids = orderbook.get('bids', [])[:5]
        asks = orderbook.get('asks', [])[:5]
        
        print(f"\n    {'ASK (卖)':<20} | {'BID (买)':<20}")
        print(f"    {'-'*20} | {'-'*20}")
        
        for i in range(5):
            ask_str = f"${asks[i][0]:.2f} x {asks[i][1]:.4f}" if i < len(asks) else ""
            bid_str = f"${bids[i][0]:.2f} x {bids[i][1]:.4f}" if i < len(bids) else ""
            print(f"    {ask_str:<20} | {bid_str:<20}")
        
        print("\n" + "=" * 60)
        print("测试完成 ✓")
        print("=" * 60)
        
    except KeyboardInterrupt:
        print("\n\n用户中断")
    except Exception as e:
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await adapter.close()


if __name__ == "__main__":
    try:
        asyncio.run(test_orderbook())
    except KeyboardInterrupt:
        print("\n退出")

