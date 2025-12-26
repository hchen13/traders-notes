"""
UI模块 - 负责数据准备阶段的界面显示
"""

import asyncio
import logging
import sys
import time
import io
from collections import deque
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime
from rich.console import Console
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeRemainingColumn
from rich.text import Text
from rich import box


class UILogHandler(logging.Handler):
    """自定义日志处理器，将日志消息发送到UI"""
    def __init__(self, ui_instance):
        super().__init__()
        self.ui_instance = ui_instance
        # 设置更高的级别，确保捕获所有日志
        self.setLevel(logging.DEBUG)
    
    def emit(self, record):
        try:
            msg = self.format(record)
            # 添加日志消息到UI实例
            self.ui_instance.add_log_message(msg, record.levelname)
            
            # 不再传播到其他处理器，避免重复显示
            # return None
        except Exception:
            self.handleError(record)


class DataPreparationUI:
    """数据准备阶段UI管理器"""
    
    def __init__(self, asset: str, lookback_length: int):
        self.console = Console()
        self.asset = asset
        self.lookback_length = lookback_length
        self.status_text = "初始化中..."
        self.start_time = time.time()
        self.progress_value = 0
        # 策略配置字典，默认为空
        self.strategy_config = {}
        
        # 日志相关
        self.log_messages = deque(maxlen=50)  # 保留最近50条日志消息
        self.ui_log_handler = UILogHandler(self)
        self.ui_log_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
        
        # 获取根日志记录器
        self.root_logger = logging.getLogger()
        
        # 添加一条初始化消息
        self.log_messages.append((datetime.now().strftime("%H:%M:%S"), "UI日志系统已初始化", "INFO"))
        
    def add_log_message(self, message: str, level: str = "INFO"):
        """添加日志消息到UI"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        # 根据日志级别设置颜色
        level_styles = {
            "DEBUG": "dim",
            "INFO": "white",
            "WARNING": "yellow",
            "ERROR": "red",
            "CRITICAL": "bold red",
            "PRINT": "cyan"
        }
        
        style = level_styles.get(level, "white")
        
        self.log_messages.append((timestamp, message, style))
    
    def cleanup(self):
        """清理资源，移除日志处理器"""
        # 移除日志处理器
        logging.getLogger().removeHandler(self.ui_log_handler)
        
    def create_layout(self) -> Layout:
        """创建UI布局 - 上半部分左右分布，下半部分为日志区"""
        layout = Layout()
        
        layout.split_column(
            Layout(name="header", size=3),
            Layout(name="top"),  # 上半部分
            Layout(name="logs", size=5),  # 下半部分日志区，高度限制为5行
            Layout(name="footer", size=3),
        )
        
        # 上半部分分为左右两部分
        layout["top"].split_row(
            Layout(name="left", ratio=1),  # 左侧区域
            Layout(name="right", ratio=1),  # 右侧区域
        )
        
        # 左侧：进度和状态合并为一个面板
        # 这里不创建子布局，直接在generate_display中更新整个左侧区域
        
        # 右侧：暂不分配具体内容，在generate_display中分配
        # 这里可以考虑放一些额外的信息，暂时留空
        
        return layout
    
    def create_header(self) -> Panel:
        """创建标题栏"""
        title = Text()
        title.append("🚀 ", style="bold")
        title.append("BITFINEX ARBI", style="bold cyan")
        title.append(" 数据准备", style="bold white")
        title.append(" │ ", style="dim")
        title.append(f"资产: {self.asset}", style="bold yellow")
        title.append(" │ ", style="dim")
        title.append(datetime.now().strftime("%H:%M:%S"), style="bold white")
        
        return Panel(title, style="on grey11", box=box.SIMPLE)
    
    def create_progress_status_panel(self, feed_status=None) -> Panel:
        """创建合并的进度和状态信息面板"""
        # 创建一个包含进度条和状态信息的布局
        content = Layout()
        content.split_column(
            Layout(name="progress_section", size=3),  # 进度条区域
            Layout(name="status_section")  # 状态信息区域
        )
        
        # 进度条
        progress = Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TimeRemainingColumn(),
        )
        
        # 添加进度任务
        task_id = progress.add_task(
            "[cyan]准备数据中...", 
            total=self.lookback_length, 
            completed=self.progress_value
        )
        
        content["progress_section"].update(progress)
        
        # 状态信息
        status_text = Text()
        status_text.append("当前阶段: ", style="dim")
        status_text.append(self.status_text, style="bold green")
        
        if feed_status:
            # 添加数据状态信息
            status_text.append("\n\n数据源状态:\n", style="bold")
            status_text.append(f"  Binance 数据量: {feed_status['reference_queue_length']}/{self.lookback_length}\n", style="green")
            status_text.append(f"  Bitfinex 数据量: {feed_status['target_queue_length']}/{self.lookback_length}\n", style="magenta")
            status_text.append(f"  就绪状态: {'就绪' if feed_status['ready'] else '未就绪'}", 
                              style="bold green" if feed_status['ready'] else "bold yellow")
        
        content["status_section"].update(Panel(status_text, title="系统状态", border_style="green"))
        
        return Panel(content, title="数据准备进度与状态", border_style="cyan")
    
    def create_strategy_config_panel(self) -> Panel:
        """创建策略配置信息面板"""
        config_text = Text()
        
        # 如果有策略配置字典，使用其中的信息
        if self.strategy_config:
            # 策略名称
            strategy_name = self.strategy_config.get('strategy_name', 'Binance-Bitfinex价差回归套利策略')
            config_text.append(f"{strategy_name}\n\n", style="bold cyan")
            
            # 交易所配置
            config_text.append("交易所配置:\n", style="bold")
            ref_market = self.strategy_config.get('reference_market', '永续合约 (USDT)')
            target_market = self.strategy_config.get('target_market', '现货交易 (USD)')
            config_text.append("  Binance: ", style="dim")
            config_text.append(f"{ref_market}\n", style="green")
            config_text.append("  Bitfinex: ", style="dim")
            config_text.append(f"{target_market}\n", style="magenta")
            
            # 策略参数
            config_text.append("\n策略参数:\n", style="bold")
            
            # 资产信息
            config_text.append("  交易资产: ", style="dim")
            config_text.append(f"{self.asset}\n", style="bold yellow")
            
            # 回看周期
            lookback = self.strategy_config.get('lookback_length', self.lookback_length)
            config_text.append("  回看周期: ", style="dim")
            config_text.append(f"{lookback} 条\n", style="bold")
            config_text.append("    (用于计算移动平均和标准差)\n", style="dim")
            
            # 信号平滑周期
            signal_length = self.strategy_config.get('signal_length')
            if signal_length is not None:
                config_text.append("  信号平滑周期: ", style="dim")
                config_text.append(f"{signal_length} 条\n", style="bold")
                config_text.append("    (用于生成交易信号)\n", style="dim")
            else:
                config_text.append("  信号平滑周期: ", style="dim")
                config_text.append("N/A\n", style="red")
            
            # 开仓轨道系数
            mult = self.strategy_config.get('mult')
            if mult is not None:
                config_text.append("  开仓轨道系数: ", style="dim")
                config_text.append(f"{mult}\n", style="bold")
                config_text.append("    (用于计算开仓上下轨)\n", style="dim")
            else:
                config_text.append("  开仓轨道系数: ", style="dim")
                config_text.append("N/A\n", style="red")
            
            # 平仓轨道系数
            mult_close = self.strategy_config.get('mult_close')
            if mult_close is not None and mult != mult_close:
                config_text.append("  平仓轨道系数: ", style="dim")
                config_text.append(f"{mult_close}\n", style="bold")
                config_text.append("    (用于计算平仓上下轨)\n", style="dim")
            
            # 采样间隔
            interval = self.strategy_config.get('interval')
            if interval is not None:
                config_text.append("  采样间隔: ", style="dim")
                config_text.append(f"{interval} 秒\n", style="bold")
                config_text.append("    (价格更新间隔)\n", style="dim")
            else:
                config_text.append("  采样间隔: ", style="dim")
                config_text.append("N/A\n", style="red")
            
            # 最大价差
            max_spread = self.strategy_config.get('max_spread_percent')
            if max_spread is not None:
                config_text.append("  最大价差: ", style="dim")
                config_text.append(f"{max_spread*100:.4f}%\n", style="bold")
                config_text.append("    (超过此价差不交易)\n", style="dim")
            else:
                config_text.append("  最大价差: ", style="dim")
                config_text.append("N/A\n", style="red")
        else:
            # 如果没有配置字典，显示基本信息
            config_text.append("策略配置信息加载中...\n", style="dim")
            config_text.append(f"\n交易资产: {self.asset}\n", style="bold yellow")
            config_text.append(f"回看长度: {self.lookback_length} 条\n", style="bold")
        
        return Panel(config_text, title="策略配置", border_style="blue")
    
    def create_progress_panel(self, feed_status=None) -> Panel:
        """创建进度条面板（保留以防其他代码引用）"""
        return self.create_progress_status_panel(feed_status)
    
    def create_status_panel(self, feed_status=None) -> Panel:
        """创建状态信息面板（保留以防其他代码引用）"""
        return self.create_progress_status_panel(feed_status)
    
    def create_log_panel(self) -> Text:
        """创建日志面板"""
        log_text = Text()
        
        if not self.log_messages:
            log_text.append("等待日志消息...", style="dim")
        else:
            for timestamp, message, style in self.log_messages:
                # 提取消息的关键部分（去掉时间戳和记录器名称，因为已经显示了）
                parts = message.split(" - ")
                level = "INFO"  # 默认级别
                clean_message = message
                
                if len(parts) >= 3:
                    level = parts[1]  # 获取日志级别
                    clean_message = " - ".join(parts[2:])  # 只保留levelname和message部分
                    # 对于INFO级别的日志，可以进一步简化
                    if level == "INFO":
                        clean_message = clean_message
                
                # 根据级别调整颜色，使错误更容易识别
                display_style = style
                if level == "ERROR":
                    display_style = "bold red"
                elif level == "WARNING":
                    display_style = "yellow"
                
                log_text.append(f"[{timestamp}] ", style="dim")
                log_text.append(f"{clean_message}\n", style=display_style)
        
        return log_text
    
    def create_footer(self) -> Panel:
        """创建底部状态栏"""
        uptime = time.time() - self.start_time
        minutes, seconds = divmod(int(uptime), 60)
        
        footer_text = Text()
        footer_text.append("⏱ ", style="bold")
        footer_text.append(f"运行时间: {minutes:02d}:{seconds:02d}", style="bold")
        footer_text.append(" │ ", style="dim")
        footer_text.append("数据准备完成后程序将自动退出", style="dim")
        
        return Panel(footer_text, style="on grey11", box=box.SIMPLE)
    
    def update_progress(self, feed_status):
        """更新进度值"""
        if feed_status:
            # 取两个队列的最小值作为进度
            min_progress = min(feed_status["reference_queue_length"], feed_status["target_queue_length"])
            self.progress_value = min(min_progress, self.lookback_length)
    
    def generate_display(self, feed_status=None) -> Layout:
        """生成完整的显示内容"""
        layout = self.create_layout()
        layout["header"].update(self.create_header())
        layout["left"].update(self.create_progress_status_panel(feed_status))
        layout["footer"].update(self.create_footer())
        
        # 将日志面板移到底部
        layout["logs"].update(Panel(
            self.create_log_panel(), 
            title="📋 实时日志", 
            border_style="magenta"
        ))
        
        # 右侧区域显示策略配置信息
        layout["right"].update(self.create_strategy_config_panel())
        
        return layout
    
    def set_status(self, status: str):
        """设置状态文本"""
        self.status_text = status
        
    def set_strategy_config(self, config_dict: dict):
        """
        设置策略配置字典
        
        Args:
            config_dict: 包含策略参数的字典，如 {
                'strategy_name': 'Binance-Bitfinex价差回归套利策略',
                'reference_market': '永续合约 (USDT)',
                'target_market': '现货交易 (USD)',
                'lookback_length': 60,
                'signal_length': 5,
                'mult': 1.0,
                'max_spread_percent': 0.005
            }
        """
        self.strategy_config = config_dict
    
    def print_completion_message(self):
        """打印完成消息"""
        self.console.print("\n[bold green]✓ 数据准备完成，程序退出[/bold green]\n")


def prepare_log_capture(asset: str, lookback_length: int):
    """
    准备日志捕获，在UI初始化之前设置
    
    Args:
        asset: 资产名称
        lookback_length: 回看长度
    
    Returns:
        UI实例和清理函数
    """
    # 创建UI管理器
    ui = DataPreparationUI(asset, lookback_length)
    
    # 延迟添加日志处理器，直到UI启动后再添加
    def delayed_setup():
        root_logger = logging.getLogger()
        root_logger.addHandler(ui.ui_log_handler)
        
        # 禁用默认处理器的输出，但保留一些高级别日志到终端
        for handler in root_logger.handlers:
            if handler is not ui.ui_log_handler:
                handler.setLevel(logging.WARNING)  # 只显示警告和错误级别到终端
    
    # 设置延迟初始化标记
    ui.delayed_setup = delayed_setup
    
    # 返回UI实例和清理函数
    return ui, lambda: ui.cleanup()
