"""
回测投资组合管理模块

提供基于次日成交机制的投资组合管理功能，支持RSRS动态加权分配
"""

import pandas as pd
import numpy as np


class Portfolio:
    """
    增强版ETF投资组合管理类

    基于次日成交机制的回测系统：
    - 信号当天标记，次日执行
    - 支持多ETF同时持仓
    - RSRS动态加权资金分配
    - 智能仓位控制和风险限制
    """

    def __init__(self, initial_cash=100000, commission_rate=0.0005,
                 min_cash_ratio=0.15, max_position_ratio=0.20, min_position_ratio=0.05,
                 rsrs_weight=0.7, momentum_weight=0.3, use_weighted_allocation=True):
        """
        初始化投资组合

        Args:
            initial_cash: 初始资金，默认10万
            commission_rate: 交易手续费率，默认万分之5
            min_cash_ratio: 最小现金比例，默认15%
            max_position_ratio: 单个ETF最大仓位比例，默认20%
            min_position_ratio: 单个ETF最小仓位比例，默认5%
            rsrs_weight: RSRS权重占比，默认0.7
            momentum_weight: 动量权重占比，默认0.3
            use_weighted_allocation: 是否使用加权分配，默认True
        """
        self.initial_cash = initial_cash
        self.commission_rate = commission_rate

        # 资金分配参数
        self.min_cash_ratio = min_cash_ratio
        self.max_position_ratio = max_position_ratio
        self.min_position_ratio = min_position_ratio
        self.rsrs_weight = rsrs_weight
        self.momentum_weight = momentum_weight
        self.use_weighted_allocation = use_weighted_allocation

        # 当前持仓 {etf_code: {'quantity': int, 'avg_price': float}}
        self.positions = {}

        # 待买入订单 [{'etf_code': str, 'quantity': int, 'order_date': str}]
        self.pending_buy_orders = []

        # 待卖出订单 [{'etf_code': str, 'quantity': int, 'order_date': str}]
        self.pending_sell_orders = []

        # 可用现金
        self.available_cash = initial_cash

        # 交易历史记录
        self.trade_history = []
        self._current_equity = self.initial_cash  # 缓存当前总资产

        # 历史数据收集（用于可视化）
        self.daily_equity = []      # 每日净值序列
        self.daily_positions = []   # 每日持仓记录
        self.daily_cash = []       # 每日现金记录
        self.performance_dates = [] # 交易日期列表

    def update_equity(self, current_prices):
        """
        更新总资产（需要外部提供当前价格）
        
        Args:
            current_prices: 当前价格字典 {etf_code: price}
            
        Returns:
            float: 更新后的总资产
        """
        positions_value = 0
        for etf_code, position in self.positions.items():
            if etf_code in current_prices:
                current_price = current_prices[etf_code]
                positions_value += current_price * position['quantity']
        total_equity = self.available_cash + positions_value
        self._current_equity = total_equity
        return total_equity

    @property
    def equity(self):
        """总资产（返回最新计算的值）"""
        return self._current_equity

    @property
    def upl(self):
        """未实现盈亏（需要价格数据）"""
        return 0

    @property
    def current_positions(self):
        """当前持仓信息"""
        return self.positions.copy()

    def get_equity_series(self):
        """
        获取净值序列
        
        Returns:
            pd.Series: 以日期为索引的净值序列
        """
        return pd.Series(self.daily_equity, index=pd.to_datetime(self.performance_dates))

    def get_trades_for_analysis(self):
        """
        获取交易记录，转换为可视化引擎所需的格式
        
        Returns:
            list: 交易记录列表
        """
        trades = []
        for trade in self.trade_history:
            # 转换字段名以匹配可视化引擎的期望
            converted_trade = {
                'date': trade['date'],
                'etf_code': trade['etf_code'],
                'action': trade['action'],
                'quantity': trade['quantity'],
                'price': trade['price'],
                'amount': trade['amount'],
                'commission': trade['commission'],
                'entry_date': trade['date'],   # 添加entry_date字段
                'exit_date': trade['date']      # 添加exit_date字段
            }
            trades.append(converted_trade)
        return trades

    def get_daily_positions(self):
        """
        获取每日持仓记录
        
        Returns:
            list: 每日持仓记录列表
        """
        return self.daily_positions.copy()

    def normalize_score(self, score, all_scores):
        """
        Min-Max标准化到[0,1]区间

        Args:
            score: 单个得分
            all_scores: 所有得分列表

        Returns:
            float: 标准化后的得分
        """
        min_score = min(all_scores)
        max_score = max(all_scores)
        if max_score == min_score:
            return 1.0  # 所有得分相同时，平均分配
        return (score - min_score) / (max_score - min_score)

    def calculate_enhanced_weights(self, buy_candidates):
        """
        综合RSRS和动量得分的加权方案

        Args:
            buy_candidates: [{'etf_code', 'rsrs_score', 'momentum_score'}]

        Returns:
            dict: {etf_code: final_weight}
        """
        weights = {}

        for candidate in buy_candidates:
            etf_code = candidate['etf_code']

            # 分别标准化RSRS和动量得分
            rsrs_scores = [c['rsrs_score'] for c in buy_candidates]
            momentum_scores = [c['momentum_score'] for c in buy_candidates]

            rsrs_normalized = self.normalize_score(candidate['rsrs_score'], rsrs_scores)
            momentum_normalized = self.normalize_score(candidate['momentum_score'], momentum_scores)

            # 加权综合得分
            composite_score = (rsrs_normalized * self.rsrs_weight +
                             momentum_normalized * self.momentum_weight)
            weights[etf_code] = composite_score

        # 标准化到总和为1
        total_weight = sum(weights.values())
        final_weights = {code: weight/total_weight for code, weight in weights.items()}

        return final_weights

    def calculate_position_sizes_v2(self, buy_candidates):
        """
        修正后的仓位计算 - 支持RSRS动态加权

        Args:
            buy_candidates: 候选ETF列表 (已通过RSRS>=0.7筛选)

        Returns:
            dict: {etf_code: 投资金额}
        """
        if not buy_candidates:
            return {}

        # 可投资资金
        investable_amount = self.equity * (1 - self.min_cash_ratio)

        if not self.use_weighted_allocation:
            # 传统等权分配方式
            equal_amount = investable_amount / len(buy_candidates)
            position_sizes = {c['etf_code']: equal_amount for c in buy_candidates}
        else:
            # RSRS加权分配方式
            weights = self.calculate_enhanced_weights(buy_candidates)

            # 初步分配
            position_sizes = {}
            for candidate in buy_candidates:
                etf_code = candidate['etf_code']
                target_amount = investable_amount * weights[etf_code]

                # 应用仓位限制
                max_allowed = self.equity * self.max_position_ratio
                min_allowed = self.equity * self.min_position_ratio

                if target_amount > max_allowed:
                    target_amount = max_allowed
                elif target_amount < min_allowed and len(buy_candidates) <= 3:
                    target_amount = min_allowed

                position_sizes[etf_code] = target_amount

            # 如果因仓位限制导致资金有剩余，按比例重新分配
            total_allocated = sum(position_sizes.values())
            if total_allocated < investable_amount * 0.95:  # 有超过5%资金未分配
                remaining = investable_amount - total_allocated
                # 按权重比例分配剩余资金，但仍需满足最大仓位限制
                weights = self.calculate_enhanced_weights(buy_candidates)
                for etf_code in position_sizes:
                    additional = remaining * weights[etf_code]
                    if position_sizes[etf_code] + additional <= self.equity * self.max_position_ratio:
                        position_sizes[etf_code] += additional

        return position_sizes

    def open_positions_with_amount(self, etf_code, target_amount, estimated_price, order_date):
        """
        根据目标金额开仓

        Args:
            etf_code: ETF代码
            target_amount: 目标投资金额
            estimated_price: 预估成交价格
            order_date: 订单日期
        """
        # 检查是否已经持有该ETF（避免重复买入）
        if etf_code not in self.positions:
            # 检查是否已经有待买入订单
            existing_order = next((order for order in self.pending_buy_orders
                                 if order['etf_code'] == etf_code), None)
            if not existing_order:
                # 计算买入数量（按100股整数倍）
                quantity = int(target_amount / estimated_price / 100) * 100

                if quantity > 0:
                    self.pending_buy_orders.append({
                        'etf_code': etf_code,
                        'quantity': quantity,
                        'order_date': order_date,
                        'target_amount': target_amount  # 记录目标金额用于调试
                    })

    def open_positions(self, etf_code, quantity, order_date):
        """
        标记买入订单（次日执行）

        Args:
            etf_code: ETF代码
            quantity: 买入数量
            order_date: 订单日期
        """
        # 检查是否已经持有该ETF（避免重复买入）
        if etf_code not in self.positions:
            # 检查是否已经有待买入订单
            existing_order = next((order for order in self.pending_buy_orders
                                 if order['etf_code'] == etf_code), None)
            if not existing_order:
                self.pending_buy_orders.append({
                    'etf_code': etf_code,
                    'quantity': quantity,
                    'order_date': order_date
                })

    def update_position_status(self, signals_dict, current_date):
        """
        检查持仓ETF信号，标记卖出订单

        Args:
            signals_dict: 当日信号字典 {etf_code: signal}
            current_date: 当前日期
        """
        for etf_code in list(self.positions.keys()):
            if etf_code in signals_dict:
                signal = signals_dict[etf_code]
                if signal == 'SELL':
                    # 标记全部卖出
                    quantity = self.positions[etf_code]['quantity']
                    self.pending_sell_orders.append({
                        'etf_code': etf_code,
                        'quantity': quantity,
                        'order_date': current_date
                    })

    def update_market_status(self, kline_dict, current_date):
        """
        根据当日市场数据执行挂单，并更新总资产

        Args:
            kline_dict: 当日K线数据 {etf_code: ohlc_data}
            current_date: 当前日期
        """
        # 执行买入订单
        executed_orders = []
        for order in self.pending_buy_orders:
            etf_code = order['etf_code']
            if etf_code in kline_dict:
                open_price = kline_dict[etf_code]['open'].iloc[0]  # 假设是单日数据
                quantity = order['quantity']
                trade_amount = open_price * quantity
                commission = trade_amount * self.commission_rate
                total_cost = trade_amount + commission

                if total_cost <= self.available_cash:
                    # 执行买入
                    self.positions[etf_code] = {
                        'quantity': quantity,
                        'avg_price': open_price
                    }
                    self.available_cash -= total_cost

                    self.trade_history.append({
                        'date': current_date,
                        'etf_code': etf_code,
                        'action': 'BUY',
                        'quantity': quantity,
                        'price': open_price,
                        'amount': trade_amount,
                        'commission': commission
                    })
                    executed_orders.append(order)

        # 执行卖出订单
        for order in self.pending_sell_orders:
            etf_code = order['etf_code']
            if etf_code in kline_dict and etf_code in self.positions:
                open_price = kline_dict[etf_code]['open'].iloc[0]
                quantity = order['quantity']
                trade_amount = open_price * quantity
                commission = trade_amount * self.commission_rate
                net_proceeds = trade_amount - commission

                # 执行卖出
                del self.positions[etf_code]
                self.available_cash += net_proceeds

                self.trade_history.append({
                    'date': current_date,
                    'etf_code': etf_code,
                    'action': 'SELL',
                    'quantity': quantity,
                    'price': open_price,
                    'amount': trade_amount,
                    'commission': commission
                })
                executed_orders.append(order)

        # 移除已执行的订单
        for order in executed_orders:
            if order in self.pending_buy_orders:
                self.pending_buy_orders.remove(order)
            if order in self.pending_sell_orders:
                self.pending_sell_orders.remove(order)

        # 更新总资产（基于当日收盘价）
        current_prices = {}
        for etf_code, ohlc_data in kline_dict.items():
            if not ohlc_data.empty:
                current_prices[etf_code] = ohlc_data.iloc[0]['close']  # 使用收盘价
        self._current_equity = self.update_equity(current_prices)

