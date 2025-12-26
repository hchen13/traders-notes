"""
价格引擎模块
为套利策略提供来自两个交易所（Bitfinex和Binance）的价格数据，用于计算各种指标
"""

import asyncio
import logging
import time
from datetime import datetime
from typing import Optional, Dict, Any
from decimal import Decimal
import traceback
import numpy as np


class PriceFeedQueue:
    """价格数据队列，用于缓存历史价格数据"""
    
    def __init__(self, length: int):
        """
        初始化价格队列
        
        Args:
            length: 队列最大长度
        """
        self.length = length
        self.queue = []

    def push(self, item: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        向队列推送新数据项
        
        Args:
            item: 价格数据项
            
        Returns:
            被移除的旧数据项（如果队列已满）
        """
        dequeued = None
        if len(self.queue) >= self.length:
            dequeued = self.queue.pop(0)
        self.queue.append(item)
        return dequeued

    def __len__(self) -> int:
        return len(self.queue)

    def __iter__(self):
        return iter(self.queue)

    def __getitem__(self, item):
        return self.queue[item]


class PriceFeed:
    """价格数据源管理器，管理双交易所（Bitfinex和Binance）价格数据流"""
    
    def __init__(self, reference_adapter, target_adapter, asset: str, reference_market_type: str, target_market_type: str, buffer_size: int):
        """
        初始化价格数据源管理器
        
        Args:
            reference_adapter: 参考交易所适配器（Binance）
            target_adapter: 目标交易所适配器（Bitfinex）
            asset: 交易资产名称（如 'BTC'）
            buffer_size: 数据缓存大小，也是策略回看长度
        """
        self.asset = asset
        self.reference_adapter = reference_adapter
        self.target_adapter = target_adapter
        self.reference_market_type = reference_market_type
        self.target_market_type = target_market_type
        self.buffer_size = buffer_size
        
        # 创建双倍大小的队列以确保有足够的数据
        self.reference_queue = PriceFeedQueue(buffer_size * 2)
        self.target_queue = PriceFeedQueue(buffer_size * 2)
        
        # 日志记录器
        self.logger = logging.getLogger(__name__)
    
    @property
    def progress(self) -> float:
        """获取数据准备进度"""
        return min(len(self.reference_queue), len(self.target_queue)) / self.buffer_size
        
    @property
    def reference(self) -> np.ndarray:
        """获取参考交易所的公允价格数组"""
        prices = [item['fair_price'] for item in self.reference_queue]
        return np.array(prices, dtype=float)

    @property
    def target(self) -> np.ndarray:
        """获取目标交易所的公允价格数组"""
        prices = [item['fair_price'] for item in self.target_queue]
        return np.array(prices, dtype=float)

    @property
    def reference_bid(self) -> np.ndarray:
        """获取参考交易所的买一价数组"""
        bid_prices = [item['bid'] for item in self.reference_queue]
        return np.array(bid_prices, dtype=float)

    @property
    def target_bid(self) -> np.ndarray:
        """获取目标交易所的买一价数组"""
        bid_prices = [item['bid'] for item in self.target_queue]
        return np.array(bid_prices, dtype=float)

    @property
    def reference_ask(self) -> np.ndarray:
        """获取参考交易所的卖一价数组"""
        ask_prices = [item['ask'] for item in self.reference_queue]
        return np.array(ask_prices, dtype=float)

    @property
    def target_ask(self) -> np.ndarray:
        """获取目标交易所的卖一价数组"""
        ask_prices = [item['ask'] for item in self.target_queue]
        return np.array(ask_prices, dtype=float)

    @property
    def reference_spread(self) -> np.ndarray:
        """获取参考交易所的价差数组"""
        spreads = [item['spread'] for item in self.reference_queue]
        return np.array(spreads, dtype=float)

    @property
    def target_spread(self) -> np.ndarray:
        """获取目标交易所的价差数组"""
        spreads = [item['spread'] for item in self.target_queue]
        return np.array(spreads, dtype=float)

    def symbol(self, exchange: str) -> str:
        """获取交易所对应的交易对符号"""
        if exchange == 'reference':
            # 使用Binance适配器的get_symbol方法
            return self.reference_adapter.get_symbol(self.asset, self.reference_market_type)
        elif exchange == 'target':
            # 使用Bitfinex适配器的get_symbol方法
            return self.target_adapter.get_symbol(self.asset, self.target_market_type)
        else:
            raise ValueError(f"未知的交易所类型: {exchange}")

    async def retrieve_depth(self, adapter, exchange_name: str, market_type: str) -> Optional[Dict[str, Any]]:
        """
        从指定适配器获取深度数据
        
        Args:
            adapter: 交易所适配器实例
            exchange_name: 交易所名称（用于日志）
            market_type: 市场类型（"perp" 或 "spot"）
            
        Returns:
            标准化的深度数据字典，包含 ask, bid, fair_price, spread
        """
        try:
            # 调用适配器的 get_best_prices 方法获取最优价格
            # 两个适配器都返回 (ask, bid) 的统一顺序
            ask_price, bid_price = await adapter.get_best_prices(self.asset, market_type)

            # 转换为浮点数进行计算
            ask = float(ask_price)
            bid = float(bid_price)
            
            # 计算公允价格和价差
            fair_price = (ask + bid) / 2
            spread = (ask - bid) / fair_price if fair_price > 0 else 0
            
            return {
                "ask": ask,
                "bid": bid,
                "fair_price": fair_price,
                "spread": spread
            }
            
        except Exception as e:
            self.logger.error(f"从 {exchange_name} 获取深度数据失败: {e}")
            self.logger.error(traceback.format_exc())
            return None

    def save_depth(self, item: Dict[str, Any], event_time: datetime, exchange: str):
        """
        保存深度数据到对应的队列

        Args:
            item: 深度数据项
            event_time: 事件时间
            exchange: 交易所名称 ('reference' 或 'target')
        """
        if item is None:
            return

        try:
            # 添加时间戳到数据项
            item_with_time = item.copy()
            item_with_time['timestamp'] = event_time
            
            # 根据交易所类型选择对应的队列
            if exchange == 'reference':
                self.reference_queue.push(item_with_time)
                exchange_name = 'binance'  # 参考交易所使用Binance
            elif exchange == 'target':
                self.target_queue.push(item_with_time)
                exchange_name = 'bitfinex'  # 目标交易所使用Bitfinex
            else:
                self.logger.warning(f"未知的交易所类型: {exchange}")
                return

        except Exception as e:
            self.logger.error(f"保存深度数据失败: {e}")

    async def update_price(self, dt: datetime):
        """
        更新价格数据
        
        Args:
            dt: 当前时间戳
        """
        try:
            # 并发获取两个交易所的价格数据
            reference_task = self.retrieve_depth(self.reference_adapter, 'reference', self.reference_market_type)
            target_task = self.retrieve_depth(self.target_adapter, 'target', self.target_market_type)
            
            reference_data, target_data = await asyncio.gather(
                reference_task, target_task, return_exceptions=True
            )
            
            # 检查是否有任何异常
            reference_failed = isinstance(reference_data, Exception)
            target_failed = isinstance(target_data, Exception)
            
            if reference_failed:
                self.logger.error(f"参考交易所数据获取异常: {reference_data}")
            if target_failed:
                self.logger.error(f"目标交易所数据获取异常: {target_data}")
            
            # 只有当两个交易所的数据都成功获取时才保存数据，确保数据对齐
            if not reference_failed and not target_failed and reference_data and target_data:
                self.save_depth(reference_data, dt, 'reference')
                self.save_depth(target_data, dt, 'target')
            else:
                # 任一交易所数据获取失败时记录警告，舍弃本次更新
                if reference_failed or target_failed:
                    self.logger.warning("由于数据获取异常，舍弃本次价格更新以保持数据对齐")
                elif not reference_data:
                    self.logger.warning("参考交易所返回空数据，舍弃本次价格更新")
                elif not target_data:
                    self.logger.warning("目标交易所返回空数据，舍弃本次价格更新")
                
        except Exception as e:
            self.logger.error(f"更新价格数据失败: {e}")

    def ready(self) -> bool:
        """
        检查数据是否准备好进行策略计算
        
        Returns:
            True 如果两个队列都有足够的数据
        """
        reference_ready = len(self.reference_queue) > self.buffer_size
        target_ready = len(self.target_queue) > self.buffer_size
        return reference_ready and target_ready

    def get_trades_volume_sequence(self, trades_window_seconds: int = 60):
        """
        获取成交量序列

        Args:
            trades_window_seconds: 成交量统计时间窗口，默认60秒

        Returns:
            返回一个列表，包含每秒的成交量数据
            格式: [(timestamp1, volume1), (timestamp2, volume2), ...]
        """
        try:
            # 获取参考交易所的trades数据
            symbol = self.symbol('reference')
            if symbol not in self.reference_adapter.cache:
                return []

            trades_deque = self.reference_adapter.cache[symbol].get('trades')
            if not trades_deque:
                return []
                
            # 按时间戳分组，计算每秒的总成交量
            volume_by_second = {}
            current_time_ms = int(time.time() * 1000)
            cutoff_time_ms = current_time_ms - trades_window_seconds * 1000
            
            for trade in trades_deque:
                trade_time_ms = trade.get('timestamp', 0)
                if trade_time_ms < cutoff_time_ms:
                    continue
                    
                # 转换为秒级时间戳（向下取整）
                second_timestamp = int(trade_time_ms / 1000)
                volume = abs(trade.get('quantity', 0))
                
                if second_timestamp not in volume_by_second:
                    volume_by_second[second_timestamp] = 0
                volume_by_second[second_timestamp] += volume
            
            # 转换为有序列表
            return sorted([(ts, vol) for ts, vol in volume_by_second.items()])
            
        except Exception as e:
            self.logger.error(f"获取成交量序列失败: {e}")
            return []
    
    def get_trades_direction_stats(self):
        """
        获取交易方向统计
        
        Returns:
            返回一个字典，包含买入和卖出统计
            格式: {'buy_volume': x, 'sell_volume': y, 'buy_count': a, 'sell_count': b}
        """
        try:
            # 获取参考交易所的trades数据
            symbol = self.symbol('reference')
            if symbol not in self.reference_adapter.cache:
                return {'buy_volume': 0, 'sell_volume': 0, 'buy_count': 0, 'sell_count': 0}
                
            trades_deque = self.reference_adapter.cache[symbol].get('trades')
            if not trades_deque:
                return {'buy_volume': 0, 'sell_volume': 0, 'buy_count': 0, 'sell_count': 0}
            
            # 分别统计买入和卖出的总量和笔数
            buy_volume = 0
            sell_volume = 0
            buy_count = 0
            sell_count = 0
            
            for trade in trades_deque:
                side = trade.get('side', '').lower()
                quantity = abs(trade.get('quantity', 0))
                
                if side == 'buy':
                    buy_volume += quantity
                    buy_count += 1
                elif side == 'sell':
                    sell_volume += quantity
                    sell_count += 1
            
            return {
                'buy_volume': buy_volume,
                'sell_volume': sell_volume,
                'buy_count': buy_count,
                'sell_count': sell_count
            }
            
        except Exception as e:
            self.logger.error(f"获取交易方向统计失败: {e}")
            return {'buy_volume': 0, 'sell_volume': 0, 'buy_count': 0, 'sell_count': 0}
    
    def get_large_trades_activity(self, large_order_threshold: float = 1.0):
        """
        获取大单活动检测
        
        Args:
            large_order_threshold: 大单阈值，默认1.0 BTC
            
        Returns:
            返回布尔值，表示是否存在大单活动
            格式: True 或 False
        """
        try:
            # 获取参考交易所的trades数据
            symbol = self.symbol('reference')
            if symbol not in self.reference_adapter.cache:
                return False
                
            trades_deque = self.reference_adapter.cache[symbol].get('trades')
            if not trades_deque:
                return False
            
            # 检查是否存在单笔交易数量超过阈值
            for trade in trades_deque:
                quantity = abs(trade.get('quantity', 0))
                if quantity > large_order_threshold:
                    return True
            
            return False
            
        except Exception as e:
            self.logger.error(f"检测大单活动失败: {e}")
            return False
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取价格数据源状态信息
        
        Returns:
            包含队列长度和准备状态的字典
        """
        return {
            "asset": self.asset,
            "buffer_size": self.buffer_size,
            "reference_queue_length": len(self.reference_queue),
            "target_queue_length": len(self.target_queue),
            "ready": self.ready()
        }