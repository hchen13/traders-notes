"""
WebSocket连接和消息处理模块
"""

import asyncio
import json
from collections import deque
from typing import Optional
import websockets


class WebSocketHandlerMixin:
    """WebSocket处理混入类"""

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
        # 使用 get_symbol 方法获取完整符号
        symbol = self.get_symbol(asset, market_type)

        if symbol in self.subscribed:
            return

        if not self.ws:
            await self.connect()

        # 获取并缓存交易对信息（如果尚未缓存）
        if symbol not in self.symbol_info_cache:
            await self.fetch_exchange_info(symbol)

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

    def _find_symbol_by_chan_id(self, chan_id: int) -> Optional[str]:
        """根据频道ID查找symbol

        这是一个通用方法，用于查找所有订阅频道对应的交易对信息，
        包括 orderbook、trades 以及未来可能订阅的其他频道。

        Args:
            chan_id: 频道ID

        Returns:
            交易对符号，如果找不到则返回 None
        """
        channel_info = self.channel_map.get(chan_id)
        return channel_info[0] if channel_info else None

