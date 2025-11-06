#!/usr/bin/env python
"""
命令行工具

快速生成交易信号的命令行接口
"""

import argparse
import sys
import os
from datetime import datetime

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sector_etf_rotation_strategy import (
    TushareLoader,
    MomentumScorer,
    RsrsScorer,
    EtfPoolManager,
    StrategyRunner,
    SignalGenerator
)
from sector_etf_rotation_strategy.utils import CacheManager


def init_components(config_file='etf_pool.csv', top_k=2, positions_file='etf_positions.csv'):
    """初始化所有组件"""
    # 创建默认ETF池
    if not os.path.exists(config_file):
        print("创建默认ETF池配置...")
        EtfPoolManager.create_default_pool(config_file)
    
    # 初始化组件
    loader = TushareLoader()
    pool_manager = EtfPoolManager(loader, config_file)
    momentum_scorer = MomentumScorer()
    rsrs_scorer = RsrsScorer()
    
    runner = StrategyRunner(
        etf_pool_manager=pool_manager,
        momentum_scorer=momentum_scorer,
        rsrs_scorer=rsrs_scorer,
        data_loader=loader,
        top_k=top_k
    )
    
    return runner


def cmd_signal(args):
    """生成交易信号"""
    print("初始化组件...")
    runner = init_components(args.config, top_k=args.top_k, positions_file=args.positions)
    
    signal_gen = SignalGenerator(runner, positions_file=args.positions)
    
    # 获取日期
    if args.date:
        date = args.date
    else:
        date = datetime.now().strftime('%Y%m%d')
    
    print(f"\n生成 {date} 的交易信号...\n")
    
    try:
        signal = signal_gen.generate_today_signal(date)
        
        # 显示报告
        style = args.format if args.format else 'detailed'
        report = signal_gen.format_signal_report(signal, style=style)
        print(report)
        
        # 保存报告
        if args.save:
            signal_gen.save_signal_report(signal, style=style)
        
    except Exception as e:
        print(f"❌ 生成信号失败: {e}")
        sys.exit(1)


def cmd_pool(args):
    """管理ETF池"""
    loader = TushareLoader()
    pool_manager = EtfPoolManager(loader, args.config)
    
    if args.action == 'list':
        pool_manager.display_pool()
    
    elif args.action == 'add':
        if not args.query:
            print("❌ 请提供ETF代码或名称")
            sys.exit(1)
        pool_manager.add_etf_interactive(args.query)
    
    elif args.action == 'remove':
        if not args.query:
            print("❌ 请提供ETF代码")
            sys.exit(1)
        pool_manager.remove_etf(args.query)
    
    elif args.action == 'validate':
        pool_manager.validate_pool()
    
    elif args.action == 'fix':
        pool_manager.fix_pool(
            dry_run=args.dry_run,
            force=args.force,
            backup=args.backup
        )


