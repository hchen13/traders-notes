"""
交易级别的分析与统计模块

包含买卖配对、单笔收益、ETF贡献度等交易级指标
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple


class TradeAnalyzer:
    """交易分析器"""

    def __init__(self, trades: List[Dict]):
        """
        初始化交易分析器

        Args:
            trades: 交易记录列表，包含 etf_code, action(BUY/SELL), price, quantity, date 等字段
        """
        self.trades = pd.DataFrame(trades)
        self.matched_trades = self._match_trades()

    def _match_trades(self) -> List[Dict]:
        """
        FIFO方式匹配买卖交易，生成完整的交易对

        Returns:
            配对后的交易列表，包含收益、持仓天数等信息
        """
        matched = []
        pending_buys = {}  # {etf_code: [(price, quantity, date), ...]}

        for _, trade in self.trades.iterrows():
            etf_code = trade['etf_code']
            action = trade['action']
            price = trade['price']
            quantity = trade['quantity']
            date = trade['date']

            if action == 'BUY':
                if etf_code not in pending_buys:
                    pending_buys[etf_code] = []
                pending_buys[etf_code].append({
                    'price': price,
                    'quantity': quantity,
                    'date': date
                })

            elif action == 'SELL':
                if etf_code in pending_buys and pending_buys[etf_code]:
                    buy_record = pending_buys[etf_code].pop(0)
                    
                    buy_price = buy_record['price']
                    sell_price = price
                    buy_date = pd.to_datetime(buy_record['date'])
                    sell_date = pd.to_datetime(date)
                    hold_days = (sell_date - buy_date).days
                    
                    trade_amount = quantity * buy_price
                    profit_loss = (sell_price - buy_price) * quantity
                    profit_loss_pct = (sell_price - buy_price) / buy_price if buy_price > 0 else 0
                    
                    matched.append({
                        'etf_code': etf_code,
                        'buy_price': buy_price,
                        'sell_price': sell_price,
                        'quantity': quantity,
                        'buy_date': buy_date,
                        'sell_date': sell_date,
                        'hold_days': hold_days,
                        'trade_amount': trade_amount,
                        'profit_loss': profit_loss,
                        'profit_loss_pct': profit_loss_pct
                    })

        return matched

    # ==================== 交易统计 ====================

    def total_trades(self) -> int:
        """总交易对数"""
        return len(self.matched_trades)

    def win_count(self) -> int:
        """盈利交易数"""
        return sum(1 for t in self.matched_trades if t['profit_loss'] > 0)

    def loss_count(self) -> int:
        """亏损交易数"""
        return sum(1 for t in self.matched_trades if t['profit_loss'] <= 0)

    def win_rate(self) -> float:
        """胜率"""
        total = self.total_trades()
        if total == 0:
            return 0.0
        return self.win_count() / total

    def total_profit(self) -> float:
        """总盈利"""
        return sum(t['profit_loss'] for t in self.matched_trades if t['profit_loss'] > 0)

    def total_loss(self) -> float:
        """总亏损"""
        return abs(sum(t['profit_loss'] for t in self.matched_trades if t['profit_loss'] <= 0))

    def profit_factor(self) -> float:
        """利润因子 (总利润 / 总亏损)"""
        loss = self.total_loss()
        if loss == 0:
            return 0.0 if self.total_profit() == 0 else np.inf
        return self.total_profit() / loss

    def average_win(self) -> float:
        """平均单笔盈利"""
        wins = [t['profit_loss'] for t in self.matched_trades if t['profit_loss'] > 0]
        return np.mean(wins) if wins else 0.0

    def average_loss(self) -> float:
        """平均单笔亏损"""
        losses = [t['profit_loss'] for t in self.matched_trades if t['profit_loss'] <= 0]
        return np.mean(losses) if losses else 0.0

    def payoff_ratio(self) -> float:
        """盈亏比 (平均盈利 / 平均亏损)"""
        avg_loss = abs(self.average_loss())
        if avg_loss == 0:
            return 0.0
        return self.average_win() / avg_loss

    def expectancy(self) -> float:
        """期望值 (平均单笔收益)"""
        total = self.total_trades()
        if total == 0:
            return 0.0
        return (self.total_profit() - self.total_loss()) / total

    def max_consecutive_wins(self) -> int:
        """最大连续赢"""
        if not self.matched_trades:
            return 0
        
        max_streak = 0
        current_streak = 0
        
        for trade in self.matched_trades:
            if trade['profit_loss'] > 0:
                current_streak += 1
                max_streak = max(max_streak, current_streak)
            else:
                current_streak = 0
        
        return max_streak

    def max_consecutive_losses(self) -> int:
        """最大连续亏"""
        if not self.matched_trades:
            return 0
        
        max_streak = 0
        current_streak = 0
        
        for trade in self.matched_trades:
            if trade['profit_loss'] <= 0:
                current_streak += 1
                max_streak = max(max_streak, current_streak)
            else:
                current_streak = 0
        
        return max_streak

    def best_trade(self) -> Dict:
        """最佳单笔交易"""
        if not self.matched_trades:
            return {}
        return max(self.matched_trades, key=lambda x: x['profit_loss'])

    def worst_trade(self) -> Dict:
        """最差单笔交易"""
        if not self.matched_trades:
            return {}
        return min(self.matched_trades, key=lambda x: x['profit_loss'])

    def average_hold_days(self) -> float:
        """平均持仓天数"""
        if not self.matched_trades:
            return 0.0
        return np.mean([t['hold_days'] for t in self.matched_trades])

    def median_hold_days(self) -> float:
        """中位持仓天数"""
        if not self.matched_trades:
            return 0.0
        return np.median([t['hold_days'] for t in self.matched_trades])

    def max_hold_days(self) -> float:
        """最长持仓天数"""
        if not self.matched_trades:
            return 0.0
        return max([t['hold_days'] for t in self.matched_trades])

    def min_hold_days(self) -> float:
        """最短持仓天数"""
        if not self.matched_trades:
            return 0.0
        return min([t['hold_days'] for t in self.matched_trades])

    # ==================== ETF维度统计 ====================

    def etf_stats(self) -> Dict[str, Dict]:
        """各ETF的交易统计"""
        etf_groups = {}
        
        for trade in self.matched_trades:
            etf_code = trade['etf_code']
            if etf_code not in etf_groups:
                etf_groups[etf_code] = []
            etf_groups[etf_code].append(trade)
        
        stats = {}
        for etf_code, trades in etf_groups.items():
            wins = sum(1 for t in trades if t['profit_loss'] > 0)
            losses = sum(1 for t in trades if t['profit_loss'] <= 0)
            total = len(trades)
            
            total_pl = sum(t['profit_loss'] for t in trades)
            avg_pl = total_pl / total if total > 0 else 0
            
            stats[etf_code] = {
                'count': total,
                'win_count': wins,
                'loss_count': losses,
                'win_rate': wins / total if total > 0 else 0,
                'total_pl': total_pl,
                'avg_pl': avg_pl,
                'best_trade': max(trades, key=lambda x: x['profit_loss'])['profit_loss'],
                'worst_trade': min(trades, key=lambda x: x['profit_loss'])['profit_loss'],
                'avg_hold_days': np.mean([t['hold_days'] for t in trades])
            }
        
        return stats

    def etf_contribution(self) -> Dict[str, float]:
        """各ETF的利润贡献度"""
        contributions = {}
        total_pl = sum(t['profit_loss'] for t in self.matched_trades)
        
        for trade in self.matched_trades:
            etf_code = trade['etf_code']
            if etf_code not in contributions:
                contributions[etf_code] = 0.0
            contributions[etf_code] += trade['profit_loss']
        
        # 转换为百分比
        if total_pl != 0:
            contributions = {k: v / total_pl * 100 for k, v in contributions.items()}
        
        return contributions

    # ==================== 分布统计 ====================

    def profit_loss_distribution(self) -> Dict[str, list]:
        """收益分布"""
        if not self.matched_trades:
            return {'values': [], 'etfs': []}
        
        values = [t['profit_loss'] for t in self.matched_trades]
        etfs = [t['etf_code'] for t in self.matched_trades]
        
        return {'values': values, 'etfs': etfs}

    def profit_loss_pct_distribution(self) -> Dict[str, list]:
        """收益率分布"""
        if not self.matched_trades:
            return {'values': [], 'etfs': []}
        
        values = [t['profit_loss_pct'] * 100 for t in self.matched_trades]
        etfs = [t['etf_code'] for t in self.matched_trades]
        
        return {'values': values, 'etfs': etfs}

    def get_all_stats(self) -> Dict:
        """获取所有交易统计"""
        return {
            'Total_Trades': self.total_trades(),
            'Win_Count': self.win_count(),
            'Loss_Count': self.loss_count(),
            'Win_Rate': self.win_rate(),
            'Total_Profit': self.total_profit(),
            'Total_Loss': self.total_loss(),
            'Net_Profit': self.total_profit() - self.total_loss(),
            'Profit_Factor': self.profit_factor(),
            'Average_Win': self.average_win(),
            'Average_Loss': self.average_loss(),
            'Payoff_Ratio': self.payoff_ratio(),
            'Expectancy': self.expectancy(),
            'Max_Consecutive_Wins': self.max_consecutive_wins(),
            'Max_Consecutive_Losses': self.max_consecutive_losses(),
            'Average_Hold_Days': self.average_hold_days(),
            'Median_Hold_Days': self.median_hold_days(),
            'Max_Hold_Days': self.max_hold_days(),
            'Min_Hold_Days': self.min_hold_days(),
        }
