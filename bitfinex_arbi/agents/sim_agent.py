"""
模拟交易代理
基于 OKXMM 项目的 SimTradeAgent 实现，适配 bitfinex_arbi 项目的套利策略
"""

import asyncio
from datetime import datetime, timezone, timedelta

import numpy as np
import logging
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from logger_config import setup_logging

# 数量类型常量
QTY_TYPE_PERCENT = "percent"
QTY_TYPE_FIXED = "fixed"
QTY_TYPE_CASH = "cash"

tz_cn = timezone(timedelta(hours=8))


def cap(s: str):
    """首字母大写"""
    return s[0].upper() + s[1:]


class SimTradeAgent:
    """模拟交易代理类，用于 bitfinex_arbi 套利策略的模拟交易"""

    NAME = "BITFINEX-SIM-TRADE"

    def __init__(self, lot_size: float, init_capital: float = 1000., slippage: float = 0.,
                 qty_type: str = QTY_TYPE_PERCENT, qty_value: float = 1., logger=None):
        """
        初始化模拟交易代理

        Args:
            lot_size: 最小交易单位
            init_capital: 初始资金
            slippage: 滑点
            qty_type: 数量类型 (percent/fixed/cash)
            qty_value: 数量值
            logger: 日志记录器，如果为 None 则使用默认配置
        """
        self.initial_capital = init_capital
        self.slippage = slippage
        self.balance = init_capital
        self.position_long = 0.
        self.position_short = 0.
        self.qty_type = qty_type
        self.qty_value = qty_value
        self.lot_size = lot_size
        self.upl_long = 0.
        self.upl_short = 0.
        self.entry_price_long = None
        self.entry_price_short = None
        self.collateral_long = 0.
        self.collateral_short = 0.

        # 日志记录器
        if logger is None:
            self.logger = logging.getLogger(__name__)
        else:
            self.logger = logger

    def update(self, ask, bid):
        """更新未实现盈亏"""
        if self.entry_price_long is not None:
            price = bid - self.slippage
            self.upl_long = (price - self.entry_price_long) * self.position_long
        else:
            self.upl_long = 0.

        if self.entry_price_short is not None:
            price = ask + self.slippage
            self.upl_short = (self.entry_price_short - price) * self.position_short
        else:
            self.upl_short = 0.

    def get_size(self, price):
        """计算交易数量"""
        if self.qty_type == QTY_TYPE_PERCENT:
            cash_available = self.balance * self.qty_value
        elif self.qty_type == QTY_TYPE_FIXED:
            cash_available = self.qty_value * price if self.balance > self.qty_value * price else self.balance
        else:  # QTY_TYPE_CASH
            cash_available = self.qty_value if self.balance > self.qty_value else self.balance

        size = cash_available / price
        size = np.floor(size / self.lot_size) * self.lot_size
        d = -int(np.log10(self.lot_size))
        size = np.round(size, d)
        return size

    def record_trade(self, action, side, price, size, pnl=None):
        """
        记录交易数据

        Args:
            action: 交易类型 (entry/exit)
            side: 方向 (long/short)
            price: 成交价格
            size: 成交数量
            pnl: 盈亏（可选）

        Returns:
            dict: 交易数据字典
        """
        if pnl is not None:
            pnl = np.round(pnl, 3)

        dp = {
            "measurement": "trade",
            "time": datetime.now(tz=tz_cn).isoformat(),
            "tags": {
                "agent": self.NAME,
                "action": action,
                "side": side
            },
            "fields": {
                "fill_price": price,
                "size": size,
                "pnl": pnl
            }
        }
        return dp

    async def entry(self, side, ask, bid):
        """
        开仓操作

        Args:
            side: 交易方向 ('long' 或 'short')
            ask: 卖一价
            bid: 买一价

        Returns:
            dict: 交易数据点
        """
        if side == 'long' and self.position_long > 0.:
            self.logger.debug(f"已持有多仓，跳过多头开仓")
            return None
        if side == 'short' and self.position_short > 0.:
            self.logger.debug(f"已持有空仓，跳过空头开仓")
            return None

        price = ask + self.slippage if side == 'long' else bid - self.slippage
        size = self.get_size(price)

        if size <= 0:
            self.logger.warning(f"计算交易数量为0，跳过{side}开仓 (可用资金: {self.balance})")
            return None

        if side == 'long':
            await self.exit('short', ask, bid)
            self.position_long = size
            self.entry_price_long = price
            self.collateral_long = size * price
            self.balance -= self.collateral_long
        else:
            await self.exit('long', ask, bid)
            self.position_short = size
            self.entry_price_short = price
            self.collateral_short = size * price
            self.balance -= self.collateral_short

        self.update(ask, bid)
        self.logger.info(f"{cap(side)}Entry [green]${price}[/] x{size} Bal: [yellow]${self.balance:.2f}[/]")
        
        self.print_summary()

        data_point = self.record_trade("entry", side, price, size, pnl=None)

        # 可以在这里扩展：异步写入 InfluxDB 或其他存储
        # asyncio.create_task(self._write_to_influx(data_point))

        return data_point

    def equity(self):
        """
        计算总权益

        Returns:
            float: 总权益
        """
        return self.balance + self.nav('long') + self.nav('short')

    def nav(self, side):
        """
        计算净资产价值

        Args:
            side: 方向 ('long' 或 'short')

        Returns:
            float: 净资产价值
        """
        if side == 'long':
            return self.collateral_long + self.upl_long
        else:
            return self.collateral_short + self.upl_short

    async def exit(self, side, ask, bid):
        """
        平仓操作

        Args:
            side: 方向 ('long' 或 'short')
            ask: 卖一价
            bid: 买一价

        Returns:
            dict: 交易数据点
        """
        self.update(ask, bid)

        if side == 'long':
            size = self.position_long
            collateral = self.collateral_long
            upl = self.upl_long
        else:
            size = self.position_short
            collateral = self.collateral_short
            upl = self.upl_short

        if size <= 0.:
            return None

        self.balance += collateral + upl

        if side == 'long':
            self.position_long = 0.
            self.collateral_long = 0.
            self.upl_long = 0.
            self.entry_price_long = None
            price = bid - self.slippage
        else:
            self.position_short = 0.
            self.collateral_short = 0.
            self.upl_short = 0.
            self.entry_price_short = None
            price = ask + self.slippage

        self.update(ask, bid)

        # 根据盈亏使用不同颜色
        pnl_color = "[green]" if upl >= 0 else "[red]"
        self.logger.info(f"{cap(side)}Exit {pnl_color}${price}[/] x{size} PnL: {pnl_color}{upl:.2f}[/] Bal: [yellow]${self.balance:.2f}[/]")

        self.print_summary()

        data_point = self.record_trade("exit", side, price, size, pnl=upl)

        # 可以在这里扩展：异步写入 InfluxDB 或其他存储
        # asyncio.create_task(self._write_to_influx(data_point))

        return data_point

    async def write_status(self, ts: datetime = None):
        """
        写入账户状态

        Args:
            ts: 时间戳，如果为 None 则使用当前时间
        """
        if ts is None:
            ts = datetime.now(tz=tz_cn)

        data_point = {
            "measurement": "account",
            "time": ts.isoformat(),
            "tags": {
                "agent": self.NAME
            },
            "fields": {
                "balance": self.balance,
                "position_long": self.position_long if self.position_long > 0. else None,
                "position_short": self.position_short if self.position_short > 0. else None,
                "upl_long": self.upl_long if self.upl_long != 0 else None,
                "upl_short": self.upl_short if self.upl_short != 0 else None,
                "equity": self.equity(),
                "pnl": self.equity() - self.initial_capital
            }
        }

        # 可以在这里扩展：异步写入 InfluxDB 或其他存储
        # asyncio.create_task(self._write_to_influx(data_point))

        return data_point

    def get_summary(self):
        """
        获取账户摘要信息

        Returns:
            dict: 账户摘要字典
        """
        return {
            "agent": self.NAME,
            "initial_capital": self.initial_capital,
            "balance": self.balance,
            "equity": self.equity(),
            "pnl": self.equity() - self.initial_capital,
            "pnl_percent": (self.equity() - self.initial_capital) / self.initial_capital * 100,
            "position_long": self.position_long,
            "position_short": self.position_short,
            "entry_price_long": self.entry_price_long,
            "entry_price_short": self.entry_price_short,
            "upl_long": self.upl_long,
            "upl_short": self.upl_short,
            "upl_total": self.upl_long + self.upl_short
        }

    def print_summary(self):
        """打印账户摘要信息"""
        summary = self.get_summary()
        self.logger.info("=" * 60)
        self.logger.info(f"[light_blue]账户摘要[/]")
        self.logger.info(f"  代理名称: {summary['agent']}")
        self.logger.info(f"  初始资金: ${summary['initial_capital']:.2f}")
        self.logger.info(f"  当前余额: [yellow]${summary['balance']:.2f}[/]")
        self.logger.info(f"  总权益: [green]${summary['equity']:.2f}[/]")
        self.logger.info(f"  总盈亏: {self._get_pnl_color(summary['pnl'])}${summary['pnl']:.2f}[/] ({summary['pnl_percent']:+.2f}%)")
        self.logger.info(f"  多仓数量: {summary['position_long']}")
        self.logger.info(f"  空仓数量: {summary['position_short']}")
        self.logger.info(f"  多仓入场价: {summary['entry_price_long']}")
        self.logger.info(f"  空仓入场价: {summary['entry_price_short']}")
        self.logger.info(f"  多仓未实现盈亏: {self._get_pnl_color(summary['upl_long'])}${summary['upl_long']:.2f}[/]")
        self.logger.info(f"  空仓未实现盈亏: {self._get_pnl_color(summary['upl_short'])}${summary['upl_short']:.2f}[/]")
        self.logger.info(f"  总未实现盈亏: {self._get_pnl_color(summary['upl_total'])}${summary['upl_total']:.2f}[/]")
        self.logger.info("=" * 60)

    def _get_pnl_color(self, pnl: float) -> str:
        """根据盈亏获取颜色标记"""
        if pnl > 0:
            return "[green]"
        elif pnl < 0:
            return "[red]"
        else:
            return ""


# 使用示例
if __name__ == "__main__":
    async def test_sim_agent():
        """测试模拟交易代理"""
        # 设置彩色日志
        logger = setup_logging()

        # 创建模拟交易代理
        agent = SimTradeAgent(
            lot_size=0.001,
            init_capital=1000.,
            slippage=0.5,
            qty_type=QTY_TYPE_PERCENT,
            qty_value=0.5,
            logger=logger
        )

        logger.info("开始模拟交易测试...")

        # 模拟一些交易
        ask = 45000.0
        bid = 44995.0

        # 开多仓
        await agent.entry('long', ask, bid)
        await asyncio.sleep(0.1)

        # 更新价格
        agent.update(45100.0, 45095.0)
        agent.print_summary()

        # 平多仓
        await agent.exit('long', ask, bid)
        await asyncio.sleep(0.1)

        # 开空仓
        await agent.entry('short', ask, bid)
        await asyncio.sleep(0.1)

        # 更新价格
        agent.update(44900.0, 44895.0)
        agent.print_summary()

        # 平空仓
        await agent.exit('short', ask, bid)
        await asyncio.sleep(0.1)

        # 最终摘要
        agent.print_summary()

    # 运行测试
    asyncio.run(test_sim_agent())

