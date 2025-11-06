"""
实盘信号生成器

为实盘交易生成每日交易信号
"""

from datetime import datetime, timedelta
from typing import Dict, Optional
import pandas as pd
import sys
import os

# 添加项目路径以导入持仓管理器
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.etf_position_manager import EtfPositionManager
from sector_etf_rotation_strategy.utils.string_utils import format_string_with_width


# ANSI颜色代码
class Colors:
    GREEN = '\033[92m'  # BUY信号 - 绿色
    RED = '\033[91m'    # SELL信号 - 红色
    YELLOW = '\033[93m' # 最新价日期不匹配 - 黄色
    RESET = '\033[0m'   # 重置颜色


class SignalGenerator:
    """
    实盘信号生成器
    
    核心功能：
    - 实时获取最新数据
    - 执行策略计算
    - 生成交易信号
    - 格式化输出信号报告
    
    使用示例：
        >>> from sector_etf_rotation_strategy.strategy import StrategyRunner
        >>> 
        >>> signal_gen = SignalGenerator(strategy_runner=runner)
        >>> signal = signal_gen.generate_today_signal()
        >>> print(signal_gen.format_signal_report(signal))
    """
    
    def __init__(self, strategy_runner, positions_file: str = 'etf_positions.csv'):
        """
        初始化信号生成器
        
        Args:
            strategy_runner: StrategyRunner实例
            positions_file: 持仓文件路径
        """
        self.runner = strategy_runner
        self.position_manager = EtfPositionManager(positions_file)
    
    def generate_today_signal(self, date: Optional[str] = None) -> Dict:
        """
        生成今日交易信号
        
        Args:
            date: 交易日期 (YYYYMMDD)，默认为今天
            
        Returns:
            Dict: 信号结果
        """
        if date is None:
            date = datetime.now().strftime('%Y%m%d')
        
        # 执行策略
        result = self.runner.run_daily_strategy(date)
        
        return result
    
    def generate_latest_signal(self) -> Dict:
        """
        生成最新交易日的信号
        
        自动查找最近的交易日
        
        Returns:
            Dict: 信号结果
        """
        # 尝试最近7天内的日期
        for days_ago in range(7):
            date = (datetime.now() - timedelta(days=days_ago)).strftime('%Y%m%d')
            try:
                result = self.runner.run_daily_strategy(date)
                return result
            except:
                continue
        
        raise ValueError("未能获取最近7天内的交易信号")
    
    def format_signal_report(
        self,
        signal: Dict,
        style: str = 'detailed'
    ) -> str:
        """
        格式化信号报告（用于实盘参考）
        
        Args:
            signal: 信号结果
            style: 报告风格 ('detailed', 'simple', 'markdown')
            
        Returns:
            str: 格式化的报告
        """
        if style == 'simple':
            return self._format_simple_report(signal)
        elif style == 'markdown':
            return self._format_markdown_report(signal)
        else:
            return self._format_detailed_report(signal)
    
    def _format_detailed_report(self, signal: Dict) -> str:
        """详细报告格式"""
        lines = []
        
        # 标题
        lines.append("=" * 100)  # 增加宽度以适应更多列
        lines.append(f"{signal['date']} 实盘交易信号")
        lines.append("=" * 100)
        lines.append("")
        
        # 获取最新价格信息
        latest_prices = {}
        latest_price_date = None
        price_dates = {}  # 记录每个ETF的价格日期
        
        # 从momentum_scores字典获取ETF代码列表
        for etf_code in signal['momentum_scores'].keys():
            try:
                # 尝试从loader获取最新价格，获取最近30天的数据以确保有最新数据
                end_date = signal['date']
                from datetime import datetime, timedelta
                start_date_obj = datetime.strptime(end_date, '%Y%m%d')
                start_date = (start_date_obj - timedelta(days=30)).strftime('%Y%m%d')
                
                latest_data = self.runner.loader.get_etf_daily(etf_code, start_date, end_date)
                if latest_data is not None and not latest_data.empty:
                    # 使用最新一天的收盘价
                    latest_price = latest_data['close'].iloc[-1]
                    latest_prices[etf_code] = latest_price
                    
                    # 获取最新价格对应的日期
                    price_date = latest_data['trade_date'].iloc[-1]
                    price_dates[etf_code] = price_date
                    if latest_price_date is None:
                        latest_price_date = price_date
            except:
                # 如果无法获取最新价格，跳过
                pass
        
        # 如果没有获取到日期，使用信号日期
        if latest_price_date is None:
            latest_price_date = signal['date']
        
        # 格式化日期为 YYYY-MM-DD
        formatted_date = f"{latest_price_date[:4]}-{latest_price_date[4:6]}-{latest_price_date[6:8]}"
        
        # 检查是否需要颜色标记最新价日期不匹配
        signal_date = signal['date']
        date_mismatch = latest_price_date != signal_date
        
        # ETF池信息表 - 显示所有ETF
        lines.append(f"【ETF池信息 - 全部标的】")
        scores = signal['momentum_scores']
        sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        etf_names = self.runner.pool_manager.get_etf_names()
        
        # 定义列宽（根据显示宽度而不是字符数）
        col_widths = {
            'code': 12,
            'name': 15,
            'momentum': 12,
            'rsrs': 12,
            'signal': 6,
            'price': 12
        }
        
        # 表头
        header = f"  {format_string_with_width('代码', col_widths['code'])} {format_string_with_width('名称', col_widths['name'])} {format_string_with_width('动量得分', col_widths['momentum'])} {format_string_with_width('RSRS得分', col_widths['rsrs'])} {format_string_with_width('信号', col_widths['signal'])} {format_string_with_width('最新价('+formatted_date+')', col_widths['price'])}"
        lines.append(header)
        lines.append(f"  {'-'*90}")
        
        for code, momentum_score in sorted_scores:
            # 获取RSRS得分和信号
            rsrs_score = signal['rsrs_scores_dict'].get(code, float('nan'))
            etf_signal = signal['signals_dict'].get(code, 'KEEP')
            latest_price = latest_prices.get(code, float('nan'))
            price_date = price_dates.get(code, signal_date)
            
            # 处理NaN值
            rsrs_str = f"{rsrs_score:.4f}" if pd.notna(rsrs_score) else "N/A"
            momentum_str = f"{momentum_score:.2f}" if pd.notna(momentum_score) else "N/A"
            
            # 处理价格显示，如果日期不匹配则用黄色显示
            if pd.notna(latest_price):
                price_str = f"{latest_price:.3f}"
                if date_mismatch or price_date != signal_date:
                    price_str = f"{Colors.YELLOW}{price_str}{Colors.RESET}"
            else:
                price_str = "N/A"
            
            # 处理信号显示，用颜色标记
            if etf_signal == 'BUY':
                signal_str = f"{Colors.GREEN}{etf_signal}{Colors.RESET}"
            elif etf_signal == 'SELL':
                signal_str = f"{Colors.RED}{etf_signal}{Colors.RESET}"
            else:
                signal_str = etf_signal
            
            name = etf_names.get(code, code)[:12]  # 限制名称长度
            
            # 使用格式化函数确保对齐
            line = f"  {format_string_with_width(code, col_widths['code'])} {format_string_with_width(name, col_widths['name'])} {format_string_with_width(momentum_str, col_widths['momentum'])} {format_string_with_width(rsrs_str, col_widths['rsrs'])} {format_string_with_width(signal_str, col_widths['signal'])} {format_string_with_width(price_str, col_widths['price'])}"
            lines.append(line)
        
        lines.append("")
        
        # 持仓ETF信息表
        current_positions = self.position_manager.get_positions()
        if current_positions:
            lines.append(f"【持仓ETF信息】")
            # 使用相同的列宽定义
            header = f"  {format_string_with_width('代码', col_widths['code'])} {format_string_with_width('名称', col_widths['name'])} {format_string_with_width('动量得分', col_widths['momentum'])} {format_string_with_width('RSRS得分', col_widths['rsrs'])} {format_string_with_width('信号', col_widths['signal'])} {format_string_with_width('最新价('+formatted_date+')', col_widths['price'])}"
            lines.append(header)
            lines.append(f"  {'-'*90}")
            for position in current_positions:
                etf_code = position['code']
                etf_name = position['name'][:12]  # 限制名称长度
                
                # 获取该持仓ETF的动量得分、RSRS得分和信号
                momentum_score = signal['momentum_scores'].get(etf_code, float('nan'))
                rsrs_score = signal['rsrs_scores_dict'].get(etf_code, float('nan'))
                etf_signal = signal['signals_dict'].get(etf_code, 'N/A')
                latest_price = latest_prices.get(etf_code, float('nan'))
                price_date = price_dates.get(etf_code, signal_date)
                
                # 处理NaN值
                momentum_str = f"{momentum_score:.2f}" if pd.notna(momentum_score) else "N/A"
                rsrs_str = f"{rsrs_score:.4f}" if pd.notna(rsrs_score) else "N/A"
                
                # 处理价格显示，如果日期不匹配则用黄色显示
                if pd.notna(latest_price):
                    price_str = f"{latest_price:.3f}"
                    if date_mismatch or price_date != signal_date:
                        price_str = f"{Colors.YELLOW}{price_str}{Colors.RESET}"
                else:
                    price_str = "N/A"
                
                # 处理信号显示，用颜色标记
                if etf_signal == 'BUY':
                    signal_str = f"{Colors.GREEN}{etf_signal}{Colors.RESET}"
                elif etf_signal == 'SELL':
                    signal_str = f"{Colors.RED}{etf_signal}{Colors.RESET}"
                else:
                    signal_str = etf_signal
                
                # 使用格式化函数确保对齐
                line = f"  {format_string_with_width(etf_code, col_widths['code'])} {format_string_with_width(etf_name, col_widths['name'])} {format_string_with_width(momentum_str, col_widths['momentum'])} {format_string_with_width(rsrs_str, col_widths['rsrs'])} {format_string_with_width(signal_str, col_widths['signal'])} {format_string_with_width(price_str, col_widths['price'])}"
                lines.append(line)
        else:
            lines.append(f"【持仓ETF信息】")
            lines.append(f"  当前无持仓")
        
        lines.append("")
        
        # 操作建议
        signal_type = signal['signal']
        lines.append(f"【操作建议】")
        
        if signal_type == 'BUY':
            # 如果有BUY信号，列出要买入的ETF及其资金分配比例
            buy_candidates = signal.get('buy_candidates', [])
            if buy_candidates:
                lines.append(f"  ✅ 建议买入:")
                # 计算实际的仓位大小（基于默认总资产100000）
                position_sizes = self.runner.portfolio_strategy.calculate_position_sizes(buy_candidates, 100000)
                
                # 获取当前持仓代码列表
                current_position_codes = [pos['code'] for pos in current_positions]
                
                for i, candidate in enumerate(buy_candidates, 1):
                    etf_code = candidate['etf_code']
                    etf_name = self.runner.pool_manager.get_etf_names().get(etf_code, etf_code)
                    position_amount = position_sizes.get(etf_code, 0)
                    position_percent = (position_amount / 100000) * 100  # 转换为百分比
                    momentum_score = candidate['momentum_score']
                    
                    lines.append(f"    {i}. {etf_name} ({etf_code}) - 动量得分: {momentum_score:.2f}, 资金分配: {position_percent:.2f}%")
                    
                    # 如果该ETF已在持仓中，添加说明
                    if etf_code in current_position_codes:
                        lines.append(f"       ⚠️  该ETF已在当前持仓中")
            else:
                lines.append(f"  ✅ 建议买入")
                etf_code = signal['selected_etf']
                etf_name = signal['selected_etf_name']
                momentum_score = signal['momentum_scores'][etf_code]
                lines.append(f"    {etf_name} ({etf_code}) - 动量得分: {momentum_score:.2f}")
                
                # 如果该ETF已在持仓中，添加说明
                if any(pos['code'] == etf_code for pos in current_positions):
                    lines.append(f"       ⚠️  该ETF已在当前持仓中")
        elif signal_type == 'SELL':
            lines.append(f"  ⚠️ 建议卖出:")
            # 显示持仓列表
            for position in current_positions:
                lines.append(f"    {position['etf_name']} ({position['etf_code']})")
        else:
            lines.append(f"  ➡️ 维持现状")
            lines.append(f"  没有需要买入或卖出的标的")
        
        lines.append("")
        
        # 策略决策说明
        lines.append(f"【策略决策说明】")
        lines.append(f"  Top-k数量: {self.runner.portfolio_strategy.top_k}")
        lines.append(f"  RSRS权重: {self.runner.portfolio_strategy.rsrs_weight}")
        lines.append(f"  动量权重: {self.runner.portfolio_strategy.momentum_weight}")
        lines.append(f"  加权分配: {'是' if self.runner.portfolio_strategy.use_weighted_allocation else '否'}")
        lines.append(f"  最大仓位比例: {self.runner.portfolio_strategy.max_position_ratio * 100:.0f}%")
        lines.append(f"  最小仓位比例: {self.runner.portfolio_strategy.min_position_ratio * 100:.0f}%")
        lines.append(f"  最小现金比例: {self.runner.portfolio_strategy.min_cash_ratio * 100:.0f}%")
        
        lines.append("")
        
        # 市场状态（基于基准指数）- 尝试获取基准指数的RSRS得分
        try:
            # 计算开始日期（向前回溯足够天数以计算RSRS得分）
            from datetime import datetime, timedelta
            signal_date = datetime.strptime(signal['date'], '%Y%m%d')
            # 回溯1000天 + 一些缓冲天数，以确保有足够的交易日
            start_date_obj = signal_date - timedelta(days=1000)
            start_date = start_date_obj.strftime('%Y%m%d')
            end_date = signal['date']
            
            # 获取基准指数的历史数据
            benchmark_data = self.runner.loader.get_benchmark_daily(start_date, end_date)
            if benchmark_data is not None and not benchmark_data.empty and len(benchmark_data) >= 650:
                # 确保数据按日期排序
                benchmark_data = benchmark_data.sort_values('trade_date').reset_index(drop=True)
                
                # 计算基准指数的RSRS得分
                high_prices = benchmark_data['high']
                low_prices = benchmark_data['low']
                
                rsrs_result = self.runner.rsrs_scorer.calculate_rsrs_score(
                    high_prices=high_prices,
                    low_prices=low_prices
                )
                benchmark_rsrs_scores = rsrs_result['rsrs_scores']
                benchmark_rsrs_score = benchmark_rsrs_scores.iloc[-1] if not benchmark_rsrs_scores.empty else float('nan')
            else:
                benchmark_rsrs_score = float('nan')
        except Exception as e:
            # 如果计算失败，返回NaN
            benchmark_rsrs_score = float('nan')
        
        benchmark_str = f"{benchmark_rsrs_score:.4f}" if pd.notna(benchmark_rsrs_score) else "N/A"
        
        lines.append(f"【市场状态】")
        lines.append(f"  基准指数RSRS得分: {benchmark_str}")
        if pd.notna(benchmark_rsrs_score):
            if benchmark_rsrs_score > 0.7:
                lines.append(f"  状态: 🚀 强势（支撑远大于阻力）")
            elif benchmark_rsrs_score < -0.7:
                lines.append(f"  状态: 📉 弱势（阻力远大于支撑）")
            else:
                lines.append(f"  状态: 📊 震荡（多空平衡）")
        
        lines.append("")
        
        # 统计信息
        lines.append(f"【统计信息】")
        lines.append(f"  有效ETF数量: {signal['valid_etf_count']}")
        lines.append(f"  基准收盘价: {signal.get('benchmark_close', 0):.2f}")
        lines.append(f"  信号生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        lines.append("")
        lines.append("=" * 100)
        lines.append("⚠️ 免责声明:")
        lines.append("   本信号仅供参考，不构成任何投资建议。")
        lines.append("   投资有风险，入市需谨慎。请根据自身情况谨慎决策。")
        lines.append("=" * 100)
        
        return "\n".join(lines)
    
    def _format_simple_report(self, signal: Dict) -> str:
        """简洁报告格式"""
        lines = []
        
        signal_type = signal['signal']
        date = signal['date']
        
        # 处理信号类型的颜色显示
        if signal_type == 'BUY':
            signal_str = f"{Colors.GREEN}{signal_type}{Colors.RESET}"
        elif signal_type == 'SELL':
            signal_str = f"{Colors.RED}{signal_type}{Colors.RESET}"
        else:
            signal_str = signal_type
        
        lines.append(f"[{date}] {signal_str}")
        
        if signal_type == 'BUY':
            etf_name = signal['selected_etf_name']
            etf_code = signal['selected_etf']
            lines.append(f"买入: {etf_name} ({etf_code})")
        elif signal_type == 'SELL':
            lines.append(f"清仓: 卖出所有持仓")
        else:
            lines.append(f"持有: 维持现状")
        
        lines.append(f"RSRS: {signal.get('rsrs_score', 0):.4f}")
        
        return " | ".join(lines)
    
    def _format_markdown_report(self, signal: Dict) -> str:
        """Markdown格式报告"""
        lines = []
        
        # 标题
        lines.append(f"# {signal['date']} 交易信号")
        lines.append("")
        
        # 获取最新价格信息
        latest_prices = {}
        latest_price_date = None
        price_dates = {}  # 记录每个ETF的价格日期
        
        # 从momentum_scores字典获取ETF代码列表
        for etf_code in signal['momentum_scores'].keys():
            try:
                # 尝试从loader获取最新价格，获取最近30天的数据以确保有最新数据
                end_date = signal['date']
                from datetime import datetime, timedelta
                start_date_obj = datetime.strptime(end_date, '%Y%m%d')
                start_date = (start_date_obj - timedelta(days=30)).strftime('%Y%m%d')
                
                latest_data = self.runner.loader.get_etf_daily(etf_code, start_date, end_date)
                if latest_data is not None and not latest_data.empty:
                    # 使用最新一天的收盘价
                    latest_price = latest_data['close'].iloc[-1]
                    latest_prices[etf_code] = latest_price
                    
                    # 获取最新价格对应的日期
                    price_date = latest_data['trade_date'].iloc[-1]
                    price_dates[etf_code] = price_date
                    if latest_price_date is None:
                        latest_price_date = price_date
            except:
                # 如果无法获取最新价格，跳过
                pass
        
        # 如果没有获取到日期，使用信号日期
        if latest_price_date is None:
            latest_price_date = signal['date']
        
        # 格式化日期为 YYYY-MM-DD
        formatted_date = f"{latest_price_date[:4]}-{latest_price_date[4:6]}-{latest_price_date[6:8]}"
        
        # 检查是否需要颜色标记最新价日期不匹配
        signal_date = signal['date']
        date_mismatch = latest_price_date != signal_date
        
        # ETF池信息表 - 显示所有ETF
        lines.append(f"## 📊 ETF池信息 - 全部标的")
        lines.append("")
        scores = signal['momentum_scores']
        sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        etf_names = self.runner.pool_manager.get_etf_names()
        
        # 表头
        lines.append(f"| {format_string_with_width('代码', 10, 'left')} | {format_string_with_width('名称', 12, 'left')} | {format_string_with_width('动量得分', 10, 'right')} | {format_string_with_width('RSRS得分', 10, 'right')} | {format_string_with_width('信号', 6, 'center')} | {format_string_with_width('最新价('+formatted_date+')', 12, 'right')} |")
        lines.append(f"|{':' + '-' * 9 + ':'}|{':' + '-' * 11 + ':'}|{'-' * 11}:|{'-' * 11}:|{':' + '-' * 5 + ':'}|{'-' * 13}:|")
        
        for code, momentum_score in sorted_scores:
            # 获取RSRS得分和信号
            rsrs_score = signal['rsrs_scores_dict'].get(code, float('nan'))
            etf_signal = signal['signals_dict'].get(code, 'KEEP')
            latest_price = latest_prices.get(code, float('nan'))
            price_date = price_dates.get(code, signal_date)
            
            # 处理NaN值
            rsrs_str = f"{rsrs_score:.4f}" if pd.notna(rsrs_score) else "N/A"
            momentum_str = f"{momentum_score:.2f}" if pd.notna(momentum_score) else "N/A"
            
            # 处理价格显示，如果日期不匹配则用黄色显示
            if pd.notna(latest_price):
                price_str = f"{latest_price:.3f}"
                if date_mismatch or price_date != signal_date:
                    price_str = f"{Colors.YELLOW}{price_str}{Colors.RESET}"
            else:
                price_str = "N/A"
            
            # 处理信号显示，用颜色标记
            if etf_signal == 'BUY':
                signal_str = f"{Colors.GREEN}{etf_signal}{Colors.RESET}"
            elif etf_signal == 'SELL':
                signal_str = f"{Colors.RED}{etf_signal}{Colors.RESET}"
            else:
                signal_str = etf_signal
            
            name = etf_names.get(code, code)
            
            # 使用格式化函数确保对齐
            lines.append(f"| {format_string_with_width(code, 10, 'left')} | {format_string_with_width(name, 12, 'left')} | {format_string_with_width(momentum_str, 10, 'right')} | {format_string_with_width(rsrs_str, 10, 'right')} | {format_string_with_width(signal_str, 6, 'center')} | {format_string_with_width(price_str, 12, 'right')} |")
        
        lines.append("")
        
        # 持仓ETF信息表
        current_positions = self.position_manager.get_positions()
        if current_positions:
            lines.append(f"## 💰 持仓ETF信息")
            lines.append("")
            lines.append(f"| {format_string_with_width('代码', 10, 'left')} | {format_string_with_width('名称', 12, 'left')} | {format_string_with_width('动量得分', 10, 'right')} | {format_string_with_width('RSRS得分', 10, 'right')} | {format_string_with_width('信号', 6, 'center')} | {format_string_with_width('最新价('+formatted_date+')', 12, 'right')} |")
            lines.append(f"|{':' + '-' * 9 + ':'}|{':' + '-' * 11 + ':'}|{'-' * 11}:|{'-' * 11}:|{':' + '-' * 5 + ':'}|{'-' * 13}:|")
            for position in current_positions:
                etf_code = position['code']
                etf_name = position['name']
                
                # 获取该持仓ETF的动量得分、RSRS得分和信号
                momentum_score = signal['momentum_scores'].get(etf_code, float('nan'))
                rsrs_score = signal['rsrs_scores_dict'].get(etf_code, float('nan'))
                etf_signal = signal['signals_dict'].get(etf_code, 'N/A')
                latest_price = latest_prices.get(etf_code, float('nan'))
                price_date = price_dates.get(etf_code, signal_date)
                
                # 处理NaN值
                momentum_str = f"{momentum_score:.2f}" if pd.notna(momentum_score) else "N/A"
                rsrs_str = f"{rsrs_score:.4f}" if pd.notna(rsrs_score) else "N/A"
                
                # 处理价格显示，如果日期不匹配则用黄色显示
                if pd.notna(latest_price):
                    price_str = f"{latest_price:.3f}"
                    if date_mismatch or price_date != signal_date:
                        price_str = f"{Colors.YELLOW}{price_str}{Colors.RESET}"
                else:
                    price_str = "N/A"
                
                # 处理信号显示，用颜色标记
                if etf_signal == 'BUY':
                    signal_str = f"{Colors.GREEN}{etf_signal}{Colors.RESET}"
                elif etf_signal == 'SELL':
                    signal_str = f"{Colors.RED}{etf_signal}{Colors.RESET}"
                else:
                    signal_str = etf_signal
                
                # 使用格式化函数确保对齐
                lines.append(f"| {format_string_with_width(etf_code, 10, 'left')} | {format_string_with_width(etf_name, 12, 'left')} | {format_string_with_width(momentum_str, 10, 'right')} | {format_string_with_width(rsrs_str, 10, 'right')} | {format_string_with_width(signal_str, 6, 'center')} | {format_string_with_width(price_str, 12, 'right')} |")
        else:
            lines.append(f"## 💰 持仓ETF信息")
            lines.append("")
            lines.append(f"当前无持仓")
        lines.append("")
        
        # 操作建议
        signal_type = signal['signal']
        lines.append(f"## 📋 操作建议")
        lines.append("")
        
        if signal_type == 'BUY':
            # 如果有BUY信号，列出要买入的ETF及其资金分配比例
            buy_candidates = signal.get('buy_candidates', [])
            if buy_candidates:
                lines.append(f"✅ **建议买入:**")
                lines.append("")
                # 计算实际的仓位大小（基于默认总资产100000）
                position_sizes = self.runner.portfolio_strategy.calculate_position_sizes(buy_candidates, 100000)
                
                # 获取当前持仓代码列表
                current_position_codes = [pos['code'] for pos in current_positions]
                
                for i, candidate in enumerate(buy_candidates, 1):
                    etf_code = candidate['etf_code']
                    etf_name = self.runner.pool_manager.get_etf_names().get(etf_code, etf_code)
                    position_amount = position_sizes.get(etf_code, 0)
                    position_percent = (position_amount / 100000) * 100  # 转换为百分比
                    momentum_score = candidate['momentum_score']
                    
                    lines.append(f"- {etf_name} ({etf_code}) - 动量得分: {momentum_score:.2f}, 资金分配: {position_percent:.2f}%")
                    
                    # 如果该ETF已在持仓中，添加说明
                    if etf_code in current_position_codes:
                        lines.append(f"  > ⚠️ 该ETF已在当前持仓中")
            else:
                lines.append(f"✅ **建议买入**")
                lines.append("")
                etf_code = signal['selected_etf']
                etf_name = signal['selected_etf_name']
                momentum_score = signal['momentum_scores'][etf_code]
                lines.append(f"- {etf_name} ({etf_code}) - 动量得分: {momentum_score:.2f}")
                
                # 如果该ETF已在持仓中，添加说明
                if any(pos['code'] == etf_code for pos in current_positions):
                    lines.append(f"  > ⚠️ 该ETF已在当前持仓中")
        elif signal_type == 'SELL':
            lines.append(f"⚠️ **建议卖出:**")
            lines.append("")
            # 显示持仓列表
            for position in current_positions:
                lines.append(f"- {position['etf_name']} ({position['etf_code']})")
        else:
            lines.append(f"➡️ **维持现状**")
            lines.append(f"没有需要买入或卖出的标的")
        
        lines.append("")
        
        # 策略决策说明
        lines.append(f"## 🧠 策略决策说明")
        lines.append("")
        lines.append(f"- **Top-k数量**: {self.runner.portfolio_strategy.top_k}")
        lines.append(f"- **RSRS权重**: {self.runner.portfolio_strategy.rsrs_weight}")
        lines.append(f"- **动量权重**: {self.runner.portfolio_strategy.momentum_weight}")
        lines.append(f"- **加权分配**: {'是' if self.runner.portfolio_strategy.use_weighted_allocation else '否'}")
        lines.append(f"- **最大仓位比例**: {self.runner.portfolio_strategy.max_position_ratio * 100:.0f}%")
        lines.append(f"- **最小仓位比例**: {self.runner.portfolio_strategy.min_position_ratio * 100:.0f}%")
        lines.append(f"- **最小现金比例**: {self.runner.portfolio_strategy.min_cash_ratio * 100:.0f}%")
        lines.append("")
        
        # 市场状态（基于基准指数）- 尝试获取基准指数的RSRS得分
        try:
            # 计算开始日期（向前回溯足够天数以计算RSRS得分）
            from datetime import datetime, timedelta
            signal_date = datetime.strptime(signal['date'], '%Y%m%d')
            # 回溯1000天 + 一些缓冲天数，以确保有足够的交易日
            start_date_obj = signal_date - timedelta(days=1000)
            start_date = start_date_obj.strftime('%Y%m%d')
            end_date = signal['date']
            
            # 获取基准指数的历史数据
            benchmark_data = self.runner.loader.get_benchmark_daily(start_date, end_date)
            if benchmark_data is not None and not benchmark_data.empty and len(benchmark_data) >= 650:
                # 确保数据按日期排序
                benchmark_data = benchmark_data.sort_values('trade_date').reset_index(drop=True)
                
                # 计算基准指数的RSRS得分
                high_prices = benchmark_data['high']
                low_prices = benchmark_data['low']
                
                rsrs_result = self.runner.rsrs_scorer.calculate_rsrs_score(
                    high_prices=high_prices,
                    low_prices=low_prices
                )
                benchmark_rsrs_scores = rsrs_result['rsrs_scores']
                benchmark_rsrs_score = benchmark_rsrs_scores.iloc[-1] if not benchmark_rsrs_scores.empty else float('nan')
            else:
                benchmark_rsrs_score = float('nan')
        except Exception as e:
            # 如果计算失败，尝试使用信号中提供的基准RSRS得分
            try:
                benchmark_rsrs_score = signal.get('rsrs_score', float('nan'))
            except:
                benchmark_rsrs_score = float('nan')
        
        benchmark_str = f"{benchmark_rsrs_score:.4f}" if pd.notna(benchmark_rsrs_score) else "N/A"
        
        lines.append(f"## 📈 市场状态")
        lines.append("")
        lines.append(f"- **基准指数RSRS得分**: {benchmark_str}")
        if pd.notna(benchmark_rsrs_score):
            if benchmark_rsrs_score > 0.7:
                lines.append(f"- **状态**: 🚀 强势（支撑远大于阻力）")
            elif benchmark_rsrs_score < -0.7:
                lines.append(f"- **状态**: 📉 弱势（阻力远大于支撑）")
            else:
                lines.append(f"- **状态**: 📊 震荡（多空平衡）")
        lines.append("")
        
        # 免责声明
        lines.append(f"---")
        lines.append("")
        lines.append(f"> ⚠️ **免责声明**: 本信号仅供参考，不构成投资建议。投资有风险，入市需谨慎。")
        
        return "\n".join(lines)
    
    def save_signal_report(
        self,
        signal: Dict,
        filename: Optional[str] = None,
        style: str = 'detailed'
    ) -> str:
        """
        保存信号报告到文件
        
        Args:
            signal: 信号结果
            filename: 文件名，默认为 signal_YYYYMMDD.txt
            style: 报告风格
            
        Returns:
            str: 保存的文件路径
        """
        if filename is None:
            ext = '.md' if style == 'markdown' else '.txt'
            filename = f"signal_{signal['date']}{ext}"
        
        report = self.format_signal_report(signal, style)
        
        with open(filename, 'w', encoding='utf-8') as f:
            f.write(report)
        
        print(f"✅ 信号报告已保存至: {filename}")
        return filename
    
    def get_signal_summary(self, signal: Dict) -> Dict:
        """
        获取信号摘要（用于程序化处理）
        
        Args:
            signal: 信号结果
            
        Returns:
            Dict: 简化的信号摘要
        """
        summary = {
            'date': signal['date'],
            'signal': signal['signal'],
            'rsrs_score': signal.get('rsrs_score', 0),
            'valid_etf_count': signal['valid_etf_count']
        }
        
        if signal['signal'] == 'BUY':
            summary['target_etf'] = signal['selected_etf']
            summary['target_etf_name'] = signal['selected_etf_name']
            summary['momentum_score'] = signal['momentum_scores'][signal['selected_etf']]
        
        return summary


if __name__ == '__main__':
    """
    使用示例和测试
    """
    from sector_etf_rotation_strategy.core import MomentumScorer, RsrsScorer, EtfPoolManager
    from sector_etf_rotation_strategy.data import TushareLoader
    from sector_etf_rotation_strategy.strategy import StrategyRunner
    import os
    
    print("初始化组件...")
    
    # 创建默认ETF池
    config_file = "etf_pool.csv"
    if not os.path.exists(config_file):
        EtfPoolManager.create_default_pool(config_file)
    
    # 初始化
    loader = TushareLoader()
    pool_manager = EtfPoolManager(loader, config_file)
    momentum_scorer = MomentumScorer()
    rsrs_scorer = RsrsScorer()
    
    runner = StrategyRunner(
        etf_pool_manager=pool_manager,
        momentum_scorer=momentum_scorer,
        rsrs_scorer=rsrs_scorer,
        data_loader=loader
    )
    
    # 创建信号生成器
    signal_gen = SignalGenerator(strategy_runner=runner)
    
    print("\n" + "=" * 80)
    print("信号生成器 - 使用示例")
    print("=" * 80)
    
    # 示例1：生成指定日期信号
    print("\n=== 示例1: 生成指定日期信号 ===")
    try:
        test_date = '20241010'
        signal = signal_gen.generate_today_signal(test_date)
        
        # 详细报告
        print("\n【详细报告】")
        report = signal_gen.format_signal_report(signal, style='detailed')
        print(report)
        
    except Exception as e:
        print(f"生成信号失败: {e}")
    
    # 示例2：简洁报告
    print("\n=== 示例2: 简洁报告 ===")
    try:
        simple_report = signal_gen.format_signal_report(signal, style='simple')
        print(simple_report)
    except Exception as e:
        print(f"生成简洁报告失败: {e}")
    
    # 示例3：Markdown报告
    print("\n=== 示例3: Markdown报告 ===")
    try:
        md_report = signal_gen.format_signal_report(signal, style='markdown')
        print(md_report[:500] + "...")  # 只显示前500字符
    except Exception as e:
        print(f"生成Markdown报告失败: {e}")
    
    # 示例4：保存报告
    print("\n=== 示例4: 保存报告 ===")
    try:
        # 保存详细报告
        signal_gen.save_signal_report(signal, style='detailed')
        
        # 保存Markdown报告
        signal_gen.save_signal_report(
            signal,
            filename=f"signal_{signal['date']}.md",
            style='markdown'
        )
    except Exception as e:
        print(f"保存报告失败: {e}")
    
    # 示例5：获取信号摘要
    print("\n=== 示例5: 信号摘要 ===")
    try:
        summary = signal_gen.get_signal_summary(signal)
        print("信号摘要:")
        for key, value in summary.items():
            print(f"  {key}: {value}")
    except Exception as e:
        print(f"获取摘要失败: {e}")
    
    print("\n" + "=" * 80)
    print("示例完成")
    print("=" * 80)

