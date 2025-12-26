"""
策略引擎模块
包含技术指标计算、信号生成和策略决策逻辑
"""

import asyncio
from datetime import datetime
from typing import Dict, Any, Optional

import numpy as np
import pandas as pd
import logging
from engine.price_engine import PriceFeed


# 交叉信号常量
CROSS_UP = 1
CROSS_DOWN = -1
NULL = 0


def moving_average(arr: np.ndarray, n: int) -> np.ndarray:
    """计算移动平均线"""
    return np.convolve(arr, np.ones(n), 'valid') / n


def sma(arr: np.ndarray, n: int) -> np.ndarray:
    """计算简单移动平均（求和）"""
    return np.convolve(arr, np.ones(n), 'valid')


def standard_deviation(arr: np.ndarray, n: int) -> np.ndarray:
    """计算滚动标准差"""
    return pd.Series(arr).rolling(n).std(ddof=0).dropna().values


def compute_indicators(reference: np.ndarray, target: np.ndarray, 
                      lookback_length: int, signal_length: int, mult: float, mult_close: float = None) -> tuple:
    """
    计算技术指标（支持双轨策略）
    
    Args:
        reference: 参考价格数组
        target: 目标价格数组
        lookback_length: 回看长度
        signal_length: 信号长度
        mult: 开仓布林带倍数
        mult_close: 平仓布林带倍数，为None时等于mult（向下兼容）
        
    Returns:
        (diff, ma, signal, upper, lower, upper_close, lower_close) 元组
    """
    if mult_close is None:
        mult_close = mult
    
    diff = reference - target
    ma = moving_average(diff, lookback_length)
    signal = moving_average(diff, signal_length)
    dev = standard_deviation(diff, lookback_length)
    
    # 开仓轨（保持现有字段名，确保兼容性）
    upper = ma + dev * mult
    lower = ma - dev * mult
    
    # 平仓轨（新增字段）
    upper_close = ma + dev * mult_close
    lower_close = ma - dev * mult_close
    
    return diff, ma, signal, upper, lower, upper_close, lower_close


def compute_crossover(signal: np.ndarray, line: np.ndarray, epsilon: float = 1e-10) -> int:
    """
    计算交叉信号
    
    Args:
        signal: 信号线数组
        line: 参考线数组
        epsilon: 用于判断相等的极小值，默认1e-10
        
    Returns:
        CROSS_UP: 向上穿越
        CROSS_DOWN: 向下穿越
        NULL: 无穿越
    """
    if len(signal) < 2 or len(line) < 2:
        return NULL
        
    # 前一个时间点的信号和线
    prev_signal = signal[-2]
    curr_signal = signal[-1]
    prev_line = line[-2]
    curr_line = line[-1]
    
    # 检查是否完全贴合（在误差范围内）
    prev_equal = abs(prev_signal - prev_line) <= epsilon
    curr_equal = abs(curr_signal - curr_line) <= epsilon
    
    # 向上穿越：之前低于或相等，现在高于
    if (prev_signal < prev_line or prev_equal) and curr_signal > curr_line and not curr_equal:
        return CROSS_UP
    
    # 向下穿越：之前高于或相等，现在低于
    if (prev_signal > prev_line or prev_equal) and curr_signal < curr_line and not curr_equal:
        return CROSS_DOWN
    
    # 完全贴合但没有真正的穿越
    if prev_equal and curr_equal:
        return NULL
        
    return NULL


def price_diff_compare(target_prices: np.ndarray, reference_prices: np.ndarray, 
                      upper: np.ndarray, lower: np.ndarray, signal_length: int) -> bool:
    """
    比较参考价格和目标价格的变动幅度
    
    Args:
        target_prices: 目标价格数组
        reference_prices: 参考价格数组
        upper: 上轨数组
        lower: 下轨数组
        signal_length: 信号长度
        
    Returns:
        bool: True 表示参考交易所的价格变动大于目标交易所的价格变动，
              即价格变动主要由参考交易所驱动
    """
    if len(target_prices) < signal_length or len(reference_prices) < signal_length:
        return False
        
    upper_val = upper[-1]
    lower_val = lower[-1]
    
    for i in range(1, signal_length):
        diff = reference_prices[i] - target_prices[i]
        if upper_val > diff > lower_val:
            continue
        ref_diff = reference_prices[i] - reference_prices[i - 1]
        tar_diff = target_prices[i] - target_prices[i - 1]
        
        if abs(ref_diff) > abs(tar_diff):
            return True
        break
    return False


class StrategyEngine:
    """策略引擎类，封装所有策略相关的计算和决策逻辑"""
    
    def __init__(self, asset: str, lookback_length: int, signal_length: int, 
                 mult: float, max_spread_percent: float, mult_close: float = None,
                 volume_spike_multiplier: float = 1.3, large_order_threshold: float = 1.0, 
                 direction_multiplier: float = 1.5, price_feed=None):
        """
        初始化策略引擎
        
        Args:
            asset: 交易资产
            lookback_length: 回看长度
            signal_length: 信号长度
            mult: 开仓布林带倍数
            max_spread_percent: 最大价差百分比
            mult_close: 平仓布林带倍数，为None时等于mult（向下兼容）
            volume_spike_multiplier: 成交量激增倍数，默认1.3
            large_order_threshold: 大单阈值，默认1.0 BTC
            direction_multiplier: 方向对比倍数，默认1.5
            price_feed: 价格数据源管理器实例
        """
        self.asset = asset
        self.lookback_length = lookback_length
        self.signal_length = signal_length
        self.mult = mult
        self.mult_close = mult_close if mult_close is not None else mult
        self.max_spread_percent = float(max_spread_percent)
        self.volume_spike_multiplier = volume_spike_multiplier
        self.large_order_threshold = large_order_threshold
        self.direction_multiplier = direction_multiplier
        self.price_feed: PriceFeed | None = price_feed
        
        self.logger = logging.getLogger(__name__)
    
    def check_volume_spike(self) -> bool:
        """
        检测成交量激增
        
        Returns:
            bool: True 表示存在成交量激增，False 表示不存在
        """
        if not self.price_feed:
            return False
            
        volume_sequence = self.price_feed.get_trades_volume_sequence()
        if not volume_sequence:
            return False
        
        # 获取最近N秒的平均成交量
        window_seconds = min(10, len(volume_sequence))
        avg_volume = sum(v for _, v in volume_sequence[-window_seconds:]) / window_seconds
        current_volume = volume_sequence[-1][1] if volume_sequence else 0

        # 检测成交量激增
        return current_volume > avg_volume * self.volume_spike_multiplier
    
    def check_large_order_activity(self) -> bool:
        """
        检测大单活动
        
        Returns:
            bool: True 表示存在大单活动，False 表示不存在
        """
        if not self.price_feed:
            return False
            
        return self.price_feed.get_large_trades_activity(self.large_order_threshold)
    
    def check_direction_consistency(self, strategy_signal: str) -> bool:
        """
        检查交易方向一致性
        
        Args:
            strategy_signal: 策略信号类型，'LONG' 或 'SHORT'
            
        Returns:
            bool: True 表示交易方向与策略信号一致，False 表示不一致或信号无效
        """
        if not self.price_feed or strategy_signal not in ('LONG', 'SHORT'):
            return False
            
        # 获取最近的交易方向统计
        direction_stats = self.price_feed.get_trades_direction_stats()
        
        if strategy_signal == 'LONG':
            # 做多信号时应有大量买入
            buy_sell_ratio = direction_stats.get('buy_volume', 0) / max(direction_stats.get('sell_volume', 1), 1)
            return buy_sell_ratio > self.direction_multiplier
        elif strategy_signal == 'SHORT':
            # 做空信号时应有大量卖出
            sell_buy_ratio = direction_stats.get('sell_volume', 0) / max(direction_stats.get('buy_volume', 1), 1)
            return sell_buy_ratio > self.direction_multiplier
        
        return False
    
    def driven_by_reference(self, target_prices: np.ndarray, reference_prices: np.ndarray, 
                           upper: np.ndarray, lower: np.ndarray, strategy_signal: str = None) -> bool:
        """
        判断价格变动是否由参考价格驱动（增强版）
        
        Args:
            target_prices: 目标价格数组
            reference_prices: 参考价格数组
            upper: 上轨数组
            lower: 下轨数组
            strategy_signal: 策略信号类型，'LONG' 或 'SHORT'（可选）
            
        Returns:
            bool: True 表示价格变动由参考价格驱动，False 表示不是
        """
        # Binance价格变动是否更剧烈
        large_price_change = price_diff_compare(
            target_prices, reference_prices, upper, lower, self.signal_length
        )
        
        # 成交量激增检测
        volume_spike = self.check_volume_spike()
        
        # 大单活动检测
        large_order_activity = self.check_large_order_activity()
        
        # 交易方向一致性检测
        direction_consistent = self.check_direction_consistency(strategy_signal)

        # 将布尔值转换为Yes/No并添加颜色
        large_price_change_str = f"[green]波动[/]" if large_price_change else f"[red]波动[/]"
        volume_spike_str = f"[green]量增[/]" if volume_spike else f"[red]量增[/]"
        large_order_activity_str = f"[green]大单[/]" if large_order_activity else f"[red]大单[/]"
        direction_consistent_str = f"[green]方向[/]" if direction_consistent else f"[red]方向[/]"
        
        self.logger.info(
            f"Binance价格驱动校验: {large_price_change_str} {volume_spike_str} {large_order_activity_str} {direction_consistent_str}"
        )
        success_count = sum([large_price_change, volume_spike, large_order_activity, direction_consistent])
        
        return success_count > 2
    
    def set_logger(self, logger):
        """设置日志记录器"""
        self.logger = logger
    
    def process_signals(self, reference: np.ndarray, target: np.ndarray, 
                       name: str, ts: datetime) -> Dict[str, Any]:
        """
        处理信号计算和记录（支持双轨策略）
        
        Args:
            reference: 参考价格数组
            target: 目标价格数组
            name: 信号名称
            ts: 时间戳
            
        Returns:
            包含所有指标的字典
        """
        diff, ma, signal, upper, lower, upper_close, lower_close = compute_indicators(
            reference, target, self.lookback_length, self.signal_length, self.mult, self.mult_close
        )
        
        # 开仓轨交叉检测（保持现有逻辑）
        cross_upper = compute_crossover(signal, upper)
        cross_lower = compute_crossover(signal, lower)
        
        # 平仓轨交叉检测（新增逻辑）
        cross_upper_close = compute_crossover(signal, upper_close)
        cross_lower_close = compute_crossover(signal, lower_close)
        
        # 日志记录（如果有logger）
        self.logger.debug(f"{name}信号处理: diff={diff[-1]:.4f}, ma={ma[-1]:.4f}, "
                        f"signal={signal[-1]:.4f}")
        
        return {
            "diff": diff,
            "ma": ma,
            "signal": signal,
            "upper": upper,
            "lower": lower,
            "upper_close": upper_close,
            "lower_close": lower_close,
            "cross_upper": cross_upper,
            "cross_lower": cross_lower,
            "cross_upper_close": cross_upper_close,
            "cross_lower_close": cross_lower_close,
        }
    
    def should_enter_long(self, ind_ask: Dict[str, Any], ind_bid: Dict[str, Any], 
                         spread: float, ask_prices: np.ndarray, reference_prices: np.ndarray) -> bool:
        """
        判断是否应该开多仓
        
        Args:
            ind_ask: ASK指标数据
            ind_bid: BID指标数据
            spread: 当前价差
            ask_prices: ASK价格数组
            reference_prices: 参考价格数组
            
        Returns:
            True 如果应该开多仓
        """
        # ASK上穿上轨
        if ind_ask['cross_upper'] != CROSS_UP:
            return False
            
        # 若ASK上穿上轨的同时BID下穿下轨，则不发出交易信号
        if ind_bid['cross_lower'] == CROSS_DOWN:
            if self.logger:
                self.logger.info("ASK上穿上轨同时BID下穿下轨，跳过交易信号")
            return False
            
        # 价差异常拉大则不发出交易信号
        if spread > self.max_spread_percent:
            if self.logger:
                self.logger.info(f"价差过大 {spread*100:.4f}% > {self.max_spread_percent*100:.4f}%，跳过交易")
            return False
            
        # 检查是否由参考价格驱动
        if not self.driven_by_reference(
            ask_prices[-self.signal_length:], 
            reference_prices[-self.signal_length:], 
            ind_ask['upper'], 
            ind_ask['lower'],
            strategy_signal='LONG'
        ):
            if self.logger:
                self.logger.info("价格变动非参考交易所驱动，跳过交易")
            return False
            
        return True
    
    def should_exit_long(self, ind_ask: Dict[str, Any], ind_bid: Dict[str, Any]) -> bool:
        """
        判断是否应该平多仓（基于平仓轨）
        
        Args:
            ind_ask: ASK指标数据
            ind_bid: BID指标数据
            
        Returns:
            True 如果应该平多仓
        """
        return (ind_ask['cross_upper_close'] == CROSS_DOWN or 
                ind_bid['cross_upper_close'] == CROSS_DOWN)
    
    def should_enter_short(self, ind_ask: Dict[str, Any], ind_bid: Dict[str, Any], 
                          spread: float, bid_prices: np.ndarray, reference_prices: np.ndarray) -> bool:
        """
        判断是否应该开空仓
        
        Args:
            ind_ask: ASK指标数据
            ind_bid: BID指标数据
            spread: 当前价差
            bid_prices: BID价格数组
            reference_prices: 参考价格数组
            
        Returns:
            True 如果应该开空仓
        """
        # BID下穿下轨
        if ind_bid['cross_lower'] != CROSS_DOWN:
            return False
            
        # 若BID下穿下轨的同时ASK上穿上轨，则不发出交易信号
        if ind_ask['cross_upper'] == CROSS_UP:
            if self.logger:
                self.logger.info("BID下穿下轨同时ASK上穿上轨，跳过交易信号")
            return False
            
        # 价差异常拉大则不发出交易信号
        if spread > self.max_spread_percent:
            if self.logger:
                self.logger.info(f"价差过大 {spread*100:.4f}% > {self.max_spread_percent*100:.4f}%，跳过交易")
            return False
            
        # 检查是否由参考价格驱动
        if not self.driven_by_reference(
            bid_prices[-self.signal_length:], 
            reference_prices[-self.signal_length:], 
            ind_bid['upper'], 
            ind_bid['lower'],
            strategy_signal='SHORT'
        ):
            if self.logger:
                self.logger.info("价格变动非参考交易所驱动，跳过交易")
            return False
            
        return True
    
    def should_exit_short(self, ind_ask: Dict[str, Any], ind_bid: Dict[str, Any]) -> bool:
        """
        判断是否应该平空仓（基于平仓轨）
        
        Args:
            ind_ask: ASK指标数据
            ind_bid: BID指标数据
            
        Returns:
            True 如果应该平空仓
        """
        return (ind_bid['cross_lower_close'] == CROSS_UP or 
                ind_ask['cross_lower_close'] == CROSS_UP)