#!/usr/bin/env python3
"""
测试策略引擎模块

验证StrategyEngine的基本功能
"""

import asyncio
import logging
import sys
import os
from datetime import datetime
import numpy as np

# 添加父目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.strategy_engine import StrategyEngine, compute_indicators, compute_crossover


def test_indicator_functions():
    """测试技术指标计算函数"""
    print("=" * 70)
    print("策略引擎指标函数测试")
    print("=" * 70)
    
    # 创建测试数据
    reference = np.array([100.0, 101.0, 102.0, 103.0, 104.0, 105.0, 106.0, 107.0, 108.0, 109.0, 110.0])
    target = np.array([99.0, 100.0, 101.0, 102.0, 103.0, 104.0, 105.0, 106.0, 107.0, 108.0, 109.0])
    
    # 计算指标
    diff, ma, signal, upper, lower, upper_close, lower_close = compute_indicators(
        reference, target, lookback_length=5, signal_length=3, mult=2.0, mult_close=1.5
    )
    
    print("\n[1] 技术指标计算结果:")
    print(f"    参考价格: {reference}")
    print(f"    目标价格: {target}")
    print(f"    差价数组: {diff}")
    print(f"    移动平均: {ma}")
    print(f"    信号线: {signal}")
    print(f"    开仓上轨: {upper}")
    print(f"    开仓下轨: {lower}")
    print(f"    平仓上轨: {upper_close}")
    print(f"    平仓下轨: {lower_close}")
    
    # 测试交叉检测
    print("\n[2] 交叉检测测试:")
    print(f"    信号线: {signal[-5:]}")
    print(f"    上轨: {upper[-5:]}")
    print(f"    下轨: {lower[-5:]}")
    
    for i in range(2, len(signal)):
        cross_up = compute_crossover(signal[:i+1], upper[:i+1])
        cross_down = compute_crossover(signal[:i+1], lower[:i+1])
        
        if cross_up == 1:
            print(f"    时间点{i}: 检测到向上穿越上轨")
        if cross_down == 1:
            print(f"    时间点{i}: 检测到向下穿越下轨")


def test_equal_case():
    """测试信号线与边界完全贴合的特殊情况"""
    print("\n" + "=" * 70)
    print("完全贴合情况测试")
    print("=" * 70)
    
    # 创建测试数据 - 信号线在最后两个点与上轨完全贴合
    signal = np.array([1.0, 2.0, 3.0, 3.0, 3.0])  # 最后两个点等于3.0
    upper = np.array([2.0, 3.0, 3.0, 4.0, 5.0])   # 上轨在相应位置也是3.0
    
    print("\n[1] 信号线与上轨完全贴合测试:")
    print(f"    信号线: {signal}")
    print(f"    上轨: {upper}")
    
    # 测试每个点的交叉情况
    for i in range(2, len(signal)):
        cross = compute_crossover(signal[:i+1], upper[:i+1])
        print(f"    时间点{i}: 交叉状态={cross} ({'NULL' if cross == 0 else 'UP' if cross == 1 else 'DOWN'})")
    
    print("\n[2] 信号线与下轨完全贴合测试:")
    # 创建测试数据 - 信号线在最后两个点与下轨完全贴合
    signal2 = np.array([5.0, 4.0, 3.0, 2.0, 2.0])  # 最后两个点等于2.0
    lower = np.array([6.0, 5.0, 4.0, 3.0, 2.0])   # 下轨在相应位置也是2.0
    
    print(f"    信号线: {signal2}")
    print(f"    下轨: {lower}")
    
    # 测试每个点的交叉情况
    for i in range(2, len(signal2)):
        cross = compute_crossover(signal2[:i+1], lower[:i+1])
        print(f"    时间点{i}: 交叉状态={cross} ({'NULL' if cross == 0 else 'UP' if cross == 1 else 'DOWN'})")
    
    print("\n[3] 实际交叉验证:")
    # 创建有真实交叉的数据
    signal3 = np.array([1.0, 2.0, 3.0, 4.0, 5.0])  # 从3.0上升到4.0
    upper2 = np.array([2.0, 3.0, 4.0, 5.0, 6.0])   # 上轨相应位置
    
    print(f"    信号线: {signal3}")
    print(f"    上轨: {upper2}")
    
    # 测试交叉
    for i in range(2, len(signal3)):
        cross = compute_crossover(signal3[:i+1], upper2[:i+1])
        print(f"    时间点{i}: 交叉状态={cross} ({'NULL' if cross == 0 else 'UP' if cross == 1 else 'DOWN'})")


