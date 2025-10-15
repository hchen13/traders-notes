"""
缠论策略主类 - 完整的缠论交易系统
Interweaving Theory Strategy - Complete Interweaving Trading System

整合所有缠论组件，提供完整的交易策略实现
"""

import numpy as np
import pandas as pd
from typing import List, Tuple, Optional, Dict, Union
from dataclasses import dataclass
from datetime import datetime
import warnings

from .fractals import FractalAnalyzer, Fractal, FractalType
from .segments import SegmentAnalyzer, Segment
from .centers import CenterAnalyzer, Center, Trend
from .divergence import DivergenceAnalyzer, DivergenceSignal
from .signals import SignalGenerator, TradingSignal, SignalType, BuySellPointType


@dataclass
class StrategyResult:
    """策略执行结果数据结构"""
    timestamp: datetime                 # 分析时间
    current_index: int                 # 当前K线索引
    current_price: float               # 当前价格
    market_phase: str                  # 市场阶段
    signals: List[TradingSignal]       # 交易信号
    fractals: List[Fractal]            # 分型
    strokes: List[Stroke]              # 笔
    segments: List[Segment]            # 线段
    centers: List[Center]              # 中枢
    trends: List[Trend]                # 趋势
    divergences: List[DivergenceSignal] # 背驰信号
    analysis_summary: Dict             # 分析摘要
    performance_metrics: Dict          # 性能指标


@dataclass
class StrategyConfig:
    """策略配置参数"""
    # 分型分析参数
    min_fractal_strength: float = 0.1          # 最小分型强度

    # 线段分析参数
    min_strokes_per_segment: int = 3           # 构成线段的最少笔数

    # 中枢分析参数
    min_segments_for_center: int = 3           # 构成中枢的最少线段数

    # 背驰分析参数
    macd_fast: int = 12                         # MACD快线周期
    macd_slow: int = 26                         # MACD慢线周期
    macd_signal: int = 9                        # MACD信号线周期

    # 信号生成参数
    min_signal_confidence: float = 0.6          # 最小信号置信度
    max_signals_per_bar: int = 2                # 每根K线最大信号数

    # 风险管理参数
    default_stop_loss_pct: float = 0.02         # 默认止损百分比
    default_take_profit_pct: float = 0.05       # 默认止盈百分比
    max_risk_per_trade: float = 0.02           # 单笔最大风险