def cmd_backtest(args):
    """执行回测"""
    from sector_etf_rotation_strategy import Backtester
    
    print("初始化组件...")
    runner = init_components(args.config)
    
    # 准备回测参数
    params = {
        'initial_cash': args.capital,
        'commission_rate': args.commission,
        'skip_days': args.skip_days
    }
    
    backtester = Backtester(
        loader=runner.loader,
        etf_pool_manager=runner.pool_manager,
        momentum_scorer=runner.momentum_scorer,
        rsrs_scorer=runner.rsrs_scorer,
        params=params
    )
    
    print(f"\n执行回测: {args.start} - {args.end}\n")
    
    try:
        # 准备数据
        backtester.prepare_data(args.start, args.end)
        
        # 检查skip_days是否合理
        if backtester.skip_days >= len(backtester.list_of_dates):
            print(f"⚠️  skip_days ({backtester.skip_days}) 大于等于总交易日数 ({len(backtester.list_of_dates)})")
            print(f"   自动调整skip_days为总交易日数的一半: {len(backtester.list_of_dates) // 2}")
            backtester.skip_days = len(backtester.list_of_dates) // 2
        
        # 计算分数
        backtester.calculate_scores()
        
        # 运行回测
        backtester.run()
        
        # 打印总结
        backtester.print_summary()
        
        # 导出结果
        if args.export:
            backtester.generate_markdown_report(f'{args.export}_report.md')
        
    except Exception as e:
        print(f"❌ 回测失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


def cmd_cache(args):
    """缓存数据"""
    print("初始化数据加载器...")
    loader = TushareLoader()
    cache_mgr = CacheManager(loader)
    
    if args.action == 'clear':
        print("\n清空缓存数据...\n")
        
        import shutil
        cache_dir = loader.CACHE_DIR
        
        try:
            if os.path.exists(cache_dir):
                # 显示要删除的文件
                cache_files = os.listdir(cache_dir)
                
                if not cache_files:
                    print(f"缓存目录为空，无需清理")
                    return
                
                print(f"找到 {len(cache_files)} 个缓存文件:")
                for f in sorted(cache_files)[:10]:  # 显示前10个
                    cache_file = os.path.join(cache_dir, f)
                    size_kb = os.path.getsize(cache_file) / 1024
                    print(f"  - {f} ({size_kb:.1f}KB)")
                
                if len(cache_files) > 10:
                    print(f"  ... 和 {len(cache_files) - 10} 个其他文件")
                
                # 确认删除
                if not args.force:
                    confirm = input(f"\n确认删除所有 {len(cache_files)} 个缓存文件? (yes/no): ")
                    if confirm.lower() != 'yes':
                        print("已取消")
                        return
                
                # 删除缓存目录
                shutil.rmtree(cache_dir)
                os.makedirs(cache_dir, exist_ok=True)
                
                print(f"\n✓ 缓存已清空")
                print(f"  已删除 {len(cache_files)} 个文件")
                print(f"  缓存目录: {cache_dir}")
            else:
                print(f"缓存目录不存在: {cache_dir}")
        
        except Exception as e:
            print(f"❌ 清空缓存失败: {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)
    
    elif args.action == 'etf':
        if not args.code:
            print("❌ 请提供ETF代码")
            sys.exit(1)
        
        print(f"\n缓存ETF {args.code} 的完整历史数据...\n")
        
        try:
            result = cache_mgr.cache_etf_history(args.code, show_progress=True, force=args.force)
            
            if result['status'] == 'success':
                print(f"\n✓ 缓存成功")
                print(f"  代码: {result['code']}")
                print(f"  记录数: {result['total_records']}")
                print(f"  日期范围: {result['date_range'][0]} 至 {result['date_range'][1]}")
            elif result['status'] == 'uptodate':
                print(f"\n↑ 数据已是最新")
                print(f"  代码: {result['code']}")
                print(f"  记录数: {result['total_records']}")
                print(f"  日期范围: {result['date_range'][0]} 至 {result['date_range'][1]}")
            else:
                print(f"\n❌ 缓存失败: {result['error']}")
                sys.exit(1)
        
        except Exception as e:
            print(f"❌ 缓存失败: {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)
    
    elif args.action == 'etf-pool':
        print("\n缓存ETF池的完整历史数据...\n")
        
        try:
            # 读取ETF池
            pool_manager = EtfPoolManager(loader, args.config)
            # pool 是 List[Dict]，每个字典有 etf_code, etf_name 等字段
            etf_codes = [etf['etf_code'] for etf in pool_manager.pool]
            
            print(f"找到 {len(etf_codes)} 个ETF\n")
            
            results = cache_mgr.cache_etf_pool(etf_codes, show_progress=True, force=args.force)
            
            # 统计结果
            success_count = sum(1 for r in results.values() if r['status'] in ['success', 'uptodate'])
            error_count = sum(1 for r in results.values() if r['status'] == 'error')
            total_records = sum(r['total_records'] for r in results.values())
            
            print(f"\n{'='*60}")
            print(f"缓存完成统计:")
            print(f"  成功/已更新: {success_count}/{len(etf_codes)}")
            if error_count > 0:
                print(f"  失败: {error_count}")
            print(f"  总记录数: {total_records:,}")
            print(f"{'='*60}")
            
            # 显示失败的ETF
            if error_count > 0:
                print(f"\n⚠ 缓存失败的ETF:")
                for code, result in results.items():
                    if result['status'] == 'error':
                        print(f"  - {code}: {result['error']}")
        
        except Exception as e:
            print(f"❌ 缓存失败: {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)
    
    elif args.action == 'benchmark':
        benchmark_code = args.code if args.code else 'IXIC'
        
        print(f"\n缓存Benchmark {benchmark_code} 的完整历史数据...\n")
        
        try:
            result = cache_mgr.cache_benchmark_history(benchmark_code, show_progress=True, force=args.force)
            
            if result['status'] == 'success':
                print(f"\n✓ 缓存成功")
                print(f"  代码: {result['code']}")
                print(f"  记录数: {result['total_records']}")
                print(f"  日期范围: {result['date_range'][0]} 至 {result['date_range'][1]}")
            elif result['status'] == 'uptodate':
                print(f"\n↑ 数据已是最新")
                print(f"  代码: {result['code']}")
                print(f"  记录数: {result['total_records']}")
                print(f"  日期范围: {result['date_range'][0]} 至 {result['date_range'][1]}")
            else:
                print(f"\n❌ 缓存失败: {result['error']}")
                sys.exit(1)
        
        except Exception as e:
            print(f"❌ 缓存失败: {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)


def cmd_positions(args):
    """管理持仓"""
    from datetime import datetime, timedelta
    from sector_etf_rotation_strategy.core import EtfPositionManager
    from sector_etf_rotation_strategy.data import TushareLoader
    
    position_manager = EtfPositionManager(args.positions)
    
    if args.action == 'list':
        position_manager.display_positions()
    
    elif args.action == 'add':
        if not args.code:
            print("❌ 请提供ETF代码")
            sys.exit(1)
        
        # 格式化ETF代码
        loader = TushareLoader()
        formatted_code = loader.format_ts_code(args.code)
        
        # 获取ETF名称和价格信息
        etf_name = None
        entry_price = args.entry_price
        entry_date = args.entry_date
        
        # 从数据源获取ETF名称
        try:
            etf_info = loader.get_etf_info(formatted_code)
            # 使用extname字段获取ETF名称
            etf_name = etf_info.get('extname') or etf_info.get('csname') or etf_info.get('name') or formatted_code
        except Exception as e:
            print(f"⚠️ 获取ETF信息失败: {e}")
            etf_name = formatted_code
        
        # 如果没有提供entry_price，则获取最新价格
        if entry_price is None:
            try:
                # 获取最近30天的数据以确保有最新数据
                end_date = datetime.now().strftime('%Y%m%d')
                start_date = (datetime.now() - timedelta(days=30)).strftime('%Y%m%d')
                
                df = loader.get_etf_daily(formatted_code, start_date, end_date)
                if not df.empty:
                    # 使用最新一天的收盘价作为entry_price
                    latest_data = df.iloc[-1]
                    entry_price = latest_data['close']
                    if not entry_date:
                        entry_date = latest_data['trade_date']
            except Exception as e:
                print(f"⚠️ 获取ETF价格失败: {e}")
        
        # 如果entry_date仍未设置，则使用当前日期
        if not entry_date:
            entry_date = datetime.now().strftime('%Y%m%d')
        
        position_manager.add_position(
            code=formatted_code,
            name=etf_name,
            entry_price=entry_price,
            entry_date=entry_date
        )
        position_manager.save_positions()
        print(f"✅ 已添加持仓: {formatted_code}")
    
    elif args.action == 'remove':
        if not args.code:
            print("❌ 请提供ETF代码")
            sys.exit(1)
        
        # 格式化ETF代码
        loader = TushareLoader()
        formatted_code = loader.format_ts_code(args.code)
        
        position_manager.remove_position(formatted_code)
        position_manager.save_positions()
        print(f"✅ 已移除持仓: {formatted_code}")
    
    elif args.action == 'clear':
        position_manager.clear_positions()
        position_manager.save_positions()
        print("✅ 已清空所有持仓")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='行业ETF轮动策略 - 命令行工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 生成今日交易信号
  python cli.py signal
  
  # 生成指定日期信号
  python cli.py signal --date 20241010
  
  # 生成Markdown格式信号
  python cli.py signal --format markdown --save
  
  # 显示ETF池
  python cli.py pool list
  
  # 添加ETF（新语法）
  python cli.py pool add 芯片
  
  # 删除ETF
  python cli.py pool remove 515980.SH
  
  # 修复ETF池数据（默认不备份）
  python cli.py pool fix
  
  # 修复ETF池（预览模式）
  python cli.py pool fix --dry-run
  
  # 修复ETF池（带备份）
  python cli.py pool fix --backup
  
  # 执行回测
  python cli.py backtest --start 20240901 --end 20240930
  
  # 执行回测并导出
  python cli.py backtest --start 20240901 --end 20240930 --export backtest_sep
  
  # 缓存单个ETF的完整历史
  python cli.py cache etf --code 513100.SH
  
  # 缓存ETF池的完整历史
  python cli.py cache etf-pool
  
  # 强制重新缓存ETF池（忽略日期检查）
  python cli.py cache etf-pool --force
  
  # 缓存Benchmark数据
  python cli.py cache benchmark
  
  # 缓存指定Benchmark
  python cli.py cache benchmark --code SPX
  
  # 清空所有缓存
  python cli.py cache clear
  
  # 强制清空所有缓存（不需要确认）
  python cli.py cache clear --force
  
  # 显示当前持仓
  python cli.py positions list
  
  # 添加持仓（自动获取名称和价格）
  python cli.py positions add 513100
  
  # 添加持仓（指定价格）
  python cli.py positions add 513100 --entry_price 4.50
  
  # 移除持仓
  python cli.py positions remove 513100
  
  # 清空所有持仓
  python cli.py positions clear
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='子命令')
    
    # signal 子命令
    signal_parser = subparsers.add_parser('signal', help='生成交易信号')
    signal_parser.add_argument('--date', help='日期 (YYYYMMDD)，默认今天')
    signal_parser.add_argument('--format', choices=['detailed', 'simple', 'markdown'],
                              help='报告格式')
    signal_parser.add_argument('--save', action='store_true', help='保存报告到文件')
    signal_parser.add_argument('--config', default='etf_pool.csv', help='ETF池配置文件')
    signal_parser.add_argument('--positions', default='etf_positions.csv', help='持仓文件')
    signal_parser.add_argument('--top-k', type=int, default=2, help='选择前k个ETF作为候选 (默认2)')
    
    # pool 子命令
    pool_parser = subparsers.add_parser('pool', help='管理ETF池')
    pool_parser.add_argument('action', choices=['list', 'add', 'remove', 'validate', 'fix'],
                            help='操作类型')
    pool_parser.add_argument('query', nargs='?', help='ETF代码或名称（用于add/remove）')
    pool_parser.add_argument('--config', default='etf_pool.csv', help='ETF池配置文件')
    pool_parser.add_argument('--dry-run', action='store_true', help='仅预览修复，不实际修改（用于fix）')
    pool_parser.add_argument('--force', action='store_true', help='不询问确认，直接修复（用于fix）')
    pool_parser.add_argument('--backup', action='store_true', help='修复时备份原文件（用于fix）')
    
    # backtest 子命令
    backtest_parser = subparsers.add_parser('backtest', help='执行回测')
    backtest_parser.add_argument('--start', required=True, help='开始日期 (YYYYMMDD)')
    backtest_parser.add_argument('--end', required=True, help='结束日期 (YYYYMMDD)')
    backtest_parser.add_argument('--capital', type=float, default=100000.0,
                                help='初始资金（默认100000）')
    backtest_parser.add_argument('--commission', type=float, default=0.0003,
                                help='手续费率（默认0.0003）')
    backtest_parser.add_argument('--export', help='导出文件前缀')
    backtest_parser.add_argument('--config', default='etf_pool.csv', help='ETF池配置文件')
    
    # cache 子命令
    cache_parser = subparsers.add_parser('cache', help='缓存数据')
    cache_parser.add_argument('action', choices=['clear', 'etf', 'etf-pool', 'benchmark'],
                              help='缓存类型')
    cache_parser.add_argument('--code', help='特定ETF代码或Benchmark代码（用于etf/benchmark）')
    cache_parser.add_argument('--force', action='store_true', help='强制缓存，不检查日期')
    cache_parser.add_argument('--config', default='etf_pool.csv', help='ETF池配置文件')
    
    # positions 子命令
    positions_parser = subparsers.add_parser('positions', help='管理持仓')
    positions_parser.add_argument('action', choices=['list', 'add', 'remove', 'clear'],
                                 help='操作类型')
    positions_parser.add_argument('code', nargs='?', help='ETF代码（用于add/remove）')
    positions_parser.add_argument('--entry_price', type=float, help='入场价格（用于add）')
    positions_parser.add_argument('--entry_date', help='入场日期（用于add）')
    positions_parser.add_argument('--positions', default='etf_positions.csv', help='持仓文件')
    positions_parser.add_argument('--config', default='etf_pool.csv', help='ETF池配置文件')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    # 执行对应命令
    if args.command == 'signal':
        cmd_signal(args)
    elif args.command == 'pool':
        cmd_pool(args)
    elif args.command == 'backtest':
        cmd_backtest(args)
    elif args.command == 'cache':
        cmd_cache(args)
    elif args.command == 'positions':
        cmd_positions(args)


if __name__ == '__main__':
    main()

