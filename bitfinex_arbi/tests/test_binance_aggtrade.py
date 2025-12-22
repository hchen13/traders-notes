#!/usr/bin/env python3
"""
Binance AggTrade 数据验证脚本

根据文档验证 aggTrade 数据：
https://developers.binance.com/docs/zh-CN/derivatives/usds-margined-futures/websocket-market-streams/Aggregate-Trade-Streams

检查项：
- 归集成交ID (a) 是否连续
- 首尾交易ID (f, l) 是否有重叠或断层
- 数据推送频率
"""

import asyncio
import json
import time
from datetime import datetime
from collections import deque
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import websockets


async def test_aggtrade():
    """测试 aggTrade 数据"""
    symbol = "btcusdt"
    url = f"wss://fstream.binance.com/ws/{symbol}@aggTrade"
    
    print("=" * 70)
    print("Binance AggTrade 数据验证")
    print("=" * 70)
    print(f"\nSymbol: {symbol.upper()}")
    print(f"Stream: {symbol}@aggTrade")
    print(f"URL: {url}")
    print("\n连接中...")
    
    # 存储接收到的数据
    trades = deque(maxlen=1000)
    
    # 统计
    stats = {
        'total_count': 0,
        'agg_id_gaps': [],      # 归集ID断层
        'trade_id_overlaps': [],  # 首尾交易ID重叠
        'trade_id_gaps': [],      # 首尾交易ID断层
        'first_time': None,
        'last_time': None,
    }
    
    try:
        async with websockets.connect(url) as ws:
            print("✓ 已连接\n")
            print("开始收集数据 (30秒)...")
            print("-" * 70)
            print(f"{'时间':<12} {'AggID':<12} {'FirstID':<12} {'LastID':<12} {'价格':<12} {'数量':<10} {'方向'}")
            print("-" * 70)
            
            start_time = time.time()
            last_agg_id = None
            last_trade_id = None  # 上一条的 l (末次交易ID)
            
            while time.time() - start_time < 30:
                try:
                    msg = await asyncio.wait_for(ws.recv(), timeout=5)
                    data = json.loads(msg)
                    
                    # 解析字段
                    agg_id = data['a']       # 归集成交 ID
                    first_id = data['f']     # 被归集的首个交易ID
                    last_id = data['l']      # 被归集的末次交易ID
                    price = float(data['p']) # 成交价格
                    qty = float(data['q'])   # 成交量
                    trade_time = data['T']   # 成交时间
                    is_maker = data['m']     # 买方是否是做市方
                    
                    side = "SELL" if is_maker else "BUY"
                    
                    stats['total_count'] += 1
                    
                    if stats['first_time'] is None:
                        stats['first_time'] = trade_time
                    stats['last_time'] = trade_time
                    
                    # 检查归集ID是否连续
                    if last_agg_id is not None:
                        if agg_id != last_agg_id + 1:
                            gap = agg_id - last_agg_id - 1
                            stats['agg_id_gaps'].append({
                                'expected': last_agg_id + 1,
                                'got': agg_id,
                                'gap': gap
                            })
                            print(f"  ⚠️ 归集ID断层: 期望 {last_agg_id + 1}, 实际 {agg_id} (缺少 {gap} 条)")
                    
                    # 检查首尾交易ID
                    if last_trade_id is not None:
                        if first_id <= last_trade_id:
                            # 重叠
                            overlap = last_trade_id - first_id + 1
                            stats['trade_id_overlaps'].append({
                                'last_l': last_trade_id,
                                'current_f': first_id,
                                'overlap': overlap
                            })
                            print(f"  ⚠️ 交易ID重叠: 上条末ID={last_trade_id}, 本条首ID={first_id} (重叠 {overlap} 条)")
                        elif first_id > last_trade_id + 1:
                            # 断层
                            gap = first_id - last_trade_id - 1
                            stats['trade_id_gaps'].append({
                                'last_l': last_trade_id,
                                'current_f': first_id,
                                'gap': gap
                            })
                            print(f"  ⚠️ 交易ID断层: 上条末ID={last_trade_id}, 本条首ID={first_id} (缺少 {gap} 条)")
                    
                    # 打印前10条和后续每10条一条
                    if stats['total_count'] <= 10 or stats['total_count'] % 10 == 0:
                        time_str = datetime.fromtimestamp(trade_time / 1000).strftime('%H:%M:%S.%f')[:-3]
                        print(f"{time_str:<12} {agg_id:<12} {first_id:<12} {last_id:<12} ${price:<11.1f} {qty:<10.3f} {side}")
                    
                    # 更新状态
                    last_agg_id = agg_id
                    last_trade_id = last_id
                    
                    trades.append({
                        'agg_id': agg_id,
                        'first_id': first_id,
                        'last_id': last_id,
                        'price': price,
                        'qty': qty,
                        'time': trade_time,
                        'side': side
                    })
                    
                except asyncio.TimeoutError:
                    print("  (等待数据...)")
                    
    except Exception as e:
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()
    
    # 输出统计
    print("-" * 70)
    print("\n" + "=" * 70)
    print("统计结果")
    print("=" * 70)
    
    duration = (stats['last_time'] - stats['first_time']) / 1000 if stats['first_time'] and stats['last_time'] else 0
    
    print(f"\n总计收到: {stats['total_count']} 条 aggTrade")
    print(f"时间跨度: {duration:.1f} 秒")
    print(f"平均频率: {stats['total_count'] / duration:.1f} 条/秒" if duration > 0 else "")
    
    print(f"\n归集ID断层: {len(stats['agg_id_gaps'])} 次")
    if stats['agg_id_gaps']:
        for gap in stats['agg_id_gaps'][:5]:
            print(f"  - 期望 {gap['expected']}, 实际 {gap['got']} (缺少 {gap['gap']} 条)")
        if len(stats['agg_id_gaps']) > 5:
            print(f"  ... 还有 {len(stats['agg_id_gaps']) - 5} 次")
    
    print(f"\n交易ID重叠: {len(stats['trade_id_overlaps'])} 次")
    if stats['trade_id_overlaps']:
        for overlap in stats['trade_id_overlaps'][:5]:
            print(f"  - 上条末ID={overlap['last_l']}, 本条首ID={overlap['current_f']} (重叠 {overlap['overlap']} 条)")
        if len(stats['trade_id_overlaps']) > 5:
            print(f"  ... 还有 {len(stats['trade_id_overlaps']) - 5} 次")
    
    print(f"\n交易ID断层: {len(stats['trade_id_gaps'])} 次")
    if stats['trade_id_gaps']:
        for gap in stats['trade_id_gaps'][:5]:
            print(f"  - 上条末ID={gap['last_l']}, 本条首ID={gap['current_f']} (缺少 {gap['gap']} 条)")
        if len(stats['trade_id_gaps']) > 5:
            print(f"  ... 还有 {len(stats['trade_id_gaps']) - 5} 次")
    
    # 分析
    print("\n" + "=" * 70)
    print("分析")
    print("=" * 70)
    
    if len(stats['agg_id_gaps']) == 0 and len(stats['trade_id_overlaps']) == 0 and len(stats['trade_id_gaps']) == 0:
        print("\n✓ 数据完整，无断层或重叠")
    else:
        if stats['agg_id_gaps']:
            print("\n⚠️ 归集ID有断层，可能是网络问题导致丢包")
        if stats['trade_id_overlaps']:
            print("\n⚠️ 交易ID有重叠，这是异常情况，需要检查")
        if stats['trade_id_gaps']:
            print("\n✓ 交易ID有断层是正常的，因为归集交易会合并同价同向的交易")
    
    # 检查首尾ID范围
    if trades:
        print(f"\n交易ID范围分析 (最近 {len(trades)} 条):")
        id_ranges = [(t['last_id'] - t['first_id'] + 1) for t in trades]
        print(f"  每条归集的交易数: min={min(id_ranges)}, max={max(id_ranges)}, avg={sum(id_ranges)/len(id_ranges):.1f}")
    
    print("\n" + "=" * 70)


if __name__ == "__main__":
    try:
        asyncio.run(test_aggtrade())
    except KeyboardInterrupt:
        print("\n\n用户中断")