class InterweavingStrategy:
    """
    缠论策略主类

    完整实现缠论理论的交易策略系统，包括：
    - 分型、笔、线段分析
    - 走势中枢识别
    - 背驰判断
    - 三类买卖点生成
    - 风险管理
    """

    def __init__(self, config: Optional[StrategyConfig] = None):
        self.config = config if config else StrategyConfig()

        # 初始化各个分析器
        self.fractal_analyzer = FractalAnalyzer()
        self.segment_analyzer = SegmentAnalyzer()
        self.center_analyzer = CenterAnalyzer()
        self.divergence_analyzer = DivergenceAnalyzer(
            fast_period=self.config.macd_fast,
            slow_period=self.config.macd_slow,
            signal_period=self.config.macd_signal
        )
        self.signal_generator = SignalGenerator()

        # 设置信号生成器参数
        self.signal_generator.min_signal_confidence = self.config.min_signal_confidence

        # 存储分析结果
        self.latest_result: Optional[StrategyResult] = None
        self.historical_results: List[StrategyResult] = []

        # 性能统计
        self.trade_count = 0
        self.winning_trades = 0
        self.total_pnl = 0.0

    def analyze(self, df: pd.DataFrame, current_index: Optional[int] = None) -> StrategyResult:
        """
        执行完整的缠论分析

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据，必须包含time, open, high, low, close, volume列
        current_index : Optional[int]
            当前分析索引，如果为None则分析到最后一根K线

        Returns:
        --------
        StrategyResult
            完整的分析结果
        """
        # 数据验证
        self._validate_data(df)

        # 确定分析范围
        if current_index is None:
            current_index = len(df) - 1
        else:
            current_index = min(current_index, len(df) - 1)

        analysis_data = df.iloc[:current_index + 1].copy()

        # 1. 分型分析
        fractals = self.fractal_analyzer.identify_fractals(analysis_data)
        strokes = self.fractal_analyzer.build_strokes(analysis_data, fractals)

        # 2. 线段分析
        segments = self.segment_analyzer.build_segments(strokes)

        # 3. 中枢分析
        centers = self.center_analyzer.identify_centers(segments)
        trends = self.center_analyzer.identify_trends(segments, centers)

        # 4. 背驰分析
        divergence_signals = []
        for trend in trends:
            signals = self.divergence_analyzer.identify_trend_divergence(analysis_data, segments, trend)
            divergence_signals.extend(signals)

        for center in centers:
            signals = self.divergence_analyzer.identify_consolidation_divergence(analysis_data, segments, center)
            divergence_signals.extend(signals)

        # 5. 信号生成
        trading_signals = self.signal_generator.generate_all_signals(
            analysis_data, fractals, strokes, segments, centers, divergence_signals, trends
        )

        # 过滤信号
        trading_signals = self._filter_signals(trading_signals, current_index)

        # 6. 生成分析摘要
        analysis_summary = self._generate_analysis_summary(
            analysis_data, fractals, strokes, segments, centers, trends, divergence_signals
        )

        # 7. 计算性能指标
        performance_metrics = self._calculate_performance_metrics(trading_signals)

        # 创建结果对象
        result = StrategyResult(
            timestamp=analysis_data.iloc[current_index]['time'] if 'time' in analysis_data.columns else datetime.now(),
            current_index=current_index,
            current_price=analysis_data.iloc[current_index]['close'],
            market_phase=self._determine_market_phase(trends, centers),
            signals=trading_signals,
            fractals=fractals,
            strokes=strokes,
            segments=segments,
            centers=centers,
            trends=trends,
            divergences=divergence_signals,
            analysis_summary=analysis_summary,
            performance_metrics=performance_metrics
        )

        # 保存结果
        self.latest_result = result
        self.historical_results.append(result)

        return result

    def _validate_data(self, df: pd.DataFrame):
        """验证输入数据"""
        required_columns = ['open', 'high', 'low', 'close']
        missing_columns = [col for col in required_columns if col not in df.columns]

        if missing_columns:
            raise ValueError(f"数据缺少必要列: {missing_columns}")

        if len(df) < 10:
            raise ValueError("数据长度不足，至少需要10根K线")

    def _filter_signals(self, signals: List[TradingSignal], current_index: int) -> List[TradingSignal]:
        """过滤交易信号"""
        filtered_signals = []

        # 只保留当前和未来的信号
        for signal in signals:
            if signal.index <= current_index + 5:  # 允许少量未来信号
                filtered_signals.append(signal)

        # 限制每根K线的信号数量
        signal_counts = {}
        final_signals = []

        for signal in sorted(filtered_signals, key=lambda x: (x.index, -x.confidence)):
            bar_index = signal.index
            if bar_index not in signal_counts:
                signal_counts[bar_index] = 0

            if signal_counts[bar_index] < self.config.max_signals_per_bar:
                final_signals.append(signal)
                signal_counts[bar_index] += 1

        return final_signals

    def _determine_market_phase(self, trends: List[Trend], centers: List[Center]) -> str:
        """判断市场阶段"""
        if not trends:
            if centers:
                return "盘整"
            else:
                return "未知"

        latest_trend = trends[-1]
        if latest_trend.trend_type.value == 'up':
            return "上涨趋势"
        elif latest_trend.trend_type.value == 'down':
            return "下跌趋势"
        else:
            return "盘整"

    def _generate_analysis_summary(self, df: pd.DataFrame, fractals: List[Fractal],
                                 strokes: List[Stroke], segments: List[Segment],
                                 centers: List[Center], trends: List[Trend],
                                 divergences: List[DivergenceSignal]) -> Dict:
        """生成分析摘要"""
        current_price = df.iloc[-1]['close']

        # 价格位置分析
        price_position = "中性"
        if centers:
            latest_center = centers[-1]
            if current_price > latest_center.high:
                price_position = "中枢上方"
            elif current_price < latest_center.low:
                price_position = "中枢下方"
            else:
                price_position = "中枢内部"

        # 技术分析摘要
        summary = {
            'price': current_price,
            'price_position': price_position,
            'fractal_count': len(fractals),
            'stroke_count': len(strokes),
            'segment_count': len(segments),
            'center_count': len(centers),
            'trend_count': len(trends),
            'divergence_count': len(divergences),
            'latest_trend': trends[-1].trend_type.value if trends else "无",
            'latest_center_level': centers[-1].level if centers else 0,
            'support_levels': [c.low for c in centers[-3:]] if centers else [],
            'resistance_levels': [c.high for c in centers[-3:]] if centers else []
        }

        return summary

    def _calculate_performance_metrics(self, signals: List[TradingSignal]) -> Dict:
        """计算性能指标"""
        if not signals:
            return {}

        buy_signals = [s for s in signals if s.signal_type == SignalType.BUY]
        sell_signals = [s for s in signals if s.signal_type == SignalType.SELL]

        # 信号质量分析
        high_confidence_signals = [s for s in signals if s.confidence >= 0.8]

        metrics = {
            'total_signals': len(signals),
            'buy_signals': len(buy_signals),
            'sell_signals': len(sell_signals),
            'high_confidence_signals': len(high_confidence_signals),
            'signal_quality_ratio': len(high_confidence_signals) / len(signals) if signals else 0,
            'avg_confidence': np.mean([s.confidence for s in signals]) if signals else 0,
            'signal_types_distribution': {
                'first_points': len([s for s in signals if s.point_type in [BuySellPointType.FIRST_BUY, BuySellPointType.FIRST_SELL]]),
                'second_points': len([s for s in signals if s.point_type in [BuySellPointType.SECOND_BUY, BuySellPointType.SECOND_SELL]]),
                'third_points': len([s for s in signals if s.point_type in [BuySellPointType.THIRD_BUY, BuySellPointType.THIRD_SELL]])
            }
        }

        return metrics

    def get_trading_decision(self, df: pd.DataFrame, current_index: Optional[int] = None) -> Dict:
        """
        获取交易决策

        Parameters:
        -----------
        df : pd.DataFrame
            K线数据
        current_index : Optional[int]
            当前索引

        Returns:
        --------
        Dict
            交易决策信息
        """
        result = self.analyze(df, current_index)

        # 分析当前信号
        current_signals = self.signal_generator.get_current_signals(result.current_index, 5)
        current_signals = self.signal_generator.filter_signals_by_confidence(current_signals)

        if not current_signals:
            return {
                'action': 'HOLD',
                'reason': '无有效交易信号',
                'confidence': 0.0,
                'signals': [],
                'risk_level': 'low'
            }

        # 选择最佳信号
        best_signal = max(current_signals, key=lambda x: x.confidence)

        # 确定风险级别
        risk_level = self._assess_risk_level(best_signal, result)

        return {
            'action': best_signal.signal_type.value,
            'reason': best_signal.reason,
            'confidence': best_signal.confidence,
            'price': best_signal.price,
            'stop_loss': best_signal.stop_loss,
            'take_profit': best_signal.take_profit,
            'risk_reward_ratio': best_signal.risk_reward_ratio,
            'point_type': best_signal.point_type.value,
            'signal_count': len(current_signals),
            'all_signals': current_signals,
            'risk_level': risk_level
        }

    def _assess_risk_level(self, signal: TradingSignal, result: StrategyResult) -> str:
        """评估风险级别"""
        risk_factors = 0

        # 检查信号强度
        if signal.strength.value in ['weak']:
            risk_factors += 1

        # 检查市场波动性
        if len(result.strokes) > 0:
            recent_strokes = result.strokes[-3:]
            avg_stroke_length = np.mean([s.length for s in recent_strokes])
            if avg_stroke_length > result.current_price * 0.05:  # 波动较大
                risk_factors += 1

        # 检查背驰确认
        if signal.related_divergence and not signal.related_divergence.confirmation:
            risk_factors += 1

        # 确定风险级别
        if risk_factors >= 2:
            return 'high'
        elif risk_factors == 1:
            return 'medium'
        else:
            return 'low'

    def backtest(self, df: pd.DataFrame, initial_capital: float = 100000.0) -> Dict:
        """
        简单回测功能

        Parameters:
        -----------
        df : pd.DataFrame
            历史K线数据
        initial_capital : float
            初始资金

        Returns:
        --------
        Dict
            回测结果
        """
        capital = initial_capital
        position = 0.0
        trades = []
        equity_curve = [initial_capital]

        for i in range(50, len(df)):  # 从第50根K线开始分析
            try:
                # 获取交易决策
                decision = self.get_trading_decision(df, i)

                current_price = df.iloc[i]['close']

                # 执行交易
                if decision['action'] == 'BUY' and position == 0.0:
                    position_size = capital * 0.95 / current_price
                    position = position_size
                    capital = 0.0

                    trades.append({
                        'type': 'BUY',
                        'index': i,
                        'price': current_price,
                        'position_size': position_size,
                        'reason': decision['reason']
                    })

                elif decision['action'] == 'SELL' and position > 0.0:
                    capital = position * current_price
                    trades.append({
                        'type': 'SELL',
                        'index': i,
                        'price': current_price,
                        'position_size': position,
                        'reason': decision['reason']
                    })
                    position = 0.0

                # 计算当前权益
                if position > 0.0:
                    current_equity = position * current_price
                else:
                    current_equity = capital

                equity_curve.append(current_equity)

            except Exception as e:
                warnings.warn(f"回测中第{i}根K线出现错误: {str(e)}")
                continue

        # 计算回测统计
        if len(trades) >= 2:
            wins = [t for t in trades if t['type'] == 'SELL']
            total_return = (equity_curve[-1] - initial_capital) / initial_capital

            return {
                'total_trades': len(trades) // 2,
                'winning_trades': len([t for t in wins if t['price'] > trades[trades.index(t) - 1]['price']]) if wins else 0,
                'total_return': total_return,
                'final_capital': equity_curve[-1],
                'max_drawdown': self._calculate_max_drawdown(equity_curve),
                'equity_curve': equity_curve,
                'trades': trades
            }
        else:
            return {
                'total_trades': 0,
                'total_return': 0.0,
                'final_capital': initial_capital,
                'equity_curve': equity_curve,
                'trades': trades
            }

    def _calculate_max_drawdown(self, equity_curve: List[float]) -> float:
        """计算最大回撤"""
        if not equity_curve:
            return 0.0

        peak = equity_curve[0]
        max_drawdown = 0.0

        for value in equity_curve:
            if value > peak:
                peak = value

            drawdown = (peak - value) / peak
            if drawdown > max_drawdown:
                max_drawdown = drawdown

        return max_drawdown

    def get_strategy_summary(self) -> Dict:
        """获取策略摘要"""
        if not self.latest_result:
            return {'status': '未执行分析'}

        return {
            'last_analysis_time': self.latest_result.timestamp,
            'current_price': self.latest_result.current_price,
            'market_phase': self.latest_result.market_phase,
            'active_signals': len(self.latest_result.signals),
            'analysis_count': len(self.historical_results),
            'latest_performance': self.latest_result.performance_metrics,
            'configuration': {
                'min_signal_confidence': self.config.min_signal_confidence,
                'macd_parameters': {
                    'fast': self.config.macd_fast,
                    'slow': self.config.macd_slow,
                    'signal': self.config.macd_signal
                }
            }
        }

    def reset(self):
        """重置策略状态"""
        self.latest_result = None
        self.historical_results.clear()
        self.trade_count = 0
        self.winning_trades = 0
        self.total_pnl = 0.0

        # 重置分析器状态
        self.fractal_analyzer.fractals.clear()
        self.fractal_analyzer.strokes.clear()
        self.segment_analyzer.segments.clear()
        self.center_analyzer.centers.clear()
        self.center_analyzer.trends.clear()
        self.divergence_analyzer.divergence_signals.clear()
        self.signal_generator.trading_signals.clear()