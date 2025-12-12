"""
Antarctic Exchange SDK 统一入口

提供类似 ccxt/okx 风格的简洁 API，封装所有底层浏览器交互
"""

import asyncio
import threading
from typing import Callable, Optional, Any

from .exceptions import (
    AntarcticError, ConnectionError, OrderError,
    InsufficientBalanceError, OrderNotFoundError, PositionNotFoundError
)
from ._internal.browser import BrowserSession
from ._internal.parser import DOMParser
from ._internal.actions import PageActions
from ._internal.poller import EventPoller
from ._internal.api_client import APIClient


class Antarctic:
    """
    Antarctic Exchange SDK 统一入口

    示例:
        ax = Antarctic()
        ax.connect()

        # 获取市场数据
        orderbook = ax.get_orderbook("BTCUSDT")
        funding = ax.get_funding_rate("BTCUSDT")

        # 账户数据
        account = ax.get_account()
        positions = ax.get_positions()
        orders = ax.get_open_orders()

        # 交易操作
        order = ax.place_order(symbol="BTCUSDT", side="buy",
                               type="limit", amount=100, price=90000)
        ax.cancel_order(order["id"])

        ax.close()
    """

    def __init__(self, headless: bool = True):
        """
        初始化 SDK

        Args:
            headless: 是否无头模式运行浏览器 (调试时设为 False)
        """
        self._headless = headless
        self._browser: Optional[BrowserSession] = None
        self._parser: Optional[DOMParser] = None
        self._actions: Optional[PageActions] = None
        self._poller: Optional[EventPoller] = None
        self._api_client: Optional[APIClient] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._loop_thread: Optional[threading.Thread] = None
        self._current_symbol: str = "BTCUSDT"

    # ==================== 连接管理 ====================

    def connect(self, timeout: int = 120, skip_login: bool = False) -> None:
        """
        连接交易所

        Args:
            timeout: 等待登录完成的超时时间 (秒)
            skip_login: 是否跳过登录等待 (用于仅获取公开数据)

        说明:
            首次连接会打开浏览器，用户需要手动完成钱包签名
            登录成功后会话会被保持，后续操作无需重复登录
            如果只需获取公开数据 (订单簿、资金费率、行情)，可设置 skip_login=True
        """
        # 创建持久的 event loop 并在后台线程运行
        self._loop = asyncio.new_event_loop()
        
        def run_loop():
            asyncio.set_event_loop(self._loop)
            self._loop.run_forever()
        
        self._loop_thread = threading.Thread(target=run_loop, daemon=True)
        self._loop_thread.start()
        
        # 在持久 loop 中执行连接
        future = asyncio.run_coroutine_threadsafe(
            self._connect_async(timeout, skip_login), 
            self._loop
        )
        future.result()  # 等待连接完成

    async def _connect_async(self, timeout: int, skip_login: bool = False) -> None:
        """异步连接实现"""
        # 初始化 API 客户端 (可以不依赖浏览器)
        self._api_client = APIClient()

        # 初始化浏览器相关组件 (如果需要)
        if not skip_login:
            self._browser = BrowserSession(headless=self._headless)
            await self._browser.connect(timeout=timeout, skip_login=skip_login)
            self._parser = DOMParser(self._browser.page)
            self._actions = PageActions(self._browser.page)
            self._poller = EventPoller(self._parser)

    def close(self) -> None:
        """关闭连接，释放浏览器资源"""
        self.stop_event_loop()
        
        if self._browser and self._loop and not self._loop.is_closed():
            # 在 event loop 中关闭浏览器
            future = asyncio.run_coroutine_threadsafe(self._browser.close(), self._loop)
            try:
                future.result(timeout=10)
            except:
                pass
            
            self._browser = None
            self._parser = None
            self._actions = None
            self._poller = None
        
        # 停止并关闭 event loop
        if self._loop and not self._loop.is_closed():
            self._loop.call_soon_threadsafe(self._loop.stop)
            if self._loop_thread:
                self._loop_thread.join(timeout=5)
            self._loop.close()
            self._loop = None
            self._loop_thread = None

    @property
    def connected(self) -> bool:
        """是否已连接"""
        return self._api_client is not None

    # ==================== 市场数据 ====================

    def get_orderbook(self, symbol: str = None, depth: int = 8) -> dict:
        """
        获取订单簿

        Args:
            symbol: 交易对，如 "BTCUSDT"
            depth: 深度档位 (1-8)

        Returns:
            {
                "symbol": "BTCUSDT",
                "timestamp": 1702345678000,
                "asks": [{"price": 92500.0, "amount": 89630.0, "total": 343750.0}, ...],
                "bids": [{"price": 92480.0, "amount": 307910.0, "total": 307910.0}, ...]
            }
        """
        self._ensure_connected()
        symbol = symbol or self._current_symbol

        # 优先使用 API 获取订单簿
        try:
            if self._api_client:
                api_orderbook = self._api_client.get_orderbook(symbol, level=depth)
                # 转换为统一格式，只返回指定深度的数据
                return {
                    'symbol': api_orderbook['instId'].upper(),
                    'timestamp': api_orderbook['ts'],
                    'asks': api_orderbook['asks'][:depth],
                    'bids': api_orderbook['bids'][:depth]
                }
        except Exception as api_error:
            print(f"API 获取订单簿失败，回退到 DOM 解析: {api_error}")

        # 如果 API 失败，回退到 DOM 解析
        if self._parser:
            self._navigate_to_symbol(symbol)
            orderbook = self._run_async(self._parser.parse_orderbook(symbol, depth))
            return orderbook.to_dict()
        else:
            raise Exception("API 和 DOM 解析都不可用，无法获取订单簿")

    def get_funding_rate(self, symbol: str = None) -> dict:
        """
        获取资金费率

        Args:
            symbol: 交易对

        Returns:
            {
                "symbol": "BTCUSDT",
                "rate": 0.000236,
                "countdown": 3660,
                "next_funding_time": 1702348800000
            }
        """
        self._ensure_connected()
        symbol = symbol or self._current_symbol

        # 优先使用 API 获取资金费率
        try:
            if self._api_client:
                funding_data = self._api_client.get_funding_rate(symbol)
                return {
                    'symbol': funding_data['instId'].upper(),
                    'rate': funding_data['fundingRate'],
                    'countdown': funding_data['countdown'],
                    'next_funding_time': funding_data['nextFundingTime']
                }
        except Exception as api_error:
            print(f"API 获取资金费率失败，回退到 DOM 解析: {api_error}")

        # 如果 API 失败，回退到 DOM 解析
        if self._parser:
            self._navigate_to_symbol(symbol)
            funding = self._run_async(self._parser.parse_funding_rate(symbol))
            return funding.to_dict()
        else:
            raise Exception("API 和 DOM 解析都不可用，无法获取资金费率")

    def get_ticker(self, symbol: str = None) -> dict:
        """
        获取行情摘要

        Returns:
            {
                "symbol": "BTCUSDT",
                "last": 92481.94,
                "index_price": 92469.90,
                "mark_price": 92472.67,
                "change_24h": 0.0248,
                "high_24h": 93526.09,
                "low_24h": 89227.23,
                "volume_24h": 1087.0,
                "turnover_24h": 100547000.0,
                "open_interest": 147588000.0
            }
        """
        self._ensure_connected()
        symbol = symbol or self._current_symbol

        # 优先使用 API 获取行情数据
        try:
            if self._api_client:
                ticker_data = self._api_client.get_ticker(symbol)
                return {
                    'symbol': ticker_data['instId'],
                    'timestamp': ticker_data['ts'],
                    'last': ticker_data['last'],
                    'index_price': ticker_data['idxPx'],
                    'mark_price': ticker_data['markPx'],
                    'change_24h': ticker_data['chgPct24h'] / 100,  # 转换回小数
                    'high_24h': ticker_data['high24h'],
                    'low_24h': ticker_data['low24h'],
                    'open_price': ticker_data['open24h'],
                    'volume_24h': ticker_data['volCcy24h'],  # 基础货币成交量
                    'volume_24h_usdt': ticker_data['volCcyQuote24h'],  # USDT成交额
                    'turnover_24h': ticker_data['volCcyQuote24h'],  # 成交额
                    'open_interest': ticker_data['openIntVal'],  # 持仓量(USDT)
                    'open_interest_contracts': ticker_data['openInt'],  # 持仓量(张数)
                    'contract_size': ticker_data['ctVal'],  # 合约面值
                    'bid_price': ticker_data['bidPx'],  # 最优买价
                    'ask_price': ticker_data['askPx']   # 最优卖价
                }
        except Exception as api_error:
            print(f"API 获取行情失败，回退到 DOM 解析: {api_error}")

        # 如果 API 失败，回退到 DOM 解析
        if self._parser:
            self._navigate_to_symbol(symbol)
            ticker = self._run_async(self._parser.parse_ticker(symbol))
            return ticker.to_dict()
        else:
            raise Exception("API 和 DOM 解析都不可用，无法获取行情")

    # ==================== 账户信息 ====================

    def get_account(self) -> dict:
        """
        获取账户信息

        Returns:
            {
                "fund_balance": 10000.0,
                "trade_balance": 5000.0,
                "available_margin": 4500.0,
                "leverage": 25.0,
                "margin_ratio": 0.15,
                "unrealized_pnl": 120.5,
                "position_value": 25000.0,
                "maintenance_margin": 250.0
            }
        """
        self._ensure_connected()
        account = self._run_async(self._parser.parse_account())
        return account.to_dict()

    def get_positions(self, symbol: str = None) -> list[dict]:
        """
        获取持仓

        Args:
            symbol: 可选，筛选指定交易对

        Returns:
            [
                {
                    "symbol": "BTCUSDT",
                    "side": "long",
                    "mode": "cross",
                    "size": 25000.0,
                    ...
                }
            ]
        """
        self._ensure_connected()
        positions = self._run_async(self._parser.parse_positions(symbol))
        return [p.to_dict() for p in positions]

    def get_open_orders(self, symbol: str = None, order_type: str = None) -> list[dict]:
        """
        获取当前委托

        Args:
            symbol: 可选，筛选交易对
            order_type: 可选，"limit" / "tp_sl" / "plan"

        Returns:
            [
                {
                    "id": "123456789",
                    "symbol": "BTCUSDT",
                    "side": "buy",
                    "type": "limit",
                    ...
                }
            ]
        """
        self._ensure_connected()
        orders = self._run_async(self._parser.parse_open_orders(symbol, order_type))
        return [o.to_dict() for o in orders]

    # ==================== 交易操作 ====================

    def place_order(
        self,
        symbol: str,
        side: str,
        type: str,
        amount: float,
        price: float = None,
        leverage: int = None,
        margin_mode: str = None,
        reduce_only: bool = False,
        tp_price: float = None,
        sl_price: float = None,
    ) -> dict:
        """
        下单

        Args:
            symbol: 交易对，如 "BTCUSDT"
            side: "buy" / "sell"
            type: "market" / "limit" / "plan"
            amount: 数量 (USDT)
            price: 限价单价格
            leverage: 杠杆 (不传则使用当前设置)
            margin_mode: "cross" / "isolated"
            reduce_only: 只减仓
            tp_price: 止盈价
            sl_price: 止损价

        Returns:
            {
                "id": "123456789",
                "symbol": "BTCUSDT",
                "side": "buy",
                "type": "limit",
                "price": 90000.0,
                "amount": 100.0,
                "status": "open",
                "created_at": 1702345678000
            }

        Raises:
            InsufficientBalanceError: 余额不足
            OrderError: 下单失败
        """
        self._ensure_connected()
        self._navigate_to_symbol(symbol)
        return self._run_async(self._actions.place_order(
            symbol=symbol,
            side=side,
            order_type=type,
            amount=amount,
            price=price,
            leverage=leverage,
            margin_mode=margin_mode,
            reduce_only=reduce_only,
            tp_price=tp_price,
            sl_price=sl_price
        ))

    def cancel_order(self, order_id: str) -> bool:
        """
        撤单

        Args:
            order_id: 订单 ID

        Returns:
            是否成功
        """
        self._ensure_connected()
        return self._run_async(self._actions.cancel_order(order_id))

    def cancel_all_orders(self, symbol: str = None) -> int:
        """
        撤销所有订单

        Returns:
            撤销数量
        """
        self._ensure_connected()
        return self._run_async(self._actions.cancel_all_orders(symbol))

    def close_position(
        self,
        symbol: str,
        side: str = None,
        amount: float = None,
        type: str = "market",
        price: float = None,
    ) -> dict:
        """
        平仓

        Args:
            symbol: 交易对
            side: 不传则全平
            amount: 不传则全平该方向
            type: "market" / "limit"
            price: 限价平仓价格

        Returns:
            平仓订单信息
        """
        self._ensure_connected()
        return self._run_async(self._actions.close_position(
            symbol=symbol,
            side=side,
            amount=amount,
            order_type=type,
            price=price
        ))

    # ==================== 事件订阅 ====================

    def on(self, event: str, callback: Callable) -> None:
        """
        订阅事件

        Args:
            event: 事件类型
                - "fill": 订单成交
                - "order": 订单状态更新
                - "position": 持仓变化
            callback: 回调函数

        示例:
            def on_fill(order, fill_amount):
                print(f"成交: {order['id']}, 数量: {fill_amount}")

            ax.on("fill", on_fill)
        """
        self._ensure_connected()

        if event == "fill":
            self._poller.on_fill(callback)
        elif event == "order":
            self._poller.on_order(callback)
        elif event == "position":
            self._poller.on_position(callback)
        else:
            raise ValueError(f"未知事件类型: {event}")

    def start_event_loop(self, poll_interval: float = 0.5, blocking: bool = True) -> None:
        """
        启动事件监听

        Args:
            poll_interval: 轮询间隔 (秒)
            blocking: 是否阻塞当前线程
        """
        self._ensure_connected()
        self._poller._poll_interval = poll_interval

        # 在持久 loop 中启动 poller
        self._run_async(self._poller.start())
        
        if blocking:
            # 阻塞模式 - 等待用户中断
            try:
                import time
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                self._run_async(self._poller.stop())

    def stop_event_loop(self) -> None:
        """停止事件监听"""
        if self._poller:
            self._run_async(self._poller.stop())

    # ==================== 内部方法 ====================

    def _ensure_connected(self) -> None:
        """确保已连接"""
        if not self._api_client:
            raise ConnectionError("未连接，请先调用 connect()")

    def _navigate_to_symbol(self, symbol: str) -> None:
        """导航到指定交易对"""
        symbol = symbol.upper().replace("_", "")
        if symbol != self._current_symbol:
            self._run_async(self._browser.navigate_to_symbol(symbol))
            self._current_symbol = symbol

    def _run_async(self, coro) -> Any:
        """同步执行异步协程 - 使用持久 event loop"""
        if self._loop is None or self._loop.is_closed():
            raise ConnectionError("Event loop 未初始化，请先调用 connect()")
        
        # 在持久的 event loop 中运行协程
        import concurrent.futures
        future = asyncio.run_coroutine_threadsafe(coro, self._loop)
        return future.result()


