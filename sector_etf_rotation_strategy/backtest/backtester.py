"""
回测框架

执行历史数据回测并计算性能指标
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional
from datetime import datetime
import json


class Backtester:
    """
    回测引擎
    
    核心功能：
    - 历史数据回测
    - 交易执行模拟
    - 性能指标计算
    - 交易记录管理
    - 净值曲线生成
    
    使用示例：
        >>> from sector_etf_rotation_strategy.strategy import StrategyRunner
        >>> 
        >>> backtester = Backtester(
        ...     strategy_runner=runner,
        ...     initial_capital=100000.0,
        ...     commission=0.0003
        ... )
        >>> result = backtester.run_backtest('20200101', '20250930')
        >>> backtester.display_metrics()
    """
    
    def __init__(
        self,
        strategy_runner,
        initial_capital: float = 100000.0,
        commission: float = 0.0003,
        slippage: float = 0.0001
    ):
        """
        初始化回测引擎
        
        Args:
            strategy_runner: StrategyRunner实例
            initial_capital: 初始资金
            commission: 手续费率（单边）
            slippage: 滑点率
        """
        self.runner = strategy_runner
        self.initial_capital = initial_capital
        self.commission = commission
        self.slippage = slippage
        
        # 回测状态
        self.cash = initial_capital
        self.position = None  # 当前持仓ETF代码
        self.position_shares = 0  # 持仓份额
        self.position_cost = 0  # 持仓成本
        
        # 记录
        self.trades = []  # 交易记录
        self.daily_records = []  # 每日净值记录
        self.equity_curve = None  # 净值曲线
        
        # 性能指标
        self.metrics = {}
    
    def run_backtest(
        self,
        start_date: str,
        end_date: str,
        verbose: bool = True
    ) -> Dict:
        """
        执行回测
        
        Args:
            start_date: 开始日期 (YYYYMMDD)
            end_date: 结束日期 (YYYYMMDD)
            verbose: 是否打印进度
            
        Returns:
            Dict: 回测结果，包含性能指标和交易记录
        """
        if verbose:
            print(f"\n{'='*80}")
            print(f"开始回测: {start_date} - {end_date}")
            print(f"初始资金: {self.initial_capital:,.2f}")
            print(f"{'='*80}\n")
        
        # 重置状态
        self._reset()
        
        # 获取交易日历
        benchmark_df = self.runner.loader.get_benchmark_daily(start_date, end_date)
        if benchmark_df is None or benchmark_df.empty:
            raise ValueError("无法获取交易日历")
        
        trading_dates = benchmark_df['trade_date'].tolist()
        
        # 逐日执行策略
        for i, date in enumerate(trading_dates):
            if verbose and (i % 50 == 0 or i == len(trading_dates) - 1):
                progress = (i + 1) / len(trading_dates) * 100
                print(f"进度: {i+1}/{len(trading_dates)} ({progress:.1f}%) - {date}")
            
            try:
                # 执行策略
                signal_result = self.runner.run_daily_strategy(date)
                
                # 执行交易
                self._execute_trading(date, signal_result)
                
                # 记录每日净值
                self._record_daily_equity(date)
                
            except Exception as e:
                if verbose:
                    print(f"  ⚠️ {date} 策略执行失败: {e}")
                continue
        
        # 计算性能指标
        self._calculate_metrics(start_date, end_date)
        
        if verbose:
            print(f"\n{'='*80}")
            print("回测完成")
            print(f"{'='*80}\n")
        
        # 组装结果
        result = {
            **self.metrics,
            'trades': self.trades,
            'equity_curve': self.equity_curve,
            'daily_records': pd.DataFrame(self.daily_records)
        }
        
        return result
    
    def _execute_trading(self, date: str, signal_result: Dict) -> None:
        """
        执行交易逻辑
        
        Args:
            date: 交易日期
            signal_result: 策略信号结果
        """
        signal = signal_result['signal']
        
        # 获取所有需要的ETF价格
        etf_prices = {}
        
        # 如果有持仓，获取当前持仓ETF价格
        if self.position:
            try:
                df = self.runner.get_etf_data(self.position, date, date)
                if not df.empty:
                    etf_prices[self.position] = df['close'].iloc[-1]
            except:
                pass
        
        # 如果是买入信号，获取目标ETF价格
        if signal == 'BUY' and signal_result['selected_etf']:
            target_etf = signal_result['selected_etf']
            if target_etf not in etf_prices:
                try:
                    df = self.runner.get_etf_data(target_etf, date, date)
                    if not df.empty:
                        etf_prices[target_etf] = df['close'].iloc[-1]
                except:
                    pass
        
        # 执行交易决策
        if signal == 'SELL' and self.position:
            # 清仓
            self._sell_position(date, etf_prices.get(self.position))
        
        elif signal == 'BUY':
            target_etf = signal_result['selected_etf']
            
            # 如果已有持仓且与目标不同，先平仓
            if self.position and self.position != target_etf:
                self._sell_position(date, etf_prices.get(self.position))
            
            # 如果没有持仓，买入目标ETF
            if not self.position and target_etf in etf_prices:
                self._buy_position(date, target_etf, etf_prices[target_etf])
    
    def _buy_position(self, date: str, etf_code: str, price: float) -> None:
        """
        买入仓位
        
        Args:
            date: 交易日期
            etf_code: ETF代码
            price: 买入价格
        """
        if price is None or price <= 0:
            return
        
        # 计算可买份额（考虑手续费和滑点）
        cost_rate = 1 + self.commission + self.slippage
        shares = int(self.cash / (price * cost_rate) / 100) * 100  # ETF最小单位100份
        
        if shares < 100:
            return  # 资金不足，无法买入
        
        # 计算实际成本
        trade_value = shares * price
        commission_fee = trade_value * self.commission
        slippage_cost = trade_value * self.slippage
        total_cost = trade_value + commission_fee + slippage_cost
        
        # 更新持仓
        self.position = etf_code
        self.position_shares = shares
        self.position_cost = total_cost
        self.cash -= total_cost
        
        # 记录交易
        trade = {
            'date': date,
            'action': 'BUY',
            'etf_code': etf_code,
            'etf_name': self.runner.pool_manager.get_etf_names().get(etf_code, etf_code),
            'price': price,
            'shares': shares,
            'value': trade_value,
            'commission': commission_fee,
            'slippage': slippage_cost,
            'total_cost': total_cost,
            'cash_after': self.cash
        }
        self.trades.append(trade)
    
    def _sell_position(self, date: str, price: Optional[float]) -> None:
        """
        卖出仓位
        
        Args:
            date: 交易日期
            price: 卖出价格
        """
        if not self.position or price is None or price <= 0:
            return
        
        # 计算卖出收益（扣除手续费和滑点）
        trade_value = self.position_shares * price
        commission_fee = trade_value * self.commission
        slippage_cost = trade_value * self.slippage
        net_proceeds = trade_value - commission_fee - slippage_cost
        
        # 计算盈亏
        profit = net_proceeds - self.position_cost
        profit_pct = (profit / self.position_cost * 100) if self.position_cost > 0 else 0
        
        # 更新现金
        self.cash += net_proceeds
        
        # 记录交易
        trade = {
            'date': date,
            'action': 'SELL',
            'etf_code': self.position,
            'etf_name': self.runner.pool_manager.get_etf_names().get(self.position, self.position),
            'price': price,
            'shares': self.position_shares,
            'value': trade_value,
            'commission': commission_fee,
            'slippage': slippage_cost,
            'net_proceeds': net_proceeds,
            'cost': self.position_cost,
            'profit': profit,
            'profit_pct': profit_pct,
            'cash_after': self.cash
        }
        self.trades.append(trade)
        
        # 清空持仓
        self.position = None
        self.position_shares = 0
        self.position_cost = 0
    
    def _record_daily_equity(self, date: str) -> None:
        """
        记录每日净值
        
        Args:
            date: 日期
        """
        # 计算持仓市值
        position_value = 0
        if self.position:
            try:
                df = self.runner.get_etf_data(self.position, date, date)
                if not df.empty:
                    current_price = df['close'].iloc[-1]
                    position_value = self.position_shares * current_price
            except:
                # 使用成本价估算
                position_value = self.position_cost
        
        # 计算总资产
        total_equity = self.cash + position_value
        
        # 记录
        record = {
            'date': date,
            'cash': self.cash,
            'position_value': position_value,
            'total_equity': total_equity,
            'position': self.position,
            'return_pct': (total_equity / self.initial_capital - 1) * 100
        }
        self.daily_records.append(record)
    
    def _calculate_metrics(self, start_date: str, end_date: str) -> None:
        """
        计算性能指标
        
        Args:
            start_date: 开始日期
            end_date: 结束日期
        """
        if not self.daily_records:
            return
        
        # 转换为DataFrame
        df = pd.DataFrame(self.daily_records)
        df['date'] = pd.to_datetime(df['date'], format='%Y%m%d')
        df = df.set_index('date')
        
        # 净值曲线
        self.equity_curve = df['total_equity']
        
        # 收益率序列
        returns = df['total_equity'].pct_change().dropna()
        
        # 基本指标
        final_equity = df['total_equity'].iloc[-1]
        total_return = (final_equity / self.initial_capital - 1)
        
        # 计算年化收益率
        days = (df.index[-1] - df.index[0]).days
        years = days / 365.0
        annual_return = (1 + total_return) ** (1 / years) - 1 if years > 0 else 0
        
        # 最大回撤
        cummax = df['total_equity'].cummax()
        drawdown = (df['total_equity'] - cummax) / cummax
        max_drawdown = drawdown.min()
        
        # 夏普比率（假设无风险利率为3%）
        risk_free_rate = 0.03
        excess_returns = returns - risk_free_rate / 252  # 日化无风险利率
        sharpe_ratio = (excess_returns.mean() / excess_returns.std() * np.sqrt(252)) if len(excess_returns) > 0 else 0
        
        # 交易统计
        buy_trades = [t for t in self.trades if t['action'] == 'BUY']
        sell_trades = [t for t in self.trades if t['action'] == 'SELL']
        
        total_trades = len(sell_trades)  # 完整交易次数
        
        if total_trades > 0:
            profitable_trades = len([t for t in sell_trades if t['profit'] > 0])
            win_rate = profitable_trades / total_trades
            
            avg_profit = np.mean([t['profit'] for t in sell_trades])
            avg_profit_pct = np.mean([t['profit_pct'] for t in sell_trades])
        else:
            win_rate = 0
            avg_profit = 0
            avg_profit_pct = 0
        
        # 保存指标
        self.metrics = {
            'start_date': start_date,
            'end_date': end_date,
            'initial_capital': self.initial_capital,
            'final_equity': final_equity,
            'total_return': total_return,
            'total_return_pct': total_return * 100,
            'annual_return': annual_return,
            'annual_return_pct': annual_return * 100,
            'max_drawdown': max_drawdown,
            'max_drawdown_pct': max_drawdown * 100,
            'sharpe_ratio': sharpe_ratio,
            'total_trades': total_trades,
            'win_rate': win_rate,
            'win_rate_pct': win_rate * 100,
            'avg_profit': avg_profit,
            'avg_profit_pct': avg_profit_pct,
            'total_days': len(df),
            'years': years
        }
    
    def _reset(self) -> None:
        """重置回测状态"""
        self.cash = self.initial_capital
        self.position = None
        self.position_shares = 0
        self.position_cost = 0
        self.trades = []
        self.daily_records = []
        self.equity_curve = None
        self.metrics = {}
    
    def display_metrics(self) -> None:
        """显示性能指标"""
        if not self.metrics:
            print("⚠️ 没有可用的性能指标，请先运行回测")
            return
        
        m = self.metrics
        
        print(f"\n{'='*80}")
        print("回测性能指标")
        print(f"{'='*80}")
        print(f"\n【基本信息】")
        print(f"  回测期间: {m['start_date']} - {m['end_date']}")
        print(f"  回测天数: {m['total_days']} 天 ({m['years']:.2f} 年)")
        print(f"  初始资金: ¥{m['initial_capital']:,.2f}")
        print(f"  最终资产: ¥{m['final_equity']:,.2f}")
        
        print(f"\n【收益指标】")
        print(f"  总收益率: {m['total_return_pct']:.2f}%")
        print(f"  年化收益率: {m['annual_return_pct']:.2f}%")
        print(f"  最大回撤: {m['max_drawdown_pct']:.2f}%")
        print(f"  夏普比率: {m['sharpe_ratio']:.2f}")
        
        print(f"\n【交易统计】")
        print(f"  总交易次数: {m['total_trades']}")
        print(f"  胜率: {m['win_rate_pct']:.2f}%")
        print(f"  平均盈亏: ¥{m['avg_profit']:,.2f} ({m['avg_profit_pct']:.2f}%)")
        
        print(f"\n{'='*80}\n")
    
    def export_trades(self, filename: str = 'trades.csv') -> None:
        """
        导出交易记录到CSV
        
        Args:
            filename: 文件名
        """
        if not self.trades:
            print("⚠️ 没有交易记录")
            return
        
        df = pd.DataFrame(self.trades)
        df.to_csv(filename, index=False, encoding='utf-8-sig')
        print(f"✅ 交易记录已导出至: {filename}")
    
    def export_daily_records(self, filename: str = 'daily_records.csv') -> None:
        """
        导出每日净值记录到CSV
        
        Args:
            filename: 文件名
        """
        if not self.daily_records:
            print("⚠️ 没有每日记录")
            return
        
        df = pd.DataFrame(self.daily_records)
        df.to_csv(filename, index=False, encoding='utf-8-sig')
        print(f"✅ 每日记录已导出至: {filename}")
    
    def export_metrics(self, filename: str = 'metrics.json') -> None:
        """
        导出性能指标到JSON
        
        Args:
            filename: 文件名
        """
        if not self.metrics:
            print("⚠️ 没有性能指标")
            return
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(self.metrics, f, indent=2, ensure_ascii=False)
        
        print(f"✅ 性能指标已导出至: {filename}")


if __name__ == '__main__':
    """
    使用示例和测试
    """
    from sector_etf_rotation_strategy.modules import MomentumScorer, RsrsScorer, EtfPoolManager
    from sector_etf_rotation_strategy.data import TushareLoader
    from sector_etf_rotation_strategy.strategy import StrategyRunner
    import os
    
    print("初始化组件...")
    
    # 创建默认ETF池（如果不存在）
    config_file = "etf_pool.csv"
    if not os.path.exists(config_file):
        EtfPoolManager.create_default_pool(config_file)
    
    # 初始化组件
    loader = TushareLoader()
    pool_manager = EtfPoolManager(loader, config_file)
    momentum_scorer = MomentumScorer(window_days=20, min_data_days=25)
    rsrs_scorer = RsrsScorer(indicator_type='right_skew', threshold=0.7)
    
    runner = StrategyRunner(
        etf_pool_manager=pool_manager,
        momentum_scorer=momentum_scorer,
        rsrs_scorer=rsrs_scorer,
        data_loader=loader
    )
    
    # 创建回测引擎
    backtester = Backtester(
        strategy_runner=runner,
        initial_capital=100000.0,
        commission=0.0003
    )
    
    print("\n" + "=" * 80)
    print("回测引擎 - 使用示例")
    print("=" * 80)
    
    # 示例：短期回测（1个月）
    print("\n=== 回测示例: 2024年9月 ===")
    try:
        result = backtester.run_backtest(
            start_date='20240901',
            end_date='20240930',
            verbose=True
        )
        
        # 显示性能指标
        backtester.display_metrics()
        
        # 显示部分交易记录
        if result['trades']:
            print(f"交易记录示例（前3笔）:")
            for trade in result['trades'][:3]:
                print(f"  {trade['date']} {trade['action']}: {trade['etf_name']} "
                      f"@ ¥{trade['price']:.3f} × {trade['shares']}")
        
        # 导出结果
        print("\n导出结果...")
        backtester.export_trades('example_trades.csv')
        backtester.export_metrics('example_metrics.json')
        
    except Exception as e:
        print(f"回测失败: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n" + "=" * 80)
    print("示例完成")
    print("=" * 80)

