from sdk.binance import BinanceAdapter
import asyncio
import logging
from sdk.bitfinex import BitfinexAdapter
from engine.price_engine import PriceFeed
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def main():
    # 初始化适配器
    logger.info("初始化交易所连接...")
    binance = BinanceAdapter()
    bitfinex = BitfinexAdapter()
    await binance.subscribe("BTC", market_type="perp")
    await bitfinex.subscribe("BTC", market_type="spot")
    await asyncio.sleep(2)
    symbol = bitfinex.get_symbol("BTC", "spot")
    print(f"symbol: {symbol}")
    print(f"symbol info: {bitfinex.get_symbol_info(symbol)}")
            
    # 初始化价格数据源
    logger.info("初始化价格数据源...")
    feed = PriceFeed(
        reference_adapter=binance,
        target_adapter=bitfinex,
        asset="BTC",
        reference_market_type="perp",
        target_market_type="spot",
        buffer_size=10
    )

    logger.info("开始主循环...")
    _counter = 0
    last_vol_list = None
    while True:
        await asyncio.sleep(0.1)
        await feed.update_price(datetime.now())

        if not feed.ready():
            continue

        reference = feed.reference
        ask = feed.target_ask
        bid = feed.target_bid
        spread = feed.target_spread

        if _counter == 0:
            vol_list = feed.get_trades_volume_sequence()
            
            # 处理增量数据
            if last_vol_list is not None:
                # 找出在vol_list中但不在last_vol_list中的数据（新增的成交量数据）
                last_timestamps = set(ts for ts, _ in last_vol_list)
                new_volumes = [(ts, vol) for ts, vol in vol_list if ts not in last_timestamps]
                
                if new_volumes:
                    print_vol_list(new_volumes)
                else:
                    print("没有新的成交量数据")
            else:
                # 第一次运行，显示当前所有数据
                print_vol_list(vol_list)
            
            last_vol_list = vol_list
        
        _counter = (_counter + 1) % 10


def print_vol_list(vol_list):
    for ts, vol in vol_list:
        datetime_str = datetime.fromtimestamp(ts).strftime("%H:%M:%S")
        print(f"时间: {datetime_str} | 成交量: {vol:.6f}")
    print("-" * 20)
    print("\n")

if __name__ == "__main__":
    asyncio.run(main())