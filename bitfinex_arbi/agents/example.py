"""
SimTradeAgent 使用示例
演示如何在 bitfinex_arbi 项目中使用模拟交易代理
"""

import asyncio
from datetime import datetime
import logging

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from logger_config import setup_logging
from agents.sim_agent import SimTradeAgent, QTY_TYPE_PERCENT


async def example_basic_trading():
    """基础交易示例：简单的开仓和平仓"""
    logger = setup_logging()
    logger = logging.getLogger(__name__)

    # 创建模拟交易代理
    agent = SimTradeAgent(
        lot_size=0.001,           # 最小交易单位
        init_capital=1000.,        # 初始资金 $1000
        slippage=0.5,              # 滑点 $0.5
        qty_type=QTY_TYPE_PERCENT, # 使用百分比仓位
        qty_value=0.5,             # 50% 仓位
        logger=logger
    )

    logger.info("=== 基础交易示例 ===")

    # 模拟市场数据
    ask, bid = 45000.0, 44995.0

    # 开多仓：在 ask 价格买入
    await agent.entry('long', ask, bid)
    await asyncio.sleep(0.1)

    # 价格上涨，更新未实现盈亏
    agent.update(45100.0, 45095.0)
    logger.info(f"价格更新后...")
    await asyncio.sleep(0.1)

    # 平多仓：在 bid 价格卖出
    await agent.exit('long', ask, bid)
    await asyncio.sleep(0.1)

    # 开空仓：在 bid 价格卖出
    await agent.entry('short', ask, bid)
    await asyncio.sleep(0.1)

    # 价格下跌，更新未实现盈亏
    agent.update(44900.0, 44895.0)
    logger.info(f"价格更新后...")
    await asyncio.sleep(0.1)

    # 平空仓：在 ask 价格买入
    await agent.exit('short', ask, bid)

    # 打印最终摘要
    agent.print_summary()


async def example_with_strategy():
    """结合策略引擎的交易示例"""
    logger = setup_logging()
    logger = logging.getLogger(__name__)

    # 创建模拟交易代理
    agent = SimTradeAgent(
        lot_size=0.001,
        init_capital=5000.,
        slippage=1.0,
        qty_type=QTY_TYPE_PERCENT,
        qty_value=0.3,  # 30% 仓位
        logger=logger
    )

    logger.info("=== 策略交易示例 ===")

    # 模拟价格序列
    price_sequence = [
        (45000.0, 44995.0),  # 初始价格
        (45050.0, 45045.0),  # 价格上涨
        (45100.0, 45095.0),  # 继续上涨
        (45080.0, 45075.0),  # 小幅回调
        (45020.0, 45015.0),  # 回调更多
        (44950.0, 44945.0),  # 下跌
        (44900.0, 44895.0),  # 继续下跌
        (44920.0, 44915.0),  # 小幅反弹
        (44980.0, 44975.0),  # 反弹
        (45000.0, 44995.0),  # 回到初始价格
    ]

    # 简单的移动平均策略
    for i, (ask, bid) in enumerate(price_sequence):
        logger.info(f"--- 第 {i+1} 次价格更新: Ask={ask}, Bid={bid} ---")

        # 获取最近 3 次的平均价格（简化策略）
        if i >= 2:
            avg_price = sum(p[0] for p in price_sequence[i-2:i+1]) / 3
            logger.info(f"最近3次平均价格: {avg_price:.2f}")

            # 当前价格高于平均价，开多仓
            if ask > avg_price and agent.position_long == 0:
                logger.info(f"[green]价格高于均线，开多仓[/]")
                await agent.entry('long', ask, bid)

            # 当前价格低于平均价，平多仓
            elif bid < avg_price and agent.position_long > 0:
                logger.info(f"[red]价格低于均线，平多仓[/]")
                await agent.exit('long', ask, bid)

        # 更新未实现盈亏
        agent.update(ask, bid)

        await asyncio.sleep(0.2)

    # 如果还有持仓，全部平仓
    if agent.position_long > 0:
        ask, bid = price_sequence[-1]
        await agent.exit('long', ask, bid)

    agent.print_summary()


async def example_arbitrage_simulation():
    """套利策略模拟示例"""
    logger = setup_logging()
    logger = logging.getLogger(__name__)

    # 创建模拟交易代理（用于套利）
    agent = SimTradeAgent(
        lot_size=0.01,
        init_capital=10000.,
        slippage=2.0,
        qty_type=QTY_TYPE_PERCENT,
        qty_value=0.4,  # 40% 仓位
        logger=logger
    )

    logger.info("=== 套利策略模拟示例 ===")

    # 模拟 Binance 和 Bitfinex 的价格差异
    # 当价差超过阈值时，进行套利交易
    market_data = [
        {"binance": 45000.0, "bitfinex": 45010.0, "timestamp": datetime.now()},
        {"binance": 45050.0, "bitfinex": 45060.0, "timestamp": datetime.now()},
        {"binance": 44980.0, "bitfinex": 44995.0, "timestamp": datetime.now()},  # 价差扩大
        {"binance": 45020.0, "bitfinex": 45025.0, "timestamp": datetime.now()},
        {"binance": 45000.0, "bitfinex": 45008.0, "timestamp": datetime.now()},
    ]

    spread_threshold = 15.0  # 价差阈值

    for i, data in enumerate(market_data):
        binance_price = data["binance"]
        bitfinex_price = data["bitfinex"]
        spread = abs(binance_price - bitfinex_price)

        logger.info(f"--- 第 {i+1} 次市场更新 ---")
        logger.info(f"Binance 价格: {binance_price:.2f}")
        logger.info(f"Bitfinex 价格: {bitfinex_price:.2f}")
        logger.info(f"价差: {spread:.2f}")

        # 简单的套利逻辑
        if spread > spread_threshold:
            # Bitfinex 价格更高，可以在 Bitfinex 做多，在 Binance 做空
            # 这里简化为只在 Bitfinex 做多
            if agent.position_long == 0:
                logger.info(f"[green]价差超过阈值 {spread_threshold:.2f}，开多仓[/]")
                ask = bitfinex_price
                bid = binance_price
                await agent.entry('long', ask, bid)
        else:
            # 价差缩小，平仓
            if agent.position_long > 0:
                logger.info(f"[yellow]价差缩小，平仓获利[/]")
                ask = bitfinex_price
                bid = binance_price
                await agent.exit('long', ask, bid)

        # 更新未实现盈亏
        agent.update(bitfinex_price, binance_price)

        await asyncio.sleep(0.2)

    # 如果还有持仓，全部平仓
    if agent.position_long > 0:
        last_data = market_data[-1]
        await agent.exit('long', last_data["bitfinex"], last_data["binance"])

    agent.print_summary()


async def main():
    """运行所有示例"""
    print("\n" + "=" * 60)
    print("SimTradeAgent 使用示例")
    print("=" * 60 + "\n")

    # 示例 1: 基础交易
    print("\n>>> 运行示例 1: 基础交易\n")
    await example_basic_trading()
    await asyncio.sleep(1)

    # 示例 2: 结合策略
    print("\n>>> 运行示例 2: 策略交易\n")
    await example_with_strategy()
    await asyncio.sleep(1)

    # 示例 3: 套利模拟
    print("\n>>> 运行示例 3: 套利策略模拟\n")
    await example_arbitrage_simulation()


if __name__ == "__main__":
    asyncio.run(main())

