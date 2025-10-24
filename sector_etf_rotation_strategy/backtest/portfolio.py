"""
回测投资组合管理模块

提供基于次日成交机制的投资组合管理功能
"""

import pandas as pd


class Portfolio:
    """
    极简ETF投资组合管理类

    基于次日成交机制的回测系统：
    - 信号当天标记，次日执行
    - 支持多ETF同时持仓
    - 资金等分管理
    """

    def __init__(self, initial_cash=100000, commission_rate=0.0005):
        """
        初始化投资组合

        Args:
            initial_cash: 初始资金，默认10万
            commission_rate: 交易手续费率，默认万分之5
        """
        self.initial_cash = initial_cash
        self.commission_rate = commission_rate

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