# 异步版本的 Antarctic 类
class AsyncAntarctic:
    """
    Antarctic Exchange SDK 异步版本

    示例:
        ax = AsyncAntarctic()
        await ax.connect()

        orderbook = await ax.get_orderbook("BTCUSDT")

        await ax.close()
    """

    def __init__(self, headless: bool = True):
        self._headless = headless
        self._browser: Optional[BrowserSession] = None
        self._parser: Optional[DOMParser] = None
        self._actions: Optional[PageActions] = None
        self._poller: Optional[EventPoller] = None
        self._api_client: Optional[APIClient] = None
        self._current_symbol: str = "BTCUSDT"

    async def connect(self, timeout: int = 120, skip_login: bool = False) -> None:
        """连接交易所"""
        # 初始化 API 客户端
        self._api_client = APIClient()

        # 初始化浏览器相关组件 (如果需要)
        if not skip_login:
            self._browser = BrowserSession(headless=self._headless)
            await self._browser.connect(timeout=timeout, skip_login=skip_login)
            self._parser = DOMParser(self._browser.page)
            self._actions = PageActions(self._browser.page)
            self._poller = EventPoller(self._parser)

    async def close(self) -> None:
        """关闭连接"""
        await self.stop_event_loop()
        if self._browser:
            await self._browser.close()
            self._browser = None

    @property
    def connected(self) -> bool:
        return self._api_client is not None

    async def get_orderbook(self, symbol: str = None, depth: int = 8) -> dict:
        self._ensure_connected()
        symbol = symbol or self._current_symbol

        # 优先使用 API 获取订单簿
        try:
            if self._api_client:
                api_orderbook = self._api_client.get_orderbook(symbol, level=depth)
                return {
                    'symbol': api_orderbook['instId'].upper(),
                    'timestamp': api_orderbook['ts'],
                    'asks': api_orderbook['asks'][:depth],
                    'bids': api_orderbook['bids'][:depth]
                }
        except Exception as api_error:
            print(f"API 获取订单簿失败，回退到 DOM 解析: {api_error}")

        # 如果 API 失败，回退到 DOM 解析
        if self._parser:
            await self._navigate_to_symbol(symbol)
            orderbook = await self._parser.parse_orderbook(symbol, depth)
            return orderbook.to_dict()
        else:
            raise Exception("API 和 DOM 解析都不可用，无法获取订单簿")

    async def get_funding_rate(self, symbol: str = None) -> dict:
        self._ensure_connected()
        symbol = symbol or self._current_symbol

        # 优先使用 API 获取资金费率
        try:
            if self._api_client:
                funding_data = self._api_client.get_funding_rate(symbol)
                return {
                    'symbol': funding_data['instId'].upper(),
                    'rate': funding_data['fundingRate'],
                    'countdown': funding_data['countdown'],
                    'next_funding_time': funding_data['nextFundingTime']
                }
        except Exception as api_error:
            print(f"API 获取资金费率失败，回退到 DOM 解析: {api_error}")

        # 如果 API 失败，回退到 DOM 解析
        if self._parser:
            await self._navigate_to_symbol(symbol)
            funding = await self._parser.parse_funding_rate(symbol)
            return funding.to_dict()
        else:
            raise Exception("API 和 DOM 解析都不可用，无法获取资金费率")

    async def get_ticker(self, symbol: str = None) -> dict:
        self._ensure_connected()
        symbol = symbol or self._current_symbol

        # 优先使用 API 获取行情数据
        try:
            if self._api_client:
                ticker_data = self._api_client.get_ticker(symbol)
                return {
                    'symbol': ticker_data['instId'],
                    'timestamp': ticker_data['ts'],
                    'last': ticker_data['last'],
                    'index_price': ticker_data['idxPx'],
                    'mark_price': ticker_data['markPx'],
                    'change_24h': ticker_data['chgPct24h'] / 100,  # 转换回小数
                    'high_24h': ticker_data['high24h'],
                    'low_24h': ticker_data['low24h'],
                    'open_price': ticker_data['open24h'],
                    'volume_24h': ticker_data['volCcy24h'],  # 基础货币成交量
                    'volume_24h_usdt': ticker_data['volCcyQuote24h'],  # USDT成交额
                    'turnover_24h': ticker_data['volCcyQuote24h'],  # 成交额
                    'open_interest': ticker_data['openIntVal'],  # 持仓量(USDT)
                    'open_interest_contracts': ticker_data['openInt'],  # 持仓量(张数)
                    'contract_size': ticker_data['ctVal'],  # 合约面值
                    'bid_price': ticker_data['bidPx'],  # 最优买价
                    'ask_price': ticker_data['askPx']   # 最优卖价
                }
        except Exception as api_error:
            print(f"API 获取行情失败，回退到 DOM 解析: {api_error}")

        # 如果 API 失败，回退到 DOM 解析
        if self._parser:
            await self._navigate_to_symbol(symbol)
            ticker = await self._parser.parse_ticker(symbol)
            return ticker.to_dict()
        else:
            raise Exception("API 和 DOM 解析都不可用，无法获取行情")

    async def get_account(self) -> dict:
        self._ensure_connected()
        account = await self._parser.parse_account()
        return account.to_dict()

    async def get_positions(self, symbol: str = None) -> list[dict]:
        self._ensure_connected()
        positions = await self._parser.parse_positions(symbol)
        return [p.to_dict() for p in positions]

    async def get_open_orders(self, symbol: str = None, order_type: str = None) -> list[dict]:
        self._ensure_connected()
        orders = await self._parser.parse_open_orders(symbol, order_type)
        return [o.to_dict() for o in orders]

    async def place_order(
        self,
        symbol: str,
        side: str,
        type: str,
        amount: float,
        price: float = None,
        leverage: int = None,
        margin_mode: str = None,
        reduce_only: bool = False,
        tp_price: float = None,
        sl_price: float = None,
    ) -> dict:
        self._ensure_connected()
        await self._navigate_to_symbol(symbol)
        return await self._actions.place_order(
            symbol=symbol,
            side=side,
            order_type=type,
            amount=amount,
            price=price,
            leverage=leverage,
            margin_mode=margin_mode,
            reduce_only=reduce_only,
            tp_price=tp_price,
            sl_price=sl_price
        )

    async def cancel_order(self, order_id: str) -> bool:
        self._ensure_connected()
        return await self._actions.cancel_order(order_id)

    async def cancel_all_orders(self, symbol: str = None) -> int:
        self._ensure_connected()
        return await self._actions.cancel_all_orders(symbol)

    async def close_position(
        self,
        symbol: str,
        side: str = None,
        amount: float = None,
        type: str = "market",
        price: float = None,
    ) -> dict:
        self._ensure_connected()
        return await self._actions.close_position(
            symbol=symbol,
            side=side,
            amount=amount,
            order_type=type,
            price=price
        )

    def on(self, event: str, callback: Callable) -> None:
        self._ensure_connected()
        if event == "fill":
            self._poller.on_fill(callback)
        elif event == "order":
            self._poller.on_order(callback)
        elif event == "position":
            self._poller.on_position(callback)

    async def start_event_loop(self, poll_interval: float = 0.5) -> None:
        self._ensure_connected()
        self._poller._poll_interval = poll_interval
        await self._poller.start()

    async def stop_event_loop(self) -> None:
        if self._poller:
            await self._poller.stop()

    def _ensure_connected(self) -> None:
        if not self._api_client:
            raise ConnectionError("未连接，请先调用 connect()")

    async def _navigate_to_symbol(self, symbol: str) -> None:
        symbol = symbol.upper().replace("_", "")
        if symbol != self._current_symbol:
            await self._browser.navigate_to_symbol(symbol)
            self._current_symbol = symbol

