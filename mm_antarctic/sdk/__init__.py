"""
Antarctic Exchange SDK

基于 Playwright 浏览器自动化的 Antarctic Exchange 做市 SDK

示例:
    from mm_antarctic.sdk import Antarctic

    ax = Antarctic()
    ax.connect()

    # 获取市场数据
    orderbook = ax.get_orderbook("BTCUSDT")
    funding = ax.get_funding_rate("BTCUSDT")

    # 账户数据
    account = ax.get_account()
    positions = ax.get_positions()

    # 交易操作
    order = ax.place_order(
        symbol="BTCUSDT",
        side="buy",
        type="limit",
        amount=100,
        price=90000
    )
    ax.cancel_order(order["id"])

    ax.close()
"""

from .client import Antarctic, AsyncAntarctic
from .exceptions import (
    AntarcticError,
    ConnectionError,
    AuthenticationError,
    OrderError,
    InsufficientBalanceError,
    OrderNotFoundError,
    PositionNotFoundError,
    TimeoutError,
    ElementNotFoundError,
    ParseError,
)

__version__ = "0.1.0"
__all__ = [
    # 主类
    "Antarctic",
    "AsyncAntarctic",
    # 异常
    "AntarcticError",
    "ConnectionError",
    "AuthenticationError",
    "OrderError",
    "InsufficientBalanceError",
    "OrderNotFoundError",
    "PositionNotFoundError",
    "TimeoutError",
    "ElementNotFoundError",
    "ParseError",
]

