import asyncio
from argparse import ArgumentParser
from datetime import timezone, timedelta, datetime
import logging
from pprint import pprint
import numpy as np
# 先设置日志配置，确保在导入SDK之前
tz_cn = timezone(timedelta(hours=8))

# 导入自定义日志配置
from logger_config import setup_logging

# 设置彩色日志
logger = setup_logging()

from sdk.binance import BinanceAdapter
from sdk.bitfinex import BitfinexAdapter
from engine.price_engine import PriceFeed
from engine.strategy_engine import StrategyEngine
from ui import prepare_log_capture

async def main():
    """主函数"""
    logger = logging.getLogger(__name__)
    
    # 设置策略配置
    strategy_config = {
        'strategy_name': 'Binance-Bitfinex价差回归套利策略',
        'reference_market': '永续合约 (USDT)',
        'target_market': '现货交易 (USDt)',
        'lookback_length': lookback_length,
        'signal_length': signal_length,
        'mult': mult,
        'mult_close': mult_close,
        'max_spread_percent': max_spread_percent,
        'interval': interval
    }
    
    # 初始化适配器
    logger.info("初始化交易所适配器...")
    binance = BinanceAdapter()
    bitfinex = BitfinexAdapter()
            
    # 初始化价格数据源
    logger.info("初始化价格数据源...")
    feed = PriceFeed(
        reference_adapter=binance,
        target_adapter=bitfinex,
        asset=asset,
        reference_market_type="perp",
        target_market_type="spot",
        buffer_size=lookback_length
    )
            

    # 新增的成交量检测参数
    volume_spike_multiplier = 1.3
    large_order_threshold = .1
    direction_multiplier = 1.5
    
    # 初始化策略引擎（传入 price_feed）
    strategy_engine = StrategyEngine(
        asset=asset,
        lookback_length=lookback_length,
        signal_length=signal_length,
        mult=mult,
        max_spread_percent=max_spread_percent,
        mult_close=mult_close,
        volume_spike_multiplier=volume_spike_multiplier,
        large_order_threshold=large_order_threshold,
        direction_multiplier=direction_multiplier,
        price_feed=feed,
    )

            # 订阅数据
    logger.info(f"订阅 {feed.symbol('reference')} 数据流...")
    await binance.subscribe(asset, market_type=feed.reference_market_type)
    logger.info(f"订阅 {feed.symbol('target')} 数据流...")
    await bitfinex.subscribe(asset, market_type=feed.target_market_type)
            
    # 等待初始数据
    logger.info("等待初始数据同步...")
    await asyncio.sleep(2)

    # 创建模拟交易代理
    from agents.sim_agent import SimTradeAgent, QTY_TYPE_PERCENT
    bitfinex_symbol = bitfinex.get_symbol(asset, feed.target_market_type)
    bitfinex_symbol_info = bitfinex.get_symbol_info(bitfinex_symbol)
    lot_size = bitfinex_symbol_info['lot_size']
    sim_agent = SimTradeAgent(
        lot_size=lot_size, 
        init_capital=1000., 
        slippage=0., 
        qty_type=QTY_TYPE_PERCENT, 
        qty_value=1., 
        logger=logger
    )
    agents = [sim_agent]

    logger.info("开始策略主循环...")
    while True:
        try:
            await asyncio.sleep(interval)
            await feed.update_price(datetime.now())
            ts = datetime.now(tz=tz_cn)
            if not feed.ready():
                progress = feed.progress
                logger.info(f"数据未准备好，当前进度: {progress:.0%}")
                continue

            ref = feed.reference
            ask = feed.target_ask
            bid = feed.target_bid
            spread = feed.target_spread

            ind_ask = strategy_engine.process_signals(ref, ask, "REF-ASK", ts)
            ind_bid = strategy_engine.process_signals(ref, bid, "REF-BID", ts)

            for agent in agents:
                agent.update(ask[-1], bid[-1])
                await agent.write_status(ts)

            if strategy_engine.should_enter_long(ind_ask, ind_bid, spread[-1], ask, ref):
                for agent in agents:
                    asyncio.create_task(agent.entry('long', ask[-1], bid[-1]))

            if strategy_engine.should_exit_long(ind_ask, ind_bid):
                for agent in agents:
                    asyncio.create_task(agent.exit('long', ask[-1], bid[-1]))
            
            if strategy_engine.should_enter_short(ind_ask, ind_bid, spread[-1], bid, ref):
                for agent in agents:
                    asyncio.create_task(agent.entry('short', ask[-1], bid[-1]))

            if strategy_engine.should_exit_short(ind_ask, ind_bid):
                for agent in agents:
                    asyncio.create_task(agent.exit('short', ask[-1], bid[-1]))

        except Exception as e:
            logger.error(f"策略循环异常: {e}")
            await asyncio.sleep(interval)


def plot_signals(ind):
    from matplotlib import pyplot as plt

    plot_length = len(ind['ma'])
    signal_line = ind['signal'][-plot_length:]

    plt.plot(ind['ma'], label='ma')
    plt.plot(signal_line, label='signal')
    plt.plot(ind['upper'], label='upper')
    plt.plot(ind['lower'], label='lower')
    plt.legend()
    plt.show()

if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument('-a', '--asset', type=str, default="BTC")
    parser.add_argument('-l', '--lookback-length', type=int, default=60)
    parser.add_argument('-s', '--signal-length', type=int, default=5)
    parser.add_argument('-i', '--interval', type=float, default=0.5)
    parser.add_argument('--mult', type=float, default=1)
    parser.add_argument('--mult-close', type=float, default=1)
    args = parser.parse_args()

    asset = args.asset
    lookback_length = args.lookback_length
    signal_length = args.signal_length
    interval = args.interval
    mult = args.mult
    mult_close = args.mult_close if args.mult_close is not None else mult

    max_spread_percent = 0.01 / 100

    # 开发阶段调试参数
    interval = 0.2
    lookback_length = 120

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n程序已中断")
