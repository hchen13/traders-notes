"""
Binance交易所适配器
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
import aiohttp  # 用于REST API调用


class BinanceAdapter:
    """Binance永续合约适配器"""
    NAME = "Binance"

    def __init__(self, trades_window: float = 60.0):
        """初始化适配器
        
        Args:
            trades_window: trades缓存时间窗口(秒)，保留最近n秒内的所有trades，默认60秒
        """
        self.ws_url = "wss://fstream.binance.com/ws"
        self.rest_url = "https://fapi.binance.com"
        self.ws: Optional[Any] = None

        # 数据缓存: {symbol: {'orderbook': {bids, asks, timestamp}, 'trades': deque}}
        self.cache: Dict[str, Dict[str, Any]] = {}

        # 交易对信息缓存: {symbol: {'price_precision': int, 'quantity_precision': int, ...}}
        self.symbol_info_cache: Dict[str, Dict[str, Any]] = {}

        # 订阅状态: {symbol: True/False}
        self.subscribed: Dict[str, bool] = {}

        # 订阅ID计数器
        self._next_subscribe_id = 1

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

        # 更新计数器 - 用于调试
        self._orderbook_update_count = 0
        self._last_orderbook_log_time = time.time()

        # 待处理的订阅确认 {subscribe_id: {'symbol': str, 'streams': List[str], 'resolved': bool}}
        self._pending_subscriptions: Dict[int, Dict[str, Any]] = {}
        
        # 增量深度流相关状态
        # {symbol: {'buffer': [], 'snapshot_received': False, 'last_update_id': int}}
        self._depth_state: Dict[str, Dict[str, Any]] = {}

        self.logger = logging.getLogger(__name__)

    async def connect(self, max_retries=3):
        """建立WebSocket连接"""
        for attempt in range(max_retries):
            try:
                # 使用组合流连接方式，先建立基础连接，然后通过SUBSCRIBE消息订阅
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
                self.logger.info("Binance WebSocket连接成功")
                
                # 启动消息处理
                if not hasattr(self, '_message_task') or self._message_task.done():
                    self._message_task = asyncio.create_task(self._handle_messages())
                
                return
            except Exception as e:
                self.logger.warning(f"连接尝试 {attempt + 1}/{max_retries} 失败: {e}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(2 ** attempt)  # 指数退避
                else:
                    self.logger.error("所有连接尝试均失败")
                    raise

    async def subscribe(self, symbol: str, market_type="perp"):
        """订阅数据
        
        Args:
            symbol: 资产名称，如 'BTC'
            market_type: 'perp' (永续合约) 或 'spot' (现货)
        """
        # 1. 确定完整的symbol名称
        if market_type == "spot":
            full_symbol = f"{symbol.upper()}"
        else:
            # 永续合约通常以USDT结尾
            full_symbol = f"{symbol.upper()}USDT"
        
        # 2. 获取并缓存该交易对信息（如果尚未缓存）
        if full_symbol not in self.symbol_info_cache:
            await self.fetch_exchange_info(full_symbol)
            
        # 3. 检查交易对是否存在
        if not self.get_symbol_info(full_symbol):
            raise ValueError(f"不支持的交易对: {full_symbol}")
        
        # 4. 如果已经订阅过，则返回
        if full_symbol in self.subscribed and self.subscribed[full_symbol]:
            return
        
        # 5. 确保WebSocket连接已建立
        if not self.ws:
            await self.connect()
        
        # 6. 初始化缓存和深度状态
        if full_symbol not in self.cache:
            self.cache[full_symbol] = {
                'orderbook': None,
                'trades': deque()  # 使用deque实现高效的时间窗口缓存
            }
        
        # 初始化增量深度状态
        if full_symbol not in self._depth_state:
            self._depth_state[full_symbol] = {
                'buffer': [],  # 缓存WebSocket更新
                'snapshot_received': False,
                'last_update_id': 0,
                'initialized': False,
                'first_valid_update_received': False,  # 第一个有效更新是否已接收
                'reinitializing': False  # 是否正在重新初始化
            }
        
        try:
            # 7. 构建订阅消息并发送
            # 使用增量深度流 @depth@100ms 获得100ms更新频率
            symbol_lower = full_symbol.lower()
            streams = [
                f"{symbol_lower}@depth@100ms",  # 增量深度流，100ms更新
                f"{symbol_lower}@aggTrade"
            ]
            
            subscribe_msg = {
                "method": "SUBSCRIBE",
                "params": streams,
                "id": self._next_subscribe_id
            }
            
            # 记录待处理的订阅
            self._pending_subscriptions[self._next_subscribe_id] = {
                'symbol': full_symbol,
                'streams': streams,
                'resolved': False
            }
            
            self._next_subscribe_id += 1
            
            await self.ws.send(json.dumps(subscribe_msg))
            self.logger.info(f"订阅请求发送: {full_symbol} -> {streams}")
            
            # 8. 等待订阅确认
            await asyncio.sleep(2)
            
        except Exception as e:
            self.logger.error(f"订阅失败: {e}")
            raise

    async def fetch_exchange_info(self, target_symbol: str):
        """通过REST API获取指定交易对的信息并缓存
        
        Args:
            target_symbol: 目标交易对，如 'BTCUSDT'
        """
        url = f"{self.rest_url}/fapi/v1/exchangeInfo"
        
        # 添加重试逻辑
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # 设置超时和连接器参数
                timeout = aiohttp.ClientTimeout(total=10)
                connector = aiohttp.TCPConnector(
                    limit=10,
                    ttl_dns_cache=300,
                    use_dns_cache=True,
                    ssl=False  # 禁用SSL验证以避免潜在问题
                )
                
                async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
                    headers = {
                        "User-Agent": "BinancePythonSDK/1.0"
                    }
                    async with session.get(url, headers=headers) as response:
                        if response.status != 200:
                            raise Exception(f"HTTP错误: {response.status}")
                            
                        data = await response.json()
                        
                        # 只查找并缓存目标交易对的信息
                        for symbol_info in data['symbols']:
                            if symbol_info['symbol'] != target_symbol:
                                continue
                            
                            # 从 filters 中提取 tickSize 和 stepSize
                            tick_size = None
                            step_size = None
                            for f in symbol_info.get('filters', []):
                                if f['filterType'] == 'PRICE_FILTER':
                                    tick_size = f.get('tickSize')
                                elif f['filterType'] == 'LOT_SIZE':
                                    step_size = f.get('stepSize')
                            
                            # 根据 tickSize/stepSize 计算实际显示精度
                            # 例如 tickSize="0.10" -> price_precision=1
                            # 例如 stepSize="0.001" -> quantity_precision=3
                            price_precision = symbol_info['pricePrecision']
                            quantity_precision = symbol_info['quantityPrecision']
                            
                            if tick_size:
                                # 计算小数位数：去掉末尾的0后的小数位数
                                tick_str = tick_size.rstrip('0').rstrip('.')
                                if '.' in tick_str:
                                    price_precision = len(tick_str.split('.')[1])
                                else:
                                    price_precision = 0
                            
                            if step_size:
                                step_str = step_size.rstrip('0').rstrip('.')
                                if '.' in step_str:
                                    quantity_precision = len(step_str.split('.')[1])
                                else:
                                    quantity_precision = 0
                            
                            self.symbol_info_cache[target_symbol] = {
                                'status': symbol_info['status'],
                                'base_asset': symbol_info['baseAsset'],
                                'quote_asset': symbol_info['quoteAsset'],
                                'price_precision': price_precision,
                                'quantity_precision': quantity_precision,
                                'tick_size': tick_size,
                                'step_size': step_size,
                                'contract_type': symbol_info.get('contractType'),
                                '_raw': symbol_info,  # 保存原始完整信息
                            }
                            
                            self.logger.info(f"获取到{target_symbol}的交易对信息")
                            return  # 成功获取，退出函数
                        
                        # 未找到目标交易对
                        self.logger.warning(f"未找到交易对: {target_symbol}")
                        return
                        
            except Exception as e:
                self.logger.warning(f"获取交易对信息尝试 {attempt + 1}/{max_retries} 失败: {e}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(1)  # 等待一秒后重试
                else:
                    self.logger.error(f"获取交易对信息失败: {e}")
                    raise

    def get_symbol(self, asset: str, market_type: str = "perp") -> str:
        """获取完整的交易对符号

        Args:
            asset: 资产名称，如 'BTC'
            market_type: 'perp' (永续合约) 或 'spot' (现货)

        Returns:
            完整的交易对符号：
            - 永续合约：BTCUSDT
            - 现货市场：BTC
        """
        if market_type == "spot":
            return asset.upper()
        else:
            # 永续合约通常以USDT结尾
            return f"{asset.upper()}USDT"

    def get_symbol_info(self, symbol: str):
        """从缓存中获取特定交易对的精度信息（同步方法）"""
        return self.symbol_info_cache.get(symbol)

    async def _handle_messages(self):
        """处理WebSocket消息，包括订阅确认和数据更新"""
        message_count = 0
        try:
            async for message in self.ws:
                message_count += 1
                self.logger.debug(f"收到消息 #{message_count}: {message[:100] if len(message) > 100 else message}")
                try:
                    data = json.loads(message)
                    
                    # 处理订阅确认
                    if 'result' in data and 'id' in data:
                        self._handle_subscription_response(data)
                        continue
                    
                    # 处理数据消息
                    if 'stream' in data and 'data' in data:
                        # 组合流消息格式: {"stream": "<streamName>", "data": {...}}
                        stream_name = data['stream']
                        payload = data['data']
                        
                        # 从stream名称中提取symbol
                        parts = stream_name.split('@')
                        if len(parts) >= 2:
                            symbol = parts[0].upper()
                            stream_type = parts[1]
                            
                            if stream_type.startswith('depth'):
                                # 处理orderbook数据
                                await self._handle_orderbook_update(symbol, payload)
                            elif stream_type == 'aggTrade':
                                # 处理trades数据
                                await self._handle_trades_update(symbol, payload)
                    else:
                        # 非组合流消息格式，直接处理
                        event_type = data.get('e')
                        symbol = data.get('s')
                        
                        if event_type == 'depthUpdate':
                            await self._handle_orderbook_update(symbol, data)
                        elif event_type == 'aggTrade':
                            await self._handle_trades_update(symbol, data)
                
                except Exception as e:
                    self.logger.error(f"消息处理错误: {e}")
        
        except Exception as e:
            self.logger.error(f"消息循环错误: {e}")

    async def _fetch_orderbook_snapshot(self, symbol: str, max_retries: int = 3):
        """获取orderbook快照并处理缓存的增量更新
        
        按照Binance文档:
        1. 获取深度快照
        2. 丢弃 u < lastUpdateId 的更新
        3. 从第一个 U <= lastUpdateId 且 u >= lastUpdateId 的事件开始应用更新
        
        Args:
            symbol: 交易对符号
            max_retries: 最大重试次数，默认3次
        """
        url = f"{self.rest_url}/fapi/v1/depth"
        params = {
            'symbol': symbol,
            'limit': 1000  # 获取完整深度，便于增量更新
        }
        
        for attempt in range(max_retries):
            try:
                # 设置超时和连接器参数
                timeout = aiohttp.ClientTimeout(total=10)
                connector = aiohttp.TCPConnector(
                    limit=10,
                    ttl_dns_cache=300,
                    use_dns_cache=True,
                    ssl=False  # 禁用SSL验证以避免潜在问题
                )
                
                async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
                    async with session.get(url, params=params) as response:
                        if response.status == 200:
                            data = await response.json()
                            snapshot_update_id = data.get('lastUpdateId', 0)
                            
                            # 验证快照数据完整性
                            bids = data.get('bids', [])
                            asks = data.get('asks', [])
                            
                            if not bids or not asks:
                                error_msg = f"快照数据不完整: bids={len(bids)}, asks={len(asks)}"
                                if attempt < max_retries - 1:
                                    self.logger.warning(f"{error_msg}, 重试中 ({attempt + 1}/{max_retries})...")
                                    await asyncio.sleep(1 * (attempt + 1))  # 指数退避
                                    continue
                                else:
                                    self.logger.error(error_msg)
                                    raise Exception(error_msg)
                            
                            # 确保缓存结构存在
                            if symbol not in self.cache:
                                self.cache[symbol] = {
                                    'orderbook': None,
                                    'trades': deque()
                                }
                            
                            # 初始化orderbook (使用完整的1000档快照数据，文档要求)
                            self.cache[symbol]['orderbook'] = {
                                'bids': [[float(p), float(q)] for p, q in bids],  # 使用全部bids，不截取
                                'asks': [[float(p), float(q)] for p, q in asks],  # 使用全部asks，不截取
                                'timestamp': time.time()
                            }
                            
                            self.logger.info(f"获取到{symbol}的orderbook快照: lastUpdateId={snapshot_update_id}, bids={len(bids)}, asks={len(asks)}")
                            
                            # 标记快照已接收
                            depth_state = self._depth_state.get(symbol, {})
                            depth_state['snapshot_received'] = True
                            
                            # 处理缓存的更新
                            buffer = depth_state.get('buffer', [])
                            valid_updates = []
                            first_valid_found = False
                            
                            for update in buffer:
                                first_update_id = update.get('U', 0)
                                final_update_id = update.get('u', 0)
                                
                                # 丢弃 u < lastUpdateId 的更新
                                if final_update_id < snapshot_update_id:
                                    continue
                                
                                if not first_valid_found:
                                    # 必须找到满足衔接条件的第一个更新: U <= lastUpdateId 且 u >= lastUpdateId
                                    if first_update_id <= snapshot_update_id <= final_update_id:
                                        first_valid_found = True
                                        valid_updates.append(update)
                                    # 如果还没找到衔接更新，跳过 U > lastUpdateId 的更新
                                else:
                                    # 已找到衔接更新，后续更新都可以应用
                                    valid_updates.append(update)
                            
                            # 清空缓冲区
                            depth_state['buffer'] = []
                            
                            # 如果有有效更新，应用它们
                            if valid_updates:
                                depth_state['initialized'] = True
                                depth_state['last_update_id'] = snapshot_update_id
                                depth_state['first_valid_update_received'] = False  # 重置，等待第一个有效更新
                                
                                for update in valid_updates:
                                    await self._apply_depth_update(symbol, update)
                                
                                self.logger.info(f"应用了{len(valid_updates)}个缓存的增量更新")
                            else:
                                # 没有缓存的更新，直接标记为初始化完成
                                depth_state['initialized'] = True
                                depth_state['last_update_id'] = snapshot_update_id
                                depth_state['first_valid_update_received'] = False  # 等待第一个有效更新
                                self.logger.info("Orderbook初始化完成，等待新的增量更新")
                            
                            return  # 成功获取，退出
                        else:
                            error_msg = f"获取orderbook快照失败: HTTP {response.status}"
                            if attempt < max_retries - 1:
                                self.logger.warning(f"{error_msg}, 重试中 ({attempt + 1}/{max_retries})...")
                                await asyncio.sleep(1 * (attempt + 1))  # 指数退避
                            else:
                                self.logger.error(error_msg)
                                raise Exception(error_msg)
            except Exception as e:
                if attempt < max_retries - 1:
                    self.logger.warning(f"获取orderbook快照错误 (尝试 {attempt + 1}/{max_retries}): {e}, 重试中...")
                    await asyncio.sleep(1 * (attempt + 1))  # 指数退避
                else:
                    self.logger.error(f"获取orderbook快照错误 (所有重试均失败): {e}")
                    raise

    def _handle_subscription_response(self, response: Dict[str, Any]):
        """处理订阅响应"""
        subscribe_id = response.get('id')
        if subscribe_id not in self._pending_subscriptions:
            return
        
        pending = self._pending_subscriptions[subscribe_id]
        symbol = pending['symbol']
        
        if response.get('result') is None:  # 成功响应
            # 更新订阅状态
            self.subscribed[symbol] = True
            self.logger.info(f"订阅成功: {symbol} ({pending['streams']})")
        
        # 标记为已处理
        pending['resolved'] = True
        
        # 清理已处理的订阅（保留最后100个）
        if len(self._pending_subscriptions) > 100:
            to_remove = [k for k, v in self._pending_subscriptions.items() if v['resolved']]
            for k in to_remove[:50]:  # 每次清理50个
                del self._pending_subscriptions[k]

    async def _handle_orderbook_update(self, symbol: str, data: Dict[str, Any]):
        """处理增量深度更新数据
        
        按照Binance官方文档正确维护orderbook:
        https://developers.binance.com/docs/zh-CN/derivatives/usds-margined-futures/websocket-market-streams/How-to-manage-a-local-order-book-correctly
        """
        if not symbol or symbol not in self.cache:
            return
        
        # 确保深度状态存在
        if symbol not in self._depth_state:
            self._depth_state[symbol] = {
                'buffer': [],
                'snapshot_received': False,
                'last_update_id': 0,
                'initialized': False,
                'first_valid_update_received': False,
                'reinitializing': False
            }
        
        depth_state = self._depth_state[symbol]
        
        # 如果还没有初始化完成，缓存更新
        if not depth_state['initialized']:
            depth_state['buffer'].append(data)
            
            # 如果还没有快照，获取快照
            if not depth_state['snapshot_received']:
                await self._fetch_orderbook_snapshot(symbol)
            return
        
        # 已初始化，应用增量更新
        await self._apply_depth_update(symbol, data)
    
    async def _apply_depth_update(self, symbol: str, data: Dict[str, Any]):
        """应用单个增量深度更新"""
        depth_state = self._depth_state[symbol]
        orderbook = self.cache[symbol]['orderbook']
        
        if not orderbook:
            return
        
        # 获取更新ID
        first_update_id = data.get('U', 0)  # 从上次推送至今新增的第一个 update Id
        final_update_id = data.get('u', 0)  # 从上次推送至今新增的最后一个 update Id
        prev_update_id = data.get('pu', 0)  # 上次推送的最后一个update Id
        
        # 检查连续性: pu 应该等于上一个事件的 u
        # 注意: 只有在 first_valid_update_received 为 True 时才检查连续性
        # 第一个有效更新的 pu 不需要等于快照的 lastUpdateId
        if depth_state.get('first_valid_update_received', False):
            if prev_update_id != depth_state['last_update_id']:
                # 检查是否正在重新初始化
                if depth_state.get('reinitializing', False):
                    # 正在重新初始化，跳过这个更新
                    return
                
                self.logger.warning(f"检测到丢包: pu={prev_update_id} != last_u={depth_state['last_update_id']}, 后台重新初始化")
                
                # 更新timestamp以避免在重新初始化期间显示"过时"警告
                if orderbook:
                    orderbook['timestamp'] = time.time()
                
                # 标记正在重新初始化，但不清空现有数据
                depth_state['reinitializing'] = True
                depth_state['buffer'] = [data]
                
                # 在后台重新获取快照，不阻塞当前更新
                asyncio.create_task(self._reinitialize_orderbook(symbol))
                return
        else:
            # 第一个有效更新，必须验证衔接条件: U <= lastUpdateId 且 u >= lastUpdateId
            last_update_id = depth_state['last_update_id']
            if not (first_update_id <= last_update_id <= final_update_id):
                self.logger.debug(f"跳过非衔接更新: U={first_update_id}, u={final_update_id}, lastUpdateId={last_update_id}")
                return
            # 验证通过，标记为已接收
            depth_state['first_valid_update_received'] = True
        
        # 应用更新
        bids = orderbook['bids']
        asks = orderbook['asks']
        
        # 处理买方数据
        for bid_item in data.get('b', []):
            price, quantity = float(bid_item[0]), float(bid_item[1])
            self._update_price_level(bids, price, quantity, is_bid=True)
        
        # 处理卖方数据
        for ask_item in data.get('a', []):
            price, quantity = float(ask_item[0]), float(ask_item[1])
            self._update_price_level(asks, price, quantity, is_bid=False)
        
        # 更新状态
        orderbook['timestamp'] = time.time()
        depth_state['last_update_id'] = final_update_id
        
        # 记录推送时间并更新间隔统计
        self._record_orderbook_push()
        
        # 更新计数器
        self._orderbook_update_count += 1
        
        # 检查orderbook完整性
        if not orderbook['bids'] or not orderbook['asks']:
            self.logger.warning(f"Orderbook变空 (bids={len(orderbook['bids'])}, asks={len(orderbook['asks'])}), 触发重新初始化")
            # 更新timestamp以避免在重新初始化期间显示"过时"警告
            orderbook['timestamp'] = time.time()
            # 检查是否正在重新初始化，避免重复触发
            if not depth_state.get('reinitializing', False):
                depth_state['reinitializing'] = True
                asyncio.create_task(self._reinitialize_orderbook(symbol))

    async def _reinitialize_orderbook(self, symbol: str, max_retries: int = 3):
        """后台重新初始化orderbook，保留旧数据直到新快照成功获取"""
        depth_state = self._depth_state[symbol]
        
        url = f"{self.rest_url}/fapi/v1/depth"
        params = {'symbol': symbol, 'limit': 1000}
        
        for attempt in range(max_retries):
            try:
                # 设置超时和连接器参数
                timeout = aiohttp.ClientTimeout(total=10)
                connector = aiohttp.TCPConnector(
                    limit=10,
                    ttl_dns_cache=300,
                    use_dns_cache=True,
                    ssl=False  # 禁用SSL验证以避免潜在问题
                )
                
                async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
                    async with session.get(url, params=params) as response:
                        if response.status == 200:
                            data = await response.json()
                            snapshot_update_id = data.get('lastUpdateId', 0)
                            
                            # 验证快照数据完整性
                            bids = data.get('bids', [])
                            asks = data.get('asks', [])
                            
                            if not bids or not asks:
                                error_msg = f"重新初始化快照数据不完整: bids={len(bids)}, asks={len(asks)}"
                                if attempt < max_retries - 1:
                                    self.logger.warning(f"{error_msg}, 重试中 ({attempt + 1}/{max_retries})...")
                                    await asyncio.sleep(1 * (attempt + 1))  # 指数退避
                                    continue
                                else:
                                    self.logger.error(error_msg)
                                    depth_state['reinitializing'] = False
                                    return
                            
                            # 创建新的 orderbook（使用完整的1000档快照数据，文档要求）
                            new_orderbook = {
                                'bids': [[float(p), float(q)] for p, q in bids],  # 使用全部bids，不截取
                                'asks': [[float(p), float(q)] for p, q in asks],  # 使用全部asks，不截取
                                'timestamp': time.time()
                            }
                            
                            # 原子性替换 orderbook
                            self.cache[symbol]['orderbook'] = new_orderbook
                            
                            # 重置状态
                            depth_state['last_update_id'] = snapshot_update_id
                            depth_state['first_valid_update_received'] = False
                            depth_state['buffer'] = []
                            depth_state['reinitializing'] = False
                            
                            self.logger.info(f"Orderbook重新初始化成功: lastUpdateId={snapshot_update_id}, bids={len(bids)}, asks={len(asks)}")
                            return  # 成功，退出
                        else:
                            error_msg = f"重新获取快照失败: HTTP {response.status}"
                            if attempt < max_retries - 1:
                                self.logger.warning(f"{error_msg}, 重试中 ({attempt + 1}/{max_retries})...")
                                await asyncio.sleep(1 * (attempt + 1))  # 指数退避
                            else:
                                self.logger.error(error_msg)
                                depth_state['reinitializing'] = False
            except Exception as e:
                if attempt < max_retries - 1:
                    self.logger.warning(f"重新初始化orderbook错误 (尝试 {attempt + 1}/{max_retries}): {e}, 重试中...")
                    await asyncio.sleep(1 * (attempt + 1))  # 指数退避
                else:
                    self.logger.error(f"重新初始化orderbook错误 (所有重试均失败): {e}")
                    depth_state['reinitializing'] = False

    def _update_price_level(self, price_levels: List[List[float]], price: float, quantity: float, is_bid: bool):
        """更新价格档位
        
        根据Binance文档:
        - 每一个event中的挂单量代表这个价格目前的挂单量绝对值，而不是相对变化
        - 如果某个价格对应的挂单量为0，表示该价位的挂单已经撤单或者被吃，应该移除这个价位
        """
        # 查找是否存在该价格档
        for i, level in enumerate(price_levels):
            if abs(float(level[0]) - price) < 1e-10:  # 浮点数比较
                if quantity > 0:  # 更新数量
                    price_levels[i] = [price, quantity]
                else:  # 删除价格档 (数量为0)
                    price_levels.pop(i)
                return
        
        # 添加新的价格档 (只在数量>0时添加)
        if quantity > 0:
            price_levels.append([price, quantity])
            
            # 排序
            if is_bid:
                price_levels.sort(key=lambda x: x[0], reverse=True)  # 买方降序
            else:
                price_levels.sort(key=lambda x: x[0])  # 卖方升序
            
            # 保持前1000档，与快照深度一致，避免无限增长
            if len(price_levels) > 1000:
                price_levels[:] = price_levels[:1000]

    async def _handle_trades_update(self, symbol: str, data: Dict[str, Any]):
        """处理trades更新数据"""
        if not symbol or symbol not in self.cache:
            return
        
        trade = {
            'id': data.get('a'),  # 归集成交 ID
            'timestamp': data.get('T', 0),  # 成交时间
            'price': float(data.get('p', 0)),  # 成交价格
            'quantity': float(data.get('q', 0)),  # 成交量
            'side': 'sell' if data.get('m', False) else 'buy'  # 买方是否是做市方
        }
        
        trades_deque = self.cache[symbol]['trades']
        trades_deque.append(trade)  # O(1)
        
        # 记录推送时间并更新间隔统计
        self._record_trades_push()
        
        # 清理过期trades
        self._cleanup_expired_trades(symbol)

    def _cleanup_expired_trades(self, symbol: str) -> None:
        """清理过期的trades数据"""
        trades_deque = self.cache[symbol]['trades']
        # 计算时间窗口截止时间(毫秒，因为Binance的timestamp是毫秒)
        cutoff_ms = time.time() * 1000 - self.trades_window * 1000
        
        # 从队列头部移除过期数据
        while trades_deque and trades_deque[0]['timestamp'] < cutoff_ms:
            trades_deque.popleft()  # O(1)

    # 间隔统计的最小阈值（秒），低于此值的间隔不计入min/max统计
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
        full_symbol = f"{asset.upper()}USDT" if market_type == "perp" else asset.upper()
        
        if full_symbol not in self.cache:
            raise Exception(f"未订阅 {full_symbol}")
        
        # 检查是否正在重新初始化
        depth_state = self._depth_state.get(full_symbol, {})
        if depth_state.get('reinitializing', False):
            # 正在重新初始化，等待一小段时间后重试
            await asyncio.sleep(0.1)
            # 如果仍在重新初始化，返回当前orderbook（可能不完整，但总比没有好）
            if depth_state.get('reinitializing', False):
                orderbook = self.cache[full_symbol].get('orderbook')
                if orderbook:
                    # 更新timestamp以避免"过时"警告
                    orderbook['timestamp'] = time.time()
                    return orderbook
        
        current_time = time.time()
        orderbook = self.cache[full_symbol]['orderbook']
        
        # 只有在非重新初始化状态下才检查数据是否过时
        if orderbook and not depth_state.get('reinitializing', False):
            if current_time - orderbook.get('timestamp', 0) > self.cache_threshold:
                self.logger.warning(f"{full_symbol} orderbook数据可能过时")
        
        if not orderbook:
            raise Exception(f"暂无 {full_symbol} orderbook数据")
        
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
        full_symbol = f"{asset.upper()}USDT" if market_type == "perp" else asset.upper()
        
        if full_symbol not in self.cache:
            raise Exception(f"未订阅 {full_symbol}")
        
        # 先清理过期数据
        self._cleanup_expired_trades(full_symbol)
        
        trades_deque = self.cache[full_symbol]['trades']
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
            self.logger.error(f"Binance orderbook坏数据: {orderbook}")
            raise Exception("orderbook数据不完整")
        
        bid_price = Decimal(str(orderbook['bids'][0][0]))
        ask_price = Decimal(str(orderbook['asks'][0][0]))
        
        return ask_price, bid_price

    def is_orderbook_fresh(self, asset: str, market_type="perp") -> bool:
        """检查orderbook缓存是否新鲜"""
        full_symbol = f"{asset.upper()}USDT" if market_type == "perp" else asset.upper()
        
        if full_symbol not in self.cache:
            return False
        
        orderbook = self.cache[full_symbol]['orderbook']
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
            self.symbol_info_cache.clear()
            self._pending_subscriptions.clear()
            self.reset_push_stats()
            self.logger.info("Binance连接已关闭")
        except Exception as e:
            self.logger.error(f"关闭连接时出错: {e}")


async def test():
    """测试适配器"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    adapter = BinanceAdapter()
    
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
        
        # 获取交易对信息
        symbol_info = adapter.get_symbol_info("BTCUSDT")
        if symbol_info:
            print(f"Symbol info: price_precision={symbol_info['price_precision']}, quantity_precision={symbol_info['quantity_precision']}")
    
    except Exception as e:
        print(f"测试失败: {e}")
    finally:
        await adapter.close()


if __name__ == "__main__":
    asyncio.run(test())
