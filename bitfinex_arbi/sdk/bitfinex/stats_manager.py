"""
统计管理模块
"""

import time
from typing import Dict, Any
from collections import deque


class StatsManagerMixin:
    """统计管理混入类"""

    # 间隔统计的最小阈值（秒），低于此值的间隔不计入min/max统计
    # 过滤掉 snapshot 与首个 update 几乎同时到达等异常情况
    _MIN_INTERVAL_THRESHOLD = 0.001  # 1ms

    def _record_orderbook_push(self) -> None:
        """记录orderbook推送时间并更新间隔统计"""
        now = time.time()
        if self._orderbook_push_times:
            interval = now - self._orderbook_push_times[-1]
            if interval > 1:
                self.logger.warning(f"orderbook push interval TOO LONG: {interval * 1000:,.0f}ms")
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

