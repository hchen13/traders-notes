"""
Trades处理模块
"""

import time
from typing import List, Any


class TradesHandlerMixin:
    """Trades处理混入类"""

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

