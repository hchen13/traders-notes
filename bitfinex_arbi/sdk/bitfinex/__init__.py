"""
Bitfinex交易所适配器
极简版本，专注于永续合约的orderbook和trades数据
"""

import logging
import time
from collections import deque
from decimal import Decimal
from typing import Dict, List, Tuple, Optional, Any, Deque

# 导入混入模块
from .symbol_utils import SymbolUtilsMixin
from .websocket_handler import WebSocketHandlerMixin
from .orderbook_handler import OrderbookHandlerMixin
from .trades_handler import TradesHandlerMixin
from .stats_manager import StatsManagerMixin


class BitfinexAdapter(
    SymbolUtilsMixin,
    WebSocketHandlerMixin,
    OrderbookHandlerMixin,
    TradesHandlerMixin,
    StatsManagerMixin
):
    """Bitfinex永续合约适配器"""
    NAME = "Bitfinex"

    def __init__(self, trades_window: float = 60.0):
        """初始化适配器

        Args:
            trades_window: trades缓存时间窗口(秒)，保留最近n秒内的所有trades，默认60秒
        """
        self.ws_url = "wss://api-pub.bitfinex.com/ws/2"
        self.rest_url = "https://api-pub.bitfinex.com/v2"
        self.ws: Optional[Any] = None

        # 数据缓存: {symbol: {'orderbook': {bids, asks, timestamp}, 'trades': deque}}
        self.cache: Dict[str, Dict[str, Any]] = {}

        # 交易对信息缓存: {symbol: {'price_precision': int, 'quantity_precision': int, ...}}
        self.symbol_info_cache: Dict[str, Dict[str, Any]] = {}

        # 订阅状态: {symbol: True/False}
        self.subscribed: Dict[str, bool] = {}

        # 频道ID映射: {chan_id: (symbol, channel_type)}
        # channel_type: 'book' 或 'trades'
        self.channel_map: Dict[int, Tuple[str, str]] = {}

        # 缓存新鲜度阈值(秒)
        self.cache_threshold = 1.0

        # trades缓存时间窗口(秒)，保留最近n秒内的所有trades
        self.trades_window = trades_window

        # 推送统计: 记录每次推送的时间戳用于计算平均间隔
        # 使用 deque(maxlen) 限制大小，避免无限增长
        self._stats_window_size = 1000  # 保留最近1000条记录用于统计
        self._orderbook_push_times: Deque[float] = deque(maxlen=self._stats_window_size)
        self._trades_push_times: Deque[float] = deque(maxlen=self._stats_window_size)

        # 推送间隔统计: 最长/最短间隔 (秒)
        self._orderbook_min_interval: float = float('inf')
        self._orderbook_max_interval: float = 0.0
        self._trades_min_interval: float = float('inf')
        self._trades_max_interval: float = 0.0

        self.logger = logging.getLogger(__name__)

    async def get_orderbook(self, asset: str, market_type="perp") -> Dict[str, List[List[float]]]:
        """获取orderbook数据"""
        symbol = self.get_symbol(asset, market_type)

        if symbol not in self.cache:
            raise Exception(f"未订阅 {symbol}")

        current_time = time.time()
        orderbook = self.cache[symbol]['orderbook']
        if orderbook and current_time - orderbook.get('timestamp', 0) > self.cache_threshold:
            self.logger.warning(f"{symbol} orderbook数据可能过时")

        orderbook = self.cache[symbol]['orderbook']
        if not orderbook:
            raise Exception(f"暂无 {symbol} orderbook数据")

        return orderbook

    async def get_trades(self, asset: str, limit: Optional[int] = None, market_type="perp") -> List[Dict[str, Any]]:
        """获取trades数据

        返回时间窗口内的所有trades，可选limit参数限制返回数量

        Args:
            asset: 资产名称，如 'BTC'
            limit: 可选，限制返回的最大数量，None表示返回全部
            market_type: 'perp' (永续合约) 或 'spot' (现货)

        Returns:
            时间窗口内的trades列表（从旧到新排序）
        """
        symbol = self.get_symbol(asset, market_type)

        if symbol not in self.cache:
            raise Exception(f"未订阅 {symbol}")

        # 先清理过期数据
        self._cleanup_expired_trades(symbol)

        trades_deque = self.cache[symbol]['trades']
        if not trades_deque:
            return []

        # 转换为list返回
        if limit is not None:
            return list(trades_deque)[-limit:]
        return list(trades_deque)

    async def get_best_prices(self, asset: str, market_type="perp") -> Tuple[Decimal, Decimal]:
        """获取最优买卖价"""
        orderbook = await self.get_orderbook(asset, market_type)

        if not orderbook['bids'] or not orderbook['asks']:
            raise Exception("orderbook数据不完整")

        bid_price = Decimal(str(orderbook['bids'][0][0]))
        ask_price = Decimal(str(orderbook['asks'][0][0]))

        return ask_price, bid_price

    def is_orderbook_fresh(self, asset: str, market_type="perp") -> bool:
        """检查orderbook缓存是否新鲜"""
        symbol = self.get_symbol(asset, market_type)

        if symbol not in self.cache:
            return False

        orderbook = self.cache[symbol]['orderbook']
        if not orderbook:
            return False

        current_time = time.time()
        return current_time - orderbook.get('timestamp', 0) <= self.cache_threshold

    async def close(self):
        """关闭连接"""
        try:
            if self.ws:
                await self.ws.close()
                self.ws = None
            self.subscribed.clear()
            self.cache.clear()
            self.channel_map.clear()
            self.symbol_info_cache.clear()
            self.reset_push_stats()
            self.logger.info("Bitfinex连接已关闭")
        except Exception as e:
            self.logger.error(f"关闭连接时出错: {e}")