def test_strategy_engine():
    """测试策略引擎"""
    print("\n" + "=" * 70)
    print("策略引擎类测试")
    print("=" * 70)
    
    # 创建策略引擎
    strategy = StrategyEngine(
        asset="BTC",
        lookback_length=10,
        signal_length=5,
        mult=2.0,
        max_spread_percent=0.01,  # 1%
        mult_close=1.5
    )
    
    # 设置日志记录器
    strategy.set_logger(logging.getLogger(__name__))
    
    # 创建模拟数据
    np.random.seed(42)  # 确保可重复性
    reference_prices = np.cumsum(np.random.normal(0, 1, 50)) + 100
    target_prices = reference_prices + np.random.normal(0, 0.5, 50)
    
    print("\n[1] 信号处理测试:")
    indicators = strategy.process_signals(
        reference=reference_prices,
        target=target_prices,
        name="TEST",
        ts=datetime.now()
    )
    
    print(f"    最新差价: {indicators['diff'][-1]:.4f}")
    print(f"    最新信号: {indicators['signal'][-1]:.4f}")
    print(f"    上轨交叉: {indicators['cross_upper']}")
    print(f"    下轨交叉: {indicators['cross_lower']}")
    print(f"    平仓上轨交叉: {indicators['cross_upper_close']}")
    print(f"    平仓下轨交叉: {indicators['cross_lower_close']}")
    
    print("\n[2] 交易信号判断测试:")
    # 模拟ASK/BID指标数据 - 使用process_signals返回的完整指标
    ind_ask = {
        'cross_upper': indicators['cross_upper'],  # 使用实际计算的交叉状态
        'cross_lower': indicators['cross_lower'],
        'cross_upper_close': indicators['cross_upper_close'],
        'cross_lower_close': indicators['cross_lower_close'],
        'upper': indicators['upper'],
        'lower': indicators['lower'],
        'upper_close': indicators['upper_close'],
        'lower_close': indicators['lower_close'],
    }
    
    ind_bid = {
        'cross_upper': 0,
        'cross_lower': 0,
        'cross_upper_close': 0,
        'cross_lower_close': 0,
        'upper': indicators['upper'],
        'lower': indicators['lower'],
        'upper_close': indicators['upper_close'],
        'lower_close': indicators['lower_close'],
    }
    
    # 测试开多仓条件
    should_long = strategy.should_enter_long(
        ind_ask, ind_bid, spread=0.005, 
        ask_prices=target_prices[-10:], 
        reference_prices=reference_prices[-10:]
    )
    print(f"    应该开多仓: {'是' if should_long else '否'}")
    
    # 测试平多仓条件
    should_exit_long = strategy.should_exit_long(ind_ask, ind_bid)
    print(f"    应该平多仓: {'是' if should_exit_long else '否'}")
    
    # 测试开空仓条件
    ind_bid['cross_lower'] = 1  # BID下穿下轨
    should_short = strategy.should_enter_short(
        ind_ask, ind_bid, spread=0.005, 
        bid_prices=target_prices[-10:], 
        reference_prices=reference_prices[-10:]
    )
    print(f"    应该开空仓: {'是' if should_short else '否'}")
    
    # 测试平空仓条件
    ind_ask['cross_lower_close'] = 1  # ASK平仓下轨交叉
    should_exit_short = strategy.should_exit_short(ind_ask, ind_bid)
    print(f"    应该平空仓: {'是' if should_exit_short else '否'}")


def main():
    """主测试函数"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    try:
        test_indicator_functions()
        test_equal_case()
        test_strategy_engine()
        
        print("\n" + "=" * 70)
        print("策略引擎测试完成")
        print("=" * 70)
        
    except Exception as e:
        print(f"\n测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n用户中断")
        sys.exit(0)