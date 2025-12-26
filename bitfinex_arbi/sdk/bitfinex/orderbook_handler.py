"""
Orderbook处理模块
"""

import time
from typing import List


class OrderbookHandlerMixin:
    """Orderbook处理混入类"""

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

