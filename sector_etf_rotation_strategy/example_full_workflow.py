"""
完整工作流示例

演示从数据加载、策略执行、回测到可视化的完整流程
"""

import os
import sys
from datetime import datetime

# 添加项目路径到系统路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sector_etf_rotation_strategy import (
    TushareLoader,
    MomentumScorer,
    RsrsScorer,
    EtfPoolManager,
    StrategyRunner,
    SignalGenerator,
    Backtester,
    VisualizationEngine
)


def main():
    """主流程"""
    
    print("="*80)
    print("行业ETF轮动策略 - 完整工作流示例")
    print("="*80)
    print()
    
    # ============================================================================
    # 第一步：初始化组件
    # ============================================================================
    print("【步骤1】初始化组件...")
    print("-"*80)
    
    # 创建默认ETF池配置
    config_file = "etf_pool.csv"
    if not os.path.exists(config_file):
        print("  创建默认ETF池配置...")
        EtfPoolManager.create_default_pool(config_file)
    
    # 初始化数据加载器
    print("  初始化数据加载器...")
    loader = TushareLoader()
    
    # 初始化ETF池管理器
    print("  加载ETF池...")
    pool_manager = EtfPoolManager(loader, config_file)
    pool_manager.display_pool()
    
    # 初始化动量打分器
    print("  初始化动量打分器（窗口20天）...")
    momentum_scorer = MomentumScorer(window_days=20, min_data_days=25)
    
    # 初始化RSRS择时器
    print("  初始化RSRS择时器（右偏标准分，阈值0.7）...")
    rsrs_scorer = RsrsScorer(
        indicator_type='right_skew',
        rsrs_window=18,
        zscore_window=600,
        threshold=0.7
    )
    
    # 初始化策略执行器
    print("  初始化策略执行器...")
    runner = StrategyRunner(
        etf_pool_manager=pool_manager,
        momentum_scorer=momentum_scorer,
        rsrs_scorer=rsrs_scorer,
        data_loader=loader,
        benchmark_code='IXIC'  # 纳斯达克综合指数
    )
    
    print("\n✅ 所有组件初始化完成\n")
    
    # ============================================================================
    # 第二步：生成实盘交易信号
    # ============================================================================
    print("【步骤2】生成实盘交易信号...")
    print("-"*80)
    
    signal_gen = SignalGenerator(strategy_runner=runner)
    
    # 生成最近交易日的信号
    try:
        test_date = '20241010'  # 可以改成最近的交易日
        print(f"  生成 {test_date} 的交易信号...\n")
        
        signal = signal_gen.generate_today_signal(test_date)
        
        # 显示信号报告
        report = signal_gen.format_signal_report(signal, style='detailed')
        print(report)
        
        # 保存报告
        signal_gen.save_signal_report(signal, style='detailed')
        signal_gen.save_signal_report(
            signal,
            filename=f"signal_{signal['date']}.md",
            style='markdown'
        )
        
    except Exception as e:
        print(f"  ⚠️ 生成信号失败: {e}")
        print("  这可能是因为该日期没有交易数据，请尝试更换日期\n")
    
    # ============================================================================
    # 第三步：执行历史回测
    # ============================================================================
    print("\n【步骤3】执行历史回测...")
    print("-"*80)
    
    backtester = Backtester(
        strategy_runner=runner,
        initial_capital=100000.0,
        commission=0.0003,  # 万三手续费
        slippage=0.0001     # 万一滑点
    )
    
    # 执行回测（这里用较短期间作为示例，实际可以用2020-2025的完整期间）
    try:
        print("  执行回测: 2024年9月...\n")
        
        result = backtester.run_backtest(
            start_date='20240901',
            end_date='20240930',
            verbose=True
        )
        
        print()
        backtester.display_metrics()
        
        # 导出结果
        print("  导出回测结果...")
        backtester.export_trades('backtest_trades.csv')
        backtester.export_daily_records('backtest_daily.csv')
        backtester.export_metrics('backtest_metrics.json')
        
        print()
        
    except Exception as e:
        print(f"  ⚠️ 回测失败: {e}\n")
        import traceback
        traceback.print_exc()
    
    # ============================================================================
    # 第四步：可视化分析
    # ============================================================================
    print("【步骤4】生成可视化报告...")
    print("-"*80)
    
    try:
        vis_engine = VisualizationEngine(theme='light')
        
        # 示例：创建单个ETF K线图
        print("  生成人工智能ETF K线图...")
        try:
            etf_data = loader.get_etf_daily('159819.SZ', '20240801', '20241010')
            if etf_data is not None and not etf_data.empty:
                fig = vis_engine.create_candlestick_chart(
                    etf_data=etf_data,
                    etf_name='人工智能ETF (159819.SZ)',
                    show_volume=True,
                    show_regression=True,
                    regression_window=20,
                    ma_periods=[5, 10, 20]
                )
                vis_engine.export_html(fig, 'etf_candlestick.html')
        except Exception as e:
            print(f"    ⚠️ 生成K线图失败: {e}")
        
        # 示例：创建多ETF对比图
        print("  生成多ETF对比图...")
        try:
            etf_codes = ['159819.SZ', '515050.SH', '159770.SZ']
            etf_names_map = pool_manager.get_etf_names()
            etf_data_dict = {}
            
            for code in etf_codes:
                try:
                    df = loader.get_etf_daily(code, '20240801', '20241010')
                    if df is not None and not df.empty:
                        name = etf_names_map.get(code, code)
                        etf_data_dict[name] = df
                except:
                    continue
            
            if etf_data_dict:
                fig = vis_engine.create_multi_etf_comparison(
                    etf_data_dict=etf_data_dict,
                    mode='normalized'
                )
                vis_engine.export_html(fig, 'etf_comparison.html')
        except Exception as e:
            print(f"    ⚠️ 生成对比图失败: {e}")
        
        # 示例：创建回测仪表盘
        if 'result' in locals() and result:
            print("  生成回测仪表盘...")
            try:
                fig = vis_engine.create_backtest_dashboard(
                    backtest_result=result,
                    trades=result['trades'],
                    equity_curve=result['equity_curve'],
                    benchmark_curve=None
                )
                vis_engine.export_html(fig, 'backtest_dashboard.html')
            except Exception as e:
                print(f"    ⚠️ 生成回测仪表盘失败: {e}")
        
        print("\n✅ 可视化报告生成完成\n")
        
    except Exception as e:
        print(f"  ⚠️ 可视化失败: {e}\n")
        import traceback
        traceback.print_exc()
    
    # ============================================================================
    # 总结
    # ============================================================================
    print("="*80)
    print("完整工作流执行完成！")
    print("="*80)
    print()
    print("生成的文件：")
    print("  1. etf_pool.csv - ETF池配置")
    print("  2. signal_*.txt - 交易信号详细报告")
    print("  3. signal_*.md - 交易信号Markdown报告")
    print("  4. backtest_trades.csv - 回测交易记录")
    print("  5. backtest_daily.csv - 回测每日净值")
    print("  6. backtest_metrics.json - 回测性能指标")
    print("  7. etf_candlestick.html - ETF K线图")
    print("  8. etf_comparison.html - 多ETF对比图")
    print("  9. backtest_dashboard.html - 回测仪表盘")
    print()
    print("💡 提示：")
    print("  - 用浏览器打开 .html 文件查看交互式图表")
    print("  - 修改 etf_pool.csv 可以自定义ETF池")
    print("  - 调整回测日期范围可以测试不同时期的策略表现")
    print()
    print("="*80)


if __name__ == '__main__':
    main()

