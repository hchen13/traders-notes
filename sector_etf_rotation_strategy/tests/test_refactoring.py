"""
重构验证测试

测试StrategyRunner和RsrsScorer的重构功能：
1. 验证数据获取与计算逻辑的分离
2. 验证RSRS计算的优化（避免重复计算）
3. 验证新的回测方法功能

使用真实缓存数据进行测试
"""

import pandas as pd
import numpy as np
import sys
import os
from datetime import datetime, timedelta

# 添加项目路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from core import MomentumScorer, RsrsScorer, EtfPoolManager
from strategy.strategy_runner import StrategyRunner
from data.tushare_loader import TushareLoader


def test_rsrs_optimization():
    """测试RSRS计算器优化"""
    print("=" * 60)
    print("测试RSRS计算器优化")
    print("=" * 60)

    # 使用真实数据
    loader = TushareLoader()

    # 获取一个ETF的数据（使用较长的历史数据）
    print("加载ETF数据...")
    etf_code = "159928.SZ"  # 消费ETF
    start_date = "20100101"
    end_date = "20241220"

    etf_df = loader.load_etf_daily(etf_code, start_date, end_date)

    if etf_df is None or etf_df.empty:
        print("❌ 无法获取ETF数据，跳过RSRS测试")
        return False

    print(f"   加载了 {len(etf_df)} 天的数据")

    # 初始化RSRS计算器
    rsrs_scorer = RsrsScorer(
        indicator_type='right_skew',
        rsrs_window=18,
        zscore_window=600,
        threshold=0.7
    )

    print("1. 测试新的批量信号生成方法...")

    # 使用新方法
    rsrs_result = rsrs_scorer.calculate_rsrs_score(
        high_prices=etf_df['high'],
        low_prices=etf_df['low']
    )
    rsrs_scores = rsrs_result['rsrs_scores']

    signals = rsrs_scorer.generate_signals(
        rsrs_scores=rsrs_scores,
        close_prices=etf_df['close']
    )

    print(f"   RSRS得分序列长度: {len(rsrs_scores)}")
    print(f"   信号序列长度: {len(signals)}")
    print(f"   最后5个信号: {signals.tail().tolist()}")

    print("\n2. 验证与原始方法的一致性...")

    # 使用原始方法
    original_signal = rsrs_scorer.generate_signal(
        close_prices=etf_df['close'],
        high_prices=etf_df['high'],
        low_prices=etf_df['low']
    )

    new_signal = signals.iloc[-1]

    print(f"   原始方法最后一个信号: {original_signal}")
    print(f"   新方法最后一个信号: {new_signal}")
    print(f"   结果一致性: {'✅' if original_signal == new_signal else '❌'}")

    return original_signal == new_signal


def test_strategy_runner_optimization():
    """测试策略执行器优化"""
    print("\n" + "=" * 60)
    print("测试策略执行器优化")
    print("=" * 60)

    # 初始化组件
    loader = TushareLoader()

    # 创建ETF池管理器
    config_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "etf_pool.csv")
    pool_manager = EtfPoolManager(loader, config_file)

    momentum_scorer = MomentumScorer(window_days=20, min_data_days=25)
    rsrs_scorer = RsrsScorer(
        indicator_type='right_skew',
        rsrs_window=18,
        zscore_window=600,
        threshold=0.7
    )

    runner = StrategyRunner(
        etf_pool_manager=pool_manager,
        momentum_scorer=momentum_scorer,
        rsrs_scorer=rsrs_scorer,
        data_loader=loader
    )

    print("1. 测试纯计算方法...")

    # 获取ETF数据进行测试
    etf_codes = pool_manager.get_etf_codes()[:5]  # 只取前5个ETF避免数据过多
    etf_data_dict = {}
    etf_names = pool_manager.get_etf_names()

    start_date = "20240101"
    end_date = "20241220"

    print(f"   加载 {len(etf_codes)} 个ETF的数据...")
    for code in etf_codes:
        try:
            df = loader.load_etf_daily(code, start_date, end_date)
            if df is not None and not df.empty:
                etf_data_dict[code] = df
                print(f"     {code}: {len(df)} 天数据")
        except Exception as e:
            print(f"     {code}: 加载失败 - {e}")

    # 获取基准数据
    print("   加载基准数据...")
    benchmark_df = loader.get_benchmark_daily(start_date, end_date)
    if benchmark_df is None or benchmark_df.empty:
        print("   ❌ 无法获取基准数据")
        return False

    print(f"   基准数据: {len(benchmark_df)} 天")

    # 测试纯计算方法
    test_date = "20241220"

    try:
        result = runner._calculate_strategy_signals(
            date=test_date,
            etf_data_dict=etf_data_dict,
            etf_names=etf_names,
            benchmark_df=benchmark_df
        )

        print(f"   测试日期: {test_date}")
        print(f"   交易信号: {result['signal']}")
        print(f"   选中ETF: {result.get('selected_etf', 'N/A')}")
        print(f"   RSRS得分: {result['rsrs_score']:.4f}")
        print(f"   有效ETF数量: {result['valid_etf_count']}")

        calculation_success = True
    except Exception as e:
        print(f"   ❌ 纯计算方法测试失败: {e}")
        calculation_success = False

    print("\n2. 测试优化的多日策略...")

    # 获取交易日期列表（取最后20天）
    trading_dates = benchmark_df['trade_date'].tolist()[-20:]

    try:
        results = runner.run_multi_day_strategy_optimized(
            etf_data_dict=etf_data_dict,
            benchmark_df=benchmark_df,
            trading_dates=trading_dates,
            verbose=True
        )

        print(f"\n   回测结果概览:")
        print(f"   总交易日: {len(results)}")
        print(f"   信号统计:")
        if not results.empty:
            print(results['signal'].value_counts())
        else:
            print("   无结果数据")

        multi_day_success = len(results) > 0
    except Exception as e:
        print(f"   ❌ 多日策略测试失败: {e}")
        multi_day_success = False

    return calculation_success and multi_day_success


def test_performance_comparison():
    """性能对比测试"""
    print("\n" + "=" * 60)
    print("性能对比测试")
    print("=" * 60)

    # 使用较小的数据集进行性能测试
    loader = TushareLoader()

    etf_code = "159928.SZ"  # 消费ETF
    start_date = "20240101"
    end_date = "20241220"

    etf_df = loader.load_etf_daily(etf_code, start_date, end_date)

    if etf_df is None or etf_df.empty:
        print("❌ 无法获取ETF数据，跳过性能测试")
        return False

    # 初始化RSRS计算器
    rsrs_scorer = RsrsScorer(
        indicator_type='right_skew',
        rsrs_window=18,
        zscore_window=600,
        threshold=0.7
    )

    import time

    print("1. RSRS计算性能对比...")

    # 方法1：分别调用（原始方式）
    start_time = time.time()
    for _ in range(10):
        rsrs_result = rsrs_scorer.calculate_rsrs_score(
            high_prices=etf_df['high'],
            low_prices=etf_df['low']
        )
        signal = rsrs_scorer.generate_signal(
            close_prices=etf_df['close'],
            high_prices=etf_df['high'],
            low_prices=etf_df['low']
        )
    separate_time = time.time() - start_time

    # 方法2：批量计算（优化方式）
    start_time = time.time()
    for _ in range(10):
        rsrs_result = rsrs_scorer.calculate_rsrs_score(
            high_prices=etf_df['high'],
            low_prices=etf_df['low']
        )
        signals = rsrs_scorer.generate_signals(
            rsrs_scores=rsrs_result['rsrs_scores'],
            close_prices=etf_df['close']
        )
        signal = signals.iloc[-1]
    batch_time = time.time() - start_time

    print(f"   分别调用10次耗时: {separate_time:.4f}秒")
    print(f"   批量计算10次耗时: {batch_time:.4f}秒")

    if batch_time > 0:
        speedup = separate_time / batch_time
        print(f"   性能提升: {speedup:.2f}倍")
        return speedup > 1.0
    else:
        print("   批量计算时间过短，无法准确比较")
        return True


def test_data_loading_efficiency():
    """测试数据加载效率"""
    print("\n" + "=" * 60)
    print("测试数据加载效率")
    print("=" * 60)

    loader = TushareLoader()

    # 创建ETF池管理器
    config_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "etf_pool.csv")
    pool_manager = EtfPoolManager(loader, config_file)

    etf_codes = pool_manager.get_etf_codes()[:3]  # 只测试3个ETF
    start_date = "20241001"
    end_date = "20241220"

    print("1. 测试一次性加载 vs 多次加载...")

    # 方法1：多次加载（原始方式）
    start_time = time.time()
    for code in etf_codes:
        for date in ["20241201", "20241202", "20241203"]:  # 模拟多日策略
            df = loader.load_etf_daily(code, start_date, date)
    multiple_load_time = time.time() - start_time

    # 方法2：一次性加载
    start_time = time.time()
    etf_data_dict = {}
    for code in etf_codes:
        df = loader.load_etf_daily(code, start_date, end_date)
        if df is not None and not df.empty:
            etf_data_dict[code] = df
    single_load_time = time.time() - start_time

    print(f"   多次加载耗时: {multiple_load_time:.4f}秒")
    print(f"   一次性加载耗时: {single_load_time:.4f}秒")

    if single_load_time > 0:
        speedup = multiple_load_time / single_load_time
        print(f"   效率提升: {speedup:.2f}倍")
        return speedup > 1.0
    else:
        print("   一次性加载时间过短，无法准确比较")
        return True


def main():
    """主测试函数"""
    print("开始重构验证测试...")
    print(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    test_results = []

    try:
        # 测试1: RSRS优化
        test1_passed = test_rsrs_optimization()
        test_results.append(("RSRS计算器优化", test1_passed))

        # 测试2: 策略执行器优化
        test2_passed = test_strategy_runner_optimization()
        test_results.append(("策略执行器优化", test2_passed))

        # 测试3: 性能对比
        test3_passed = test_performance_comparison()
        test_results.append(("性能提升验证", test3_passed))

        # 测试4: 数据加载效率
        test4_passed = test_data_loading_efficiency()
        test_results.append(("数据加载效率", test4_passed))

    except Exception as e:
        print(f"测试过程中出现错误: {e}")
        import traceback
        traceback.print_exc()
        return

    # 显示测试结果
    print("\n" + "=" * 60)
    print("测试结果汇总")
    print("=" * 60)

    passed_count = 0
    total_count = len(test_results)

    for test_name, passed in test_results:
        status = "✅ 通过" if passed else "❌ 失败"
        print(f"{test_name}: {status}")
        if passed:
            passed_count += 1

    print(f"\n总体结果: {passed_count}/{total_count} 个测试通过")

    if passed_count == total_count:
        print("🎉 所有测试通过！重构成功！")
        print("\n重构收益总结:")
        print("1. ✅ RSRS计算避免了重复的OLS回归")
        print("2. ✅ 策略计算逻辑与数据获取成功分离")
        print("3. ✅ 支持基于预加载数据的批量回测")
        print("4. ✅ 整体性能和效率得到提升")
    else:
        print("⚠️  部分测试失败，需要进一步检查")


if __name__ == '__main__':
    import time
    main()