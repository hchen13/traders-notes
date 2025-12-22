"""
Bitfinex交易所适配器
极简版本，专注于永续合约的orderbook和trades数据
"""

import asyncio
import json
import logging
import time
from collections import deque
from decimal import Decimal
from typing import Dict, List, Tuple, Optional, Any, Deque
import websockets


class BitfinexAdapter:
    """Bitfinex永续合约适配器"""
    NAME = "Bitfinex"

    def __init__(self, trades_window: float = 60.0):
        """初始化适配器
        
        Args:
            trades_window: trades缓存时间窗口(秒)，保留最近n秒内的所有trades，默认60秒
        """
        self.ws_url = "wss://api-pub.bitfinex.com/ws/2"
        self.ws: Optional[Any] = None

        # 数据缓存: {symbol: {'orderbook': {bids, asks, timestamp}, 'trades': deque}}
        self.cache: Dict[str, Dict[str, Any]] = {}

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

    async def connect(self, max_retries=3):
        """建立WebSocket连接"""
        # 重连时清理旧的频道映射，防止积累
        self.channel_map.clear()
        
        for attempt in range(max_retries):
            try:
                # 增加连接超时时间
                self.ws = await asyncio.wait_for(
                    websockets.connect(
                        self.ws_url,
                        ping_interval=20,
                        ping_timeout=10,
                        close_timeout=1,
                        max_size=2**20,  # 1MB max message size
                        compression=None  # 禁用压缩
                    ),
                    timeout=15  # 15秒连接超时
                )
                self.logger.info("Bitfinex WebSocket连接成功")
                return
            except Exception as e:
                self.logger.warning(f"连接尝试 {attempt + 1}/{max_retries} 失败: {e}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(2 ** attempt)  # 指数退避
                else:
                    self.logger.error("所有连接尝试均失败")
                    raise

    async def subscribe(self, asset: str, market_type="perp"):
        """订阅数据
        
        Args:
            asset: 资产名称，如 'BTC'
            market_type: 'perp' (永续合约) 或 'spot' (现货)
        """
        if market_type == "spot":
            # 现货市场: tBTCUSD, tETHUSD 等
            symbol = f"t{asset.upper()}USD"
        else:
            # 永续合约: tBTCF0:USTF0
            symbol = f"t{asset.upper()}F0:USTF0"

        if symbol in self.subscribed:
            return

        if not self.ws:
            await self.connect()

        # 初始化缓存
        if symbol not in self.cache:
            self.cache[symbol] = {
                'orderbook': None,
                'trades': deque()  # 使用deque实现高效的时间窗口缓存
            }

        try:
            # 订阅orderbook
            book_msg = {
                "event": "subscribe",
                "channel": "book",
                "symbol": symbol,
                "prec": "P0",
                "freq": "F0",
                "len": 25
            }
            await self.ws.send(json.dumps(book_msg))

            # 订阅trades
            trades_msg = {
                "event": "subscribe",
                "channel": "trades",
                "symbol": symbol
            }
            await self.ws.send(json.dumps(trades_msg))

            # 等待订阅确认
            await asyncio.sleep(1)

            self.subscribed[symbol] = True
            self.logger.info(f"订阅请求发送: {symbol}")

            # 启动消息处理
            if not hasattr(self, '_message_task') or self._message_task.done():
                self._message_task = asyncio.create_task(self._handle_messages())

        except Exception as e:
            self.logger.error(f"订阅失败: {e}")
            raise

    async def _handle_messages(self):
        """处理WebSocket消息"""
        try:
            async for message in self.ws:
                try:
                    data = json.loads(message)

                    # 订阅确认
                    if isinstance(data, dict) and data.get('event') == 'subscribed':
                        chan_id = data.get('chanId')
                        chan_name = data.get('channel')
                        symbol = data.get('symbol')
                        if chan_id and symbol:
                            # 确定频道类型
                            channel_type = chan_name  # 'book' 或 'trades'
                            self.channel_map[chan_id] = (symbol, channel_type)
                            self.logger.info(f"订阅确认: 频道{channel_type} ({chan_id}) -> {symbol}")
                        continue

                    # 数据消息
                    if isinstance(data, list) and len(data) > 1:
                        chan_id = data[0]

                        # 通过频道ID查找频道类型和symbol
                        channel_info = self.channel_map.get(chan_id)
                        if not channel_info:
                            continue

                        symbol, channel_type = channel_info

                        # 根据频道类型处理数据
                        if channel_type == 'book':
                            # Orderbook数据
                            if isinstance(data[1], list) and len(data[1]) > 0:
                                if isinstance(data[1][0], list):
                                    # 快照数据
                                    await self._handle_orderbook_snapshot(chan_id, data[1])
                                else:
                                    # 更新数据
                                    await self._handle_orderbook_update(chan_id, data[1])

                        elif channel_type == 'trades':
                            # Trades数据
                            if len(data) >= 3 and data[1] in ['te', 'tu']:
                                # 实时交易数据更新
                                await self._handle_trades_update(chan_id, data)
                            elif isinstance(data[1], list) and len(data[1]) > 0:
                                # 快照数据
                                await self._handle_trades_snapshot(chan_id, data[1])

                except Exception as e:
                    self.logger.error(f"消息处理错误: {e}")

        except Exception as e:
            self.logger.error(f"消息循环错误: {e}")

    async def _handle_orderbook_snapshot(self, chan_id: int, data: List[List[float]]):
        """处理orderbook快照"""
        symbol = self._find_symbol_by_chan_id(chan_id)
        if not symbol:
            return

        bids = []
        asks = []

        for item in data:
            price, count, amount = item[0], item[1], item[2]

            if count > 0:  # 有数据
                if amount > 0:  # 买单
                    bids.append([price, amount, int(count)])
                else:  # 卖单
                    asks.append([price, abs(amount), int(count)])

        # 排序
        bids.sort(key=lambda x: x[0], reverse=True)
        asks.sort(key=lambda x: x[0])

        self.cache[symbol]['orderbook'] = {
            'bids': bids[:25],
            'asks': asks[:25],
            'timestamp': time.time()
        }
        # 记录推送时间并更新间隔统计
        self._record_orderbook_push()

    async def _handle_orderbook_update(self, chan_id: int, data: List[float]):
        """处理orderbook更新

        Bitfinex orderbook 更新格式: [PRICE, COUNT, AMOUNT]
        - COUNT > 0: 该价格档有订单，AMOUNT > 0 是买单，AMOUNT < 0 是卖单
        - COUNT = 0: 该价格档已清空，需要删除。此时 AMOUNT 表示之前是买单(>0)还是卖单(<0)
        """
        symbol = self._find_symbol_by_chan_id(chan_id)
        if not symbol or not self.cache[symbol]['orderbook']:
            return

        price, count, amount = data[0], data[1], data[2]

        if count == 0:
            # 删除价格档: amount 的符号告诉我们要从 bids 还是 asks 删除
            if amount > 0:
                self._remove_price_level(symbol, 'bids', price)
            else:
                self._remove_price_level(symbol, 'asks', price)
        else:
            # 更新/添加价格档
            if amount > 0:  # 买单
                self._update_price_level(symbol, 'bids', price, amount, int(count))
            else:  # 卖单
                self._update_price_level(symbol, 'asks', price, abs(amount), int(count))

        self.cache[symbol]['orderbook']['timestamp'] = time.time()
        # 记录推送时间并更新间隔统计
        self._record_orderbook_push()

    async def _handle_trades_snapshot(self, chan_id: int, data: List[List[Any]]):
        """处理trades快照

        注意: Bitfinex API 返回的快照数据是按时间戳降序排列的（最新在前），
        需要反转顺序后再添加到 deque，使得 deque 中数据按时间升序排列（最旧在前）。
        """
        symbol = self._find_symbol_by_chan_id(chan_id)
        if not symbol:
            return

        # 清空并重新填充trades缓存
        trades_deque = self.cache[symbol]['trades']
        trades_deque.clear()

        # 计算时间窗口截止时间(毫秒)
        cutoff_ms = time.time() * 1000 - self.trades_window * 1000

        # 反转数据顺序：Bitfinex 快照是降序的，我们需要升序（最旧在前）
        for item in reversed(data):
            trade_id, timestamp, amount, price = item
            # 只添加时间窗口内的trades
            if timestamp >= cutoff_ms:
                trades_deque.append({
                    'id': trade_id,
                    'timestamp': timestamp,
                    'amount': amount,
                    'price': price,
                    'side': 'buy' if amount > 0 else 'sell'
                })

    async def _handle_trades_update(self, chan_id: int, data: List[Any]):
        """处理trades更新"""
        symbol = self._find_symbol_by_chan_id(chan_id)
        if not symbol:
            return

        trade_id, timestamp, amount, price = data[2]
        trade = {
            'id': trade_id,
            'timestamp': timestamp,
            'amount': amount,
            'price': price,
            'side': 'buy' if amount > 0 else 'sell'
        }

        trades_deque = self.cache[symbol]['trades']
        trades_deque.append(trade)  # O(1)
        # 记录推送时间并更新间隔统计
        self._record_trades_push()

        # 清理过期trades - O(k) 其中k是过期数量
        self._cleanup_expired_trades(symbol)

    def _update_price_level(self, symbol: str, side: str, price: float, amount: float, count: int):
        """更新价格档位

        Args:
            symbol: 交易对
            side: 'bids' 或 'asks'
            price: 价格
            amount: 数量
            count: 该价格档的订单数量
        """
        orderbook = self.cache[symbol]['orderbook']
        prices = orderbook[side]

        # 查找并更新或插入价格档
        for i, item in enumerate(prices):
            p = item[0]
            if p == price:
                if amount > 0:
                    prices[i] = [price, amount, count]
                else:
                    prices.pop(i)
                return
            elif (side == 'bids' and p < price) or (side == 'asks' and p > price):
                prices.insert(i, [price, amount, count])
                return

        if amount > 0:
            prices.append([price, amount, count])

        # 保持排序
        if side == 'bids':
            prices.sort(key=lambda x: x[0], reverse=True)
        else:
            prices.sort(key=lambda x: x[0])

        # 保持25档
        orderbook[side] = prices[:25]

    def _remove_price_level(self, symbol: str, side: str, price: float):
        """删除指定价格档位"""
        orderbook = self.cache[symbol]['orderbook']
        prices = orderbook[side]

        for i, item in enumerate(prices):
            if item[0] == price:
                prices.pop(i)
                return

    def _find_symbol_by_chan_id(self, chan_id: int) -> Optional[str]:
        """根据频道ID查找symbol"""
        channel_info = self.channel_map.get(chan_id)
        return channel_info[0] if channel_info else None

    def _cleanup_expired_trades(self, symbol: str) -> None:
        """清理过期的trades数据

        使用deque.popleft()从队列头部移除过期数据，每次popleft是O(1)操作
        总体复杂度O(k)，k是过期trades数量
        """
        trades_deque = self.cache[symbol]['trades']
        # 计算时间窗口截止时间(毫秒，因为Bitfinex的timestamp是毫秒)
        cutoff_ms = time.time() * 1000 - self.trades_window * 1000

        # 从队列头部移除过期数据
        while trades_deque and trades_deque[0]['timestamp'] < cutoff_ms:
            trades_deque.popleft()  # O(1)

    # 间隔统计的最小阈值（秒），低于此值的间隔不计入min/max统计
    # 过滤掉 snapshot 与首个 update 几乎同时到达等异常情况
    _MIN_INTERVAL_THRESHOLD = 0.001  # 1ms

    def _record_orderbook_push(self) -> None:
        """记录orderbook推送时间并更新间隔统计"""
        now = time.time()
        if self._orderbook_push_times:
            interval = now - self._orderbook_push_times[-1]
            # 只有超过阈值的间隔才计入 min/max 统计
            if interval >= self._MIN_INTERVAL_THRESHOLD:
                self._orderbook_min_interval = min(self._orderbook_min_interval, interval)
                self._orderbook_max_interval = max(self._orderbook_max_interval, interval)
        self._orderbook_push_times.append(now)

    def _record_trades_push(self) -> None:
        """记录trades推送时间并更新间隔统计"""
        now = time.time()
        if self._trades_push_times:
            interval = now - self._trades_push_times[-1]
            # 只有超过阈值的间隔才计入 min/max 统计
            if interval >= self._MIN_INTERVAL_THRESHOLD:
                self._trades_min_interval = min(self._trades_min_interval, interval)
                self._trades_max_interval = max(self._trades_max_interval, interval)
        self._trades_push_times.append(now)

    async def get_orderbook(self, asset: str, market_type="perp") -> Dict[str, List[List[float]]]:
        """获取orderbook数据"""
        if market_type == "spot":
            symbol = f"t{asset.upper()}USD"
        else:
            symbol = f"t{asset.upper()}F0:USTF0"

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
        if market_type == "spot":
            symbol = f"t{asset.upper()}USD"
        else:
            symbol = f"t{asset.upper()}F0:USTF0"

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
        if market_type == "spot":
            symbol = f"t{asset.upper()}USD"
        else:
            symbol = f"t{asset.upper()}F0:USTF0"

        if symbol not in self.cache:
            return False

        orderbook = self.cache[symbol]['orderbook']
        if not orderbook:
            return False

        current_time = time.time()
        return current_time - orderbook.get('timestamp', 0) <= self.cache_threshold

    def get_push_stats(self) -> Dict[str, Any]:
        """获取推送统计信息

        注意: 平均间隔基于最近 _stats_window_size 条记录（默认1000条）计算，
        最长/最短间隔是自启动或重置以来的全局统计。

        Returns:
            包含orderbook和trades推送统计的字典:
            - orderbook_avg_interval: orderbook平均推送间隔(秒)
            - orderbook_min_interval: orderbook最短推送间隔(秒)
            - orderbook_max_interval: orderbook最长推送间隔(秒)
            - trades_avg_interval: trades平均推送间隔(秒)
            - trades_min_interval: trades最短推送间隔(秒)
            - trades_max_interval: trades最长推送间隔(秒)
        """
        stats = {
            'orderbook_avg_interval': 0.0,
            'orderbook_min_interval': self._orderbook_min_interval if self._orderbook_min_interval != float('inf') else 0.0,
            'orderbook_max_interval': self._orderbook_max_interval,
            'trades_avg_interval': 0.0,
            'trades_min_interval': self._trades_min_interval if self._trades_min_interval != float('inf') else 0.0,
            'trades_max_interval': self._trades_max_interval
        }

        # 计算orderbook平均间隔: (最新时间 - 最旧时间) / (次数 - 1)
        if len(self._orderbook_push_times) >= 2:
            time_span = self._orderbook_push_times[-1] - self._orderbook_push_times[0]
            stats['orderbook_avg_interval'] = time_span / (len(self._orderbook_push_times) - 1)

        # 计算trades平均间隔
        if len(self._trades_push_times) >= 2:
            time_span = self._trades_push_times[-1] - self._trades_push_times[0]
            stats['trades_avg_interval'] = time_span / (len(self._trades_push_times) - 1)

        return stats

    def reset_push_stats(self) -> None:
        """重置推送统计"""
        self._orderbook_push_times.clear()
        self._trades_push_times.clear()
        self._orderbook_min_interval = float('inf')
        self._orderbook_max_interval = 0.0
        self._trades_min_interval = float('inf')
        self._trades_max_interval = 0.0

    async def close(self):
        """关闭连接"""
        try:
            if self.ws:
                await self.ws.close()
                self.ws = None
            self.subscribed.clear()
            self.cache.clear()
            self.channel_map.clear()
            self.reset_push_stats()
            self.logger.info("Bitfinex连接已关闭")
        except Exception as e:
            self.logger.error(f"关闭连接时出错: {e}")


async def test():
    """测试适配器"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    adapter = BitfinexAdapter()

    try:
        await adapter.subscribe("BTC")

        # 等待数据接收
        await asyncio.sleep(5)

        # 获取orderbook
        orderbook = await adapter.get_orderbook("BTC")
        print(f"Orderbook: {len(orderbook['bids'])} bids, {len(orderbook['asks'])} asks")

        # 获取trades
        trades = await adapter.get_trades("BTC")
        print(f"Trades: {len(trades)} trades")

        # 获取最优价格
        ask, bid = await adapter.get_best_prices("BTC")
        print(f"Best: Ask={ask}, Bid={bid}, Spread={ask-bid}")

    except Exception as e:
        print(f"测试失败: {e}")
    finally:
        await adapter.close()


if __name__ == "__main__":
    asyncio.run(test())