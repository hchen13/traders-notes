"""
轮询事件检测

通过定期轮询页面数据，检测订单成交、持仓变化等事件并触发回调
"""

import asyncio
from typing import Callable, Optional, Any
from dataclasses import dataclass

from ..models import Order, Position
from .parser import DOMParser


@dataclass
class OrderSnapshot:
    """订单快照，用于检测变化"""
    id: str
    filled: float
    status: str


@dataclass
class PositionSnapshot:
    """持仓快照，用于检测变化"""
    symbol: str
    side: str
    size: float
    unrealized_pnl: float


class EventPoller:
    """事件轮询器"""

    def __init__(self, parser: DOMParser, poll_interval: float = 0.5):
        self._parser = parser
        self._poll_interval = poll_interval
        self._running = False
        self._task: Optional[asyncio.Task] = None

        # 回调函数
        self._on_fill_callbacks: list[Callable] = []
        self._on_order_callbacks: list[Callable] = []
        self._on_position_callbacks: list[Callable] = []

        # 状态快照
        self._order_snapshots: dict[str, OrderSnapshot] = {}
        self._position_snapshots: dict[str, PositionSnapshot] = {}

    def on_fill(self, callback: Callable[[dict, float], Any]) -> None:
        """
        注册成交回调

        callback 签名: def handler(order: dict, fill_amount: float)
        """
        self._on_fill_callbacks.append(callback)

    def on_order(self, callback: Callable[[dict], Any]) -> None:
        """
        注册订单状态更新回调

        callback 签名: def handler(order: dict)
        """
        self._on_order_callbacks.append(callback)

    def on_position(self, callback: Callable[[dict], Any]) -> None:
        """
        注册持仓变化回调

        callback 签名: def handler(position: dict)
        """
        self._on_position_callbacks.append(callback)

    async def start(self) -> None:
        """启动事件轮询"""
        if self._running:
            return

        self._running = True

        # 初始化快照
        await self._init_snapshots()

        # 启动轮询任务
        self._task = asyncio.create_task(self._poll_loop())

    async def stop(self) -> None:
        """停止事件轮询"""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _init_snapshots(self) -> None:
        """初始化订单和持仓快照"""
        try:
            # 获取当前订单
            orders = await self._parser.parse_open_orders()
            for order in orders:
                self._order_snapshots[order.id] = OrderSnapshot(
                    id=order.id,
                    filled=order.filled,
                    status=order.status
                )

            # 获取当前持仓
            positions = await self._parser.parse_positions()
            for pos in positions:
                key = f"{pos.symbol}_{pos.side}"
                self._position_snapshots[key] = PositionSnapshot(
                    symbol=pos.symbol,
                    side=pos.side,
                    size=pos.size,
                    unrealized_pnl=pos.unrealized_pnl
                )
        except:
            pass

    async def _poll_loop(self) -> None:
        """轮询主循环"""
        while self._running:
            try:
                await self._check_orders()
                await self._check_positions()
            except Exception as e:
                # 轮询出错不应中断循环
                pass

            await asyncio.sleep(self._poll_interval)

    async def _check_orders(self) -> None:
        """检查订单变化"""
        try:
            orders = await self._parser.parse_open_orders()
            current_ids = set()

            for order in orders:
                current_ids.add(order.id)
                order_dict = order.to_dict()

                if order.id in self._order_snapshots:
                    old = self._order_snapshots[order.id]

                    # 检查是否有新成交
                    if order.filled > old.filled:
                        fill_amount = order.filled - old.filled
                        await self._emit_fill(order_dict, fill_amount)

                    # 检查状态是否变化
                    if order.status != old.status:
                        await self._emit_order_update(order_dict)

                    # 更新快照
                    self._order_snapshots[order.id] = OrderSnapshot(
                        id=order.id,
                        filled=order.filled,
                        status=order.status
                    )
                else:
                    # 新订单
                    self._order_snapshots[order.id] = OrderSnapshot(
                        id=order.id,
                        filled=order.filled,
                        status=order.status
                    )
                    await self._emit_order_update(order_dict)

            # 检查已消失的订单 (可能是完全成交或撤销)
            disappeared = set(self._order_snapshots.keys()) - current_ids
            for order_id in disappeared:
                old = self._order_snapshots.pop(order_id)
                # 触发订单完成事件
                await self._emit_order_update({
                    "id": order_id,
                    "status": "filled" if old.filled > 0 else "canceled"
                })

        except:
            pass

    async def _check_positions(self) -> None:
        """检查持仓变化"""
        try:
            positions = await self._parser.parse_positions()
            current_keys = set()

            for pos in positions:
                key = f"{pos.symbol}_{pos.side}"
                current_keys.add(key)
                pos_dict = pos.to_dict()

                if key in self._position_snapshots:
                    old = self._position_snapshots[key]

                    # 检查仓位大小是否变化
                    if abs(pos.size - old.size) > 0.01:
                        await self._emit_position_update(pos_dict)

                    # 更新快照
                    self._position_snapshots[key] = PositionSnapshot(
                        symbol=pos.symbol,
                        side=pos.side,
                        size=pos.size,
                        unrealized_pnl=pos.unrealized_pnl
                    )
                else:
                    # 新持仓
                    self._position_snapshots[key] = PositionSnapshot(
                        symbol=pos.symbol,
                        side=pos.side,
                        size=pos.size,
                        unrealized_pnl=pos.unrealized_pnl
                    )
                    await self._emit_position_update(pos_dict)

            # 检查已平仓的持仓
            disappeared = set(self._position_snapshots.keys()) - current_keys
            for key in disappeared:
                old = self._position_snapshots.pop(key)
                await self._emit_position_update({
                    "symbol": old.symbol,
                    "side": old.side,
                    "size": 0,
                    "status": "closed"
                })

        except:
            pass

    async def _emit_fill(self, order: dict, fill_amount: float) -> None:
        """触发成交回调"""
        for callback in self._on_fill_callbacks:
            try:
                result = callback(order, fill_amount)
                if asyncio.iscoroutine(result):
                    await result
            except:
                pass

    async def _emit_order_update(self, order: dict) -> None:
        """触发订单更新回调"""
        for callback in self._on_order_callbacks:
            try:
                result = callback(order)
                if asyncio.iscoroutine(result):
                    await result
            except:
                pass

    async def _emit_position_update(self, position: dict) -> None:
        """触发持仓更新回调"""
        for callback in self._on_position_callbacks:
            try:
                result = callback(position)
                if asyncio.iscoroutine(result):
                    await result
            except:
                pass

