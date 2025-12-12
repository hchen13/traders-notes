"""
Antarctic SDK 数据模型定义

内部使用 dataclass 定义类型，对外统一返回 dict 格式 (与 ccxt 风格一致)
"""

from dataclasses import dataclass, asdict
from typing import Optional


@dataclass
class OrderBookLevel:
    """订单簿单档数据"""
    price: float
    amount: float
    total: float


@dataclass
class OrderBook:
    """订单簿"""
    symbol: str
    timestamp: int  # 毫秒时间戳
    asks: list[OrderBookLevel]  # 卖单 (价格升序)
    bids: list[OrderBookLevel]  # 买单 (价格降序)

    def to_dict(self) -> dict:
        return {
            "symbol": self.symbol,
            "timestamp": self.timestamp,
            "asks": [asdict(x) for x in self.asks],
            "bids": [asdict(x) for x in self.bids],
        }


@dataclass
class FundingRate:
    """资金费率"""
    symbol: str
    rate: float  # 费率，如 0.000236 表示 0.0236%
    countdown: int  # 距结算秒数
    next_funding_time: int  # 下次结算时间戳 (毫秒)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Ticker:
    """行情摘要"""
    symbol: str
    last: float  # 最新价
    index_price: float  # 指数价格
    mark_price: float  # 标记价格
    change_24h: float  # 24h 涨跌幅
    high_24h: float  # 24h 最高
    low_24h: float  # 24h 最低
    volume_24h: float  # 24h 成交量
    turnover_24h: float  # 24h 成交额 (USDT)
    open_interest: float  # 合约持仓量 (USDT)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Account:
    """账户信息"""
    fund_balance: float  # 资金账户余额
    trade_balance: float  # 交易账户余额
    available_margin: float  # 全仓可用保证金
    leverage: float  # 账户杠杆
    margin_ratio: float  # 保证金率
    unrealized_pnl: float  # 未实现盈亏
    position_value: float  # 仓位价值
    maintenance_margin: float  # 维持保证金

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Position:
    """持仓信息"""
    symbol: str
    side: str  # "long" / "short"
    mode: str  # "cross" / "isolated"
    size: float  # 仓位价值 (USDT)
    contracts: float  # 合约数量
    entry_price: float  # 开仓均价
    mark_price: float  # 标记价
    liq_price: float  # 强平价
    margin: float  # 保证金
    margin_ratio: float  # 保证金率
    unrealized_pnl: float  # 未实现盈亏
    realized_pnl: float  # 已实现盈亏
    tp_price: Optional[float] = None  # 止盈价
    sl_price: Optional[float] = None  # 止损价

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Order:
    """委托订单"""
    id: str  # 订单 ID
    symbol: str
    side: str  # "buy" / "sell"
    type: str  # "limit" / "market" / "plan" / "tp_sl"
    price: Optional[float]  # 委托价格 (市价单为 None)
    amount: float  # 委托数量 (USDT)
    filled: float  # 已成交数量
    status: str  # "open" / "partial" / "filled" / "canceled"
    mode: str  # "cross" / "isolated"
    created_at: int  # 创建时间戳 (毫秒)

    def to_dict(self) -> dict:
        return asdict(self)

