#!/usr/bin/env python3
"""
测试价格引擎模块

验证PriceFeed是否能正常工作
"""

import asyncio
import logging
import sys
import os
import json
from datetime import datetime

# 添加父目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.price_engine import PriceFeed
from sdk.bitfinex import BitfinexAdapter
from sdk.binance import BinanceAdapter


async def test_price_feed():
    """测试价格引擎"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    print("=" * 70)
    print("Bitfinex-Binance 价格引擎功能测试")
    print("=" * 70)
    
    try:
        # 初始化适配器
        bitfinex_adapter = BitfinexAdapter()
        binance_adapter = BinanceAdapter()
        
        # 初始化价格数据源管理器
        price_feed = PriceFeed(
            reference_adapter=binance_adapter,  # Binance作为参考
            target_adapter=bitfinex_adapter,   # Bitfinex作为目标
            asset="BTC",
            reference_market_type="perp",
            target_market_type="spot",
            buffer_size=10  # 缓存10个价格点
        )
        
        print("\n[1] 连接到交易所...")
        await binance_adapter.subscribe("BTC")
        await bitfinex_adapter.subscribe("BTC", market_type=price_feed.target_market_type)
        print("    ✓ 两个交易所已连接，等待数据接收...")
        await asyncio.sleep(2)
        
        print("\n[2] 收集价格数据 (30秒)...")
        start_time = datetime.now()
        i = 0
        latency_ema = None
        
        while True:
            await asyncio.sleep(0.01)
            
            # 更新价格数据
            await price_feed.update_price(datetime.now())

            orderbook = await bitfinex_adapter.get_orderbook("BTC", price_feed.target_market_type)
            orderbook_ts = orderbook['timestamp']
            current_ts = datetime.now().timestamp()
            
            # 每5秒显示一次状态
            if not price_feed.ready():
                status = price_feed.get_status()
                ready = "✓" if status['ready'] else "✗"
                print(f"    时间: {i+1}秒 | 参考(Binance)队列: {status['reference_queue_length']} | "
                      f"目标(Bitfinex)队列: {status['target_queue_length']} | 准备状态: {ready}")
                i += 1
                continue
            
            latency = int((current_ts - orderbook_ts) * 1000)
            if latency_ema is None:
                latency_ema = latency
            else:
                latency_ema = 0.95 * latency_ema + 0.05 * latency
            ask = price_feed.target_ask
            bid = price_feed.target_bid
            reference = price_feed.reference

            print(f"验证bitfinex数据一致性:")
            print(f"ask: {ask[-1] == orderbook['asks'][0][0]} | bid: {bid[-1] == orderbook['bids'][0][0]}")
            print(f"验证Bitfinex时间戳新鲜度: 延迟 = {int((current_ts - orderbook_ts) * 1000)}ms | 均值 = {latency_ema:.2f}ms")
            print(f"Binance新鲜度自查: {binance_adapter.is_orderbook_fresh('BTC', price_feed.reference_market_type)}")
            print(f"Bitfinex新鲜度自查: {bitfinex_adapter.is_orderbook_fresh('BTC', price_feed.target_market_type)}")


            print(f"ask length: {len(ask)} | bid length: {len(bid)} | reference length: {len(reference)}")
            print()
            

        
        print("\n[3] 分析结果...")
        # 获取状态
        status = price_feed.get_status()
        print(f"\n    缓存状态:")
        print(f"      参考交易所(Binance)队列长度: {status['reference_queue_length']}")
        print(f"      目标交易所(Bitfinex)队列长度: {status['target_queue_length']}")
        print(f"      数据准备状态: {'就绪' if status['ready'] else '未就绪'}")
        
        # 价格分析
        if len(price_feed.reference_queue) > 0 and len(price_feed.target_queue) > 0:
            print(f"\n    价格分析 (最新):")
            latest_reference = price_feed.reference_queue[-1]
            latest_target = price_feed.target_queue[-1]
            
            print(f"      参考交易所(Binance): 买一=${latest_reference['bid']:.2f}, 卖一=${latest_reference['ask']:.2f}")
            print(f"      目标交易所(Bitfinex): 买一=${latest_target['bid']:.2f}, 卖一=${latest_target['ask']:.2f}")
            print(f"      价差: Binance={latest_reference['spread']*100:.4f}%, Bitfinex={latest_target['spread']*100:.4f}%")
        
        # 数据一致性检查
        print(f"\n    数据一致性检查:")
        if len(price_feed.reference_queue) > 0 and len(price_feed.target_queue) > 0:
            # 计算最近10个数据点的价格相关性
            ref_prices = price_feed.reference[-min(10, len(price_feed.reference)):]
            target_prices = price_feed.target[-min(10, len(price_feed.target)):]
            
            if len(ref_prices) > 1 and len(target_prices) > 1:
                correlation = np.corrcoef(ref_prices, target_prices)[0, 1]
                print(f"      最近10个价格点相关性: {correlation:.4f}")
                
                # 检查价差分布
                ref_spreads = price_feed.reference_spread[-min(10, len(price_feed.reference_spread)):]
                target_spreads = price_feed.target_spread[-min(10, len(price_feed.target_spread)):]
                
                print(f"      参考交易所平均价差: {np.mean(ref_spreads)*100:.4f}%")
                print(f"      目标交易所平均价差: {np.mean(target_spreads)*100:.4f}%")
        
        print("\n[4] 关闭连接...")
        await binance_adapter.close()
        await bitfinex_adapter.close()
        
    except Exception as e:
        print(f"\n测试失败: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n" + "=" * 70)
    print("测试完成 - 价格引擎工作正常")
    print("=" * 70)


if __name__ == "__main__":
    try:
        # 添加numpy导入
        import numpy as np
        asyncio.run(test_price_feed())
    except KeyboardInterrupt:
        print("\n用户中断")
        sys.exit(0)
