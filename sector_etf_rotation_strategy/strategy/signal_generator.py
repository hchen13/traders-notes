"""
实盘信号生成器

为实盘交易生成每日交易信号
"""

from datetime import datetime, timedelta
from typing import Dict, Optional
import pandas as pd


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
    
    def __init__(self, strategy_runner):
        """
        初始化信号生成器
        
        Args:
            strategy_runner: StrategyRunner实例
        """
        self.runner = strategy_runner
    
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
        lines.append("=" * 80)
        lines.append(f"{signal['date']} 实盘交易信号")
        lines.append("=" * 80)
        lines.append("")
        
        # 择时信号
        signal_type = signal['signal']
        rsrs_score = signal.get('rsrs_score', 0)
        
        signal_icons = {
            'BUY': '🟢 买入',
            'SELL': '🔴 卖出',
            'KEEP': '⚪ 持有'
        }
        
        lines.append(f"【市场择时】")
        lines.append(f"  信号类型: {signal_icons.get(signal_type, signal_type)}")
        lines.append(f"  RSRS得分: {rsrs_score:.4f}")
        
        if rsrs_score > 0.7:
            lines.append(f"  市场状态: 🚀 强势（支撑远大于阻力）")
        elif rsrs_score < -0.7:
            lines.append(f"  市场状态: 📉 弱势（阻力远大于支撑）")
        else:
            lines.append(f"  市场状态: 📊 震荡（多空平衡）")
        
        lines.append("")
        
        # 操作建议
        lines.append(f"【操作建议】")
        
        if signal_type == 'BUY':
            etf_code = signal['selected_etf']
            etf_name = signal['selected_etf_name']
            momentum_score = signal['momentum_scores'][etf_code]
            
            lines.append(f"  ✅ 建议买入")
            lines.append(f"  目标标的: {etf_name}")
            lines.append(f"  ETF代码: {etf_code}")
            lines.append(f"  动量得分: {momentum_score:.2f}")
            lines.append(f"  ")
            lines.append(f"  💡 操作提示:")
            lines.append(f"     - 建议使用全部可用资金买入")
            lines.append(f"     - 可在开盘后择机建仓")
            lines.append(f"     - 注意控制买入成本")
            
        elif signal_type == 'SELL':
            lines.append(f"  ⚠️ 建议清仓")
            lines.append(f"  ")
            lines.append(f"  💡 操作提示:")
            lines.append(f"     - 建议卖出所有持仓ETF")
            lines.append(f"     - 持有现金等待机会")
            lines.append(f"     - 及时止损，规避风险")
            
        else:
            lines.append(f"  ➡️ 维持现状")
            lines.append(f"  ")
            lines.append(f"  💡 操作提示:")
            lines.append(f"     - 保持当前持仓不变")
            lines.append(f"     - 继续观望等待信号")
        
        lines.append("")
        
        # 动量排名
        lines.append(f"【动量排名】 Top 5")
        scores = signal['momentum_scores']
        sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        etf_names = self.runner.pool_manager.get_etf_names()
        
        for i, (code, score) in enumerate(sorted_scores[:5], 1):
            name = etf_names.get(code, code)
            if i == 1:
                lines.append(f"  👑 {name}")
            else:
                lines.append(f"  {i}. {name}")
            lines.append(f"     代码: {code} | 得分: {score:.2f}")
        
        lines.append("")
        
        # 统计信息
        lines.append(f"【统计信息】")
        lines.append(f"  有效ETF数量: {signal['valid_etf_count']}")
        lines.append(f"  基准收盘价: {signal.get('benchmark_close', 0):.2f}")
        lines.append(f"  信号生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        lines.append("")
        lines.append("=" * 80)
        lines.append("⚠️ 免责声明:")
        lines.append("   本信号仅供参考，不构成任何投资建议。")
        lines.append("   投资有风险，入市需谨慎。请根据自身情况谨慎决策。")
        lines.append("=" * 80)
        
        return "\n".join(lines)
    
    def _format_simple_report(self, signal: Dict) -> str:
        """简洁报告格式"""
        lines = []
        
        signal_type = signal['signal']
        date = signal['date']
        
        lines.append(f"[{date}] {signal_type}")
        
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
        
        # 信号摘要
        signal_type = signal['signal']
        rsrs_score = signal.get('rsrs_score', 0)
        
        signal_emoji = {
            'BUY': '🟢',
            'SELL': '🔴',
            'KEEP': '⚪'
        }
        
        lines.append(f"## {signal_emoji.get(signal_type, '')} 信号: {signal_type}")
        lines.append("")
        lines.append(f"- **RSRS得分**: {rsrs_score:.4f}")
        lines.append(f"- **有效ETF数量**: {signal['valid_etf_count']}")
        lines.append("")
        
        # 操作建议
        if signal_type == 'BUY':
            etf_name = signal['selected_etf_name']
            etf_code = signal['selected_etf']
            momentum = signal['momentum_scores'][etf_code]
            
            lines.append(f"## 📈 建议买入")
            lines.append("")
            lines.append(f"- **标的**: {etf_name}")
            lines.append(f"- **代码**: `{etf_code}`")
            lines.append(f"- **动量得分**: {momentum:.2f}")
            
        elif signal_type == 'SELL':
            lines.append(f"## 📉 建议清仓")
            lines.append("")
            lines.append(f"卖出所有持仓，持有现金")
            
        else:
            lines.append(f"## ➡️ 维持现状")
            lines.append("")
            lines.append(f"保持当前持仓不变")
        
        lines.append("")
        
        # 动量排名表格
        lines.append(f"## 📊 动量排名 (Top 5)")
        lines.append("")
        lines.append(f"| 排名 | ETF名称 | 代码 | 动量得分 |")
        lines.append(f"|------|---------|------|----------|")
        
        scores = signal['momentum_scores']
        sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        etf_names = self.runner.pool_manager.get_etf_names()
        
        for i, (code, score) in enumerate(sorted_scores[:5], 1):
            name = etf_names.get(code, code)
            emoji = "👑" if i == 1 else ""
            lines.append(f"| {emoji}{i} | {name} | `{code}` | {score:.2f} |")
        
        lines.append("")
        
        # 免责声明
        lines.append(f"---")
        lines.append(f"")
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
    from sector_etf_rotation_strategy.modules import MomentumScorer, RsrsScorer, EtfPoolManager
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

