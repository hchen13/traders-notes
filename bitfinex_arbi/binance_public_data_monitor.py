#!/usr/bin/env python3
"""
Binance Public Data TUI Monitor

实时监控 Binance 永续合约的 orderbook 和 trades 数据
使用 Rich 库构建终端 UI 界面
"""

import asyncio
import logging
import sys
import os
import time

# 禁用 SDK 日志输出，避免干扰 UI
logging.getLogger('sdk.binance').setLevel(logging.WARNING)
from datetime import datetime
from typing import Optional

# 添加父目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    import psutil
    from rich.console import Console
    from rich.layout import Layout
    from rich.live import Live
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text
    from rich.style import Style
    from rich import box
except ImportError:
    print("请安装依赖: pip install rich psutil")
    sys.exit(1)

from sdk.binance import BinanceAdapter


# 颜色主题
COLORS = {
    'bid': 'green',
    'ask': 'red',
    'buy': 'bold green',
    'sell': 'bold red',
    'header': 'bold cyan',
    'value': 'yellow',
    'label': 'dim white',
    'highlight': 'bold magenta',
    'warning': 'bold yellow',
    'success': 'bold green',
    'error': 'bold red',
}


class BinanceMonitor:
    """Binance 数据监控器"""

    def __init__(self):
        self.adapter = BinanceAdapter()
        self.adapter.trades_window = 60.0  # 60秒缓存窗口
        self.console = Console()
        self.running = True
        self.start_time = time.time()
        self.symbol = "BTCUSDT"  # Binance永续合约
        self.display_name = "BTC-PERP"
        
        # EMA 平滑器用于系统指标
        self._ema_alpha = 0.2  # EMA 平滑系数 (越小越平滑)
        self._cpu_ema: Optional[float] = None
        self._mem_ema: Optional[float] = None
        self._process = psutil.Process()  # 当前进程
    
    def _update_ema(self, current: float, ema: Optional[float]) -> float:
        """更新 EMA 值"""
        if ema is None:
            return current
        return self._ema_alpha * current + (1 - self._ema_alpha) * ema

    def create_layout(self) -> Layout:
        """创建布局"""
        layout = Layout()

        # 顶部标题栏
        layout.split_column(
            Layout(name="header", size=3),
            Layout(name="body"),
            Layout(name="footer", size=3),
        )

        # 主体分为左右两部分
        layout["body"].split_row(
            Layout(name="left", ratio=1),
            Layout(name="right", ratio=1),
        )

        # 左边：Orderbook
        layout["left"].split_column(
            Layout(name="orderbook", ratio=3),
            Layout(name="orderbook_summary", ratio=1),
        )

        # 右边：Trades
        layout["right"].split_column(
            Layout(name="trades", ratio=3),
            Layout(name="trades_summary", ratio=1),
        )

        return layout

    def create_header(self) -> Panel:
        """创建标题栏"""
        uptime = time.time() - self.start_time
        hours, remainder = divmod(int(uptime), 3600)
        minutes, seconds = divmod(remainder, 60)

        title = Text()
        title.append("🚀 ", style="bold")
        title.append("BINANCE", style="bold cyan")
        title.append(" Public Data Monitor ", style="bold white")
        title.append("│ ", style="dim")
        title.append(self.display_name, style="bold yellow")
        title.append(" │ ", style="dim")
        title.append(f"Uptime: {hours:02d}:{minutes:02d}:{seconds:02d}", style="dim green")
        title.append(" │ ", style="dim")
        title.append(datetime.now().strftime("%H:%M:%S"), style="bold white")

        return Panel(title, style="on grey11", box=box.SIMPLE)

    @staticmethod
    def format_usd_value(value: float) -> str:
        """格式化美元金额为 K/M 格式"""
        if value >= 1_000_000:
            return f"${value/1_000_000:.1f}M"
        elif value >= 1_000:
            return f"${value/1_000:.1f}K"
        else:
            return f"${value:.0f}"

    def create_orderbook_table(self) -> Panel:
        """创建 Orderbook 表格"""
        try:
            # 直接访问缓存，避免 async
            symbol = self.symbol
            if symbol not in self.adapter.cache:
                return Panel(Text("等待数据...", style="dim"), title="📊 Orderbook")

            orderbook = self.adapter.cache[symbol].get('orderbook')
            if not orderbook:
                return Panel(Text("等待数据...", style="dim"), title="📊 Orderbook")

            bids = orderbook.get('bids', [])[:10]
            asks = orderbook.get('asks', [])[:10]
            timestamp = orderbook.get('timestamp', 0)
            
            # 获取symbol精度信息
            symbol_info = self.adapter.get_symbol_info(symbol)
            price_precision = symbol_info['price_precision'] if symbol_info else 2
            quantity_precision = symbol_info['quantity_precision'] if symbol_info else 3

            # 计算最大 qty 用于背景填充比例
            all_qtys = [item[1] for item in bids] + [item[1] for item in asks]
            max_qty = max(all_qtys) if all_qtys else 1

            # 创建表格
            table = Table(
                box=box.ROUNDED,
                show_header=True,
                header_style="bold cyan",
                expand=True,
                padding=(0, 1),
            )

            # BID 列（左侧显示）
            table.add_column("Depth", justify="right", style="dim green", width=8)
            table.add_column("Qty", justify="right", width=12)
            table.add_column("BID", justify="right", style=COLORS['bid'], width=14)
            table.add_column("│", justify="center", style="dim", width=1)
            # ASK 列（右侧显示）- Binance 没有 count 信息，移除 "#" 列
            table.add_column("ASK", justify="right", style=COLORS['ask'], width=14)
            table.add_column("Qty", justify="right", width=12)
            table.add_column("Depth", justify="right", style="dim red", width=8)

            # asks 已按升序排列，asks[0] 是 best ask（最低价）
            max_rows = max(len(asks), len(bids))
            for i in range(max_rows):
                # ASK 数据
                ask_depth = ""
                ask_qty_text = Text()
                ask_price = ""

                if i < len(asks):
                    item = asks[i]
                    price, qty = item[0], item[1]
                    depth_usd = price * qty

                    # 使用完整精度显示价格和数量
                    price_fmt = f"{price:.{price_precision}f}"
                    qty_fmt = f"{qty:.{quantity_precision}f}"
                    
                    ask_price = f"${price_fmt}"
                    ask_qty_text = Text(qty_fmt)
                    ask_depth = self.format_usd_value(depth_usd)

                    # 背景填充比例
                    fill_ratio = qty / max_qty
                    # 使用不同深度的红色背景
                    if fill_ratio > 0.7:
                        ask_qty_text.style = "on red"
                    elif fill_ratio > 0.4:
                        ask_qty_text.style = "on dark_red"
                    elif fill_ratio > 0.2:
                        ask_qty_text.style = "on grey30"
                    else:
                        ask_qty_text.style = "dim red"

                # BID 数据
                bid_price = ""
                bid_qty_text = Text()
                bid_depth = ""

                if i < len(bids):
                    item = bids[i]
                    price, qty = item[0], item[1]
                    depth_usd = price * qty

                    # 使用完整精度显示价格和数量
                    price_fmt = f"{price:.{price_precision}f}"
                    qty_fmt = f"{qty:.{quantity_precision}f}"
                    
                    bid_price = f"${price_fmt}"
                    bid_qty_text = Text(qty_fmt)
                    bid_depth = self.format_usd_value(depth_usd)

                    # 背景填充比例
                    fill_ratio = qty / max_qty
                    if fill_ratio > 0.7:
                        bid_qty_text.style = "on green"
                    elif fill_ratio > 0.4:
                        bid_qty_text.style = "on dark_green"
                    elif fill_ratio > 0.2:
                        bid_qty_text.style = "on grey30"
                    else:
                        bid_qty_text.style = "dim green"

                table.add_row(
                    bid_depth, bid_qty_text, bid_price,
                    "│",
                    ask_price, ask_qty_text, ask_depth
                )

            # 更新时间
            update_time = datetime.fromtimestamp(timestamp).strftime('%H:%M:%S.%f')[:-3]
            title = f"📊 Orderbook [dim](Updated: {update_time})[/dim]"

            return Panel(table, title=title, border_style="cyan")

        except Exception as e:
            return Panel(Text(f"Error: {e}", style="red"), title="📊 Orderbook")

    def create_orderbook_summary(self) -> Panel:
        """创建 Orderbook 总结"""
        try:
            symbol = self.symbol
            if symbol not in self.adapter.cache:
                return Panel(Text("等待数据...", style="dim"), title="📈 Summary")

            orderbook = self.adapter.cache[symbol].get('orderbook')
            if not orderbook:
                return Panel(Text("等待数据...", style="dim"), title="📈 Summary")

            bids = orderbook.get('bids', [])
            asks = orderbook.get('asks', [])

            if not bids or not asks:
                return Panel(Text("数据不完整", style="dim"), title="📈 Summary")

            best_bid = bids[0][0]
            best_ask = asks[0][0]
            spread = best_ask - best_bid
            mid_price = (best_bid + best_ask) / 2
            spread_bps = (spread / best_bid) * 10000
            spread_pct = (spread / mid_price) * 100  # 百分比：delta / mid

            # 计算总数量和总价值
            total_bid_qty = sum(item[1] for item in bids)
            total_ask_qty = sum(item[1] for item in asks)
            total_bid_usd = sum(item[0] * item[1] for item in bids)
            total_ask_usd = sum(item[0] * item[1] for item in asks)
            imbalance = (total_bid_qty - total_ask_qty) / (total_bid_qty + total_ask_qty) * 100

            # 获取精度
            symbol_info = self.adapter.get_symbol_info(symbol)
            price_precision = symbol_info['price_precision'] if symbol_info else 2

            # 创建摘要表格
            table = Table(box=None, show_header=False, expand=True, padding=(0, 1))
            table.add_column("Label", style="dim")
            table.add_column("Value", style="bold yellow", justify="right")
            table.add_column("Label2", style="dim")
            table.add_column("Value2", style="bold yellow", justify="right")

            # 使用完整精度显示价格
            mid_fmt = f"{mid_price:.{price_precision}f}"
            spread_fmt = f"{spread:.{price_precision}f}"
            bid_fmt = f"{best_bid:.{price_precision}f}"
            ask_fmt = f"{best_ask:.{price_precision}f}"

            table.add_row(
                "Mid Price:", f"${mid_fmt}",
                "Spread:", f"${spread_fmt} ({spread_pct:.4f}% / {spread_bps:.2f}bps)"
            )
            table.add_row(
                "Best Bid:", f"[green]${bid_fmt}[/green]",
                "Best Ask:", f"[red]${ask_fmt}[/red]"
            )
            table.add_row(
                "Bid Depth:", f"{total_bid_qty:.4f} ({self.format_usd_value(total_bid_usd)})",
                "Ask Depth:", f"{total_ask_qty:.4f} ({self.format_usd_value(total_ask_usd)})"
            )

            imbalance_style = "green" if imbalance > 0 else "red"
            imbalance_text = f"[{imbalance_style}]{imbalance:+.1f}%[/{imbalance_style}]"
            table.add_row(
                "Levels:", f"{len(bids)}/{len(asks)}",
                "Imbalance:", imbalance_text
            )

            return Panel(table, title="📈 Summary", border_style="cyan")

        except Exception as e:
            return Panel(Text(f"Error: {e}", style="red"), title="📈 Summary")

    def create_trades_table(self) -> Panel:
        """创建 Trades 表格"""
        try:
            symbol = self.symbol
            if symbol not in self.adapter.cache:
                return Panel(Text("等待数据...", style="dim"), title="💹 Recent Trades")

            trades_deque = self.adapter.cache[symbol].get('trades')
            if not trades_deque:
                return Panel(Text("等待数据...", style="dim"), title="💹 Recent Trades")

            # 转换为列表并反转（最新在前）
            trades = list(trades_deque)[-15:][::-1]

            if not trades:
                return Panel(Text("暂无交易", style="dim"), title="💹 Recent Trades")

            # 获取精度
            symbol_info = self.adapter.get_symbol_info(symbol)
            price_precision = symbol_info['price_precision'] if symbol_info else 2
            quantity_precision = symbol_info['quantity_precision'] if symbol_info else 3

            # 创建表格
            table = Table(
                box=box.ROUNDED,
                show_header=True,
                header_style="bold cyan",
                expand=True,
                padding=(0, 1),
            )

            table.add_column("Time", justify="center", style="dim", width=10)
            table.add_column("Side", justify="center", width=6)
            table.add_column("Price", justify="right", width=14)
            table.add_column("Amount", justify="right", width=12)
            table.add_column("Value", justify="right", style="dim", width=14)

            for trade in trades:
                trade_time = datetime.fromtimestamp(trade['timestamp'] / 1000).strftime('%H:%M:%S')
                side = trade['side'].upper()
                side_style = COLORS['buy'] if side == 'BUY' else COLORS['sell']
                
                # 使用完整精度显示价格和数量
                price_fmt = f"{trade['price']:.{price_precision}f}"
                amount_fmt = f"{abs(trade['quantity']):.{quantity_precision}f}"
                value = abs(trade['quantity']) * trade['price']
                
                price = f"${price_fmt}"
                amount = amount_fmt
                # 固定格式，避免宽度变化
                value_fmt = f"${value:>12,.2f}"

                table.add_row(
                    trade_time,
                    f"[{side_style}]{side}[/{side_style}]",
                    price,
                    amount,
                    value_fmt
                )

            return Panel(table, title=f"💹 Recent Trades ({len(trades_deque)} cached)", border_style="magenta")

        except Exception as e:
            return Panel(Text(f"Error: {e}", style="red"), title="💹 Recent Trades")

    def create_trades_summary(self) -> Panel:
        """创建 Trades 统计"""
        try:
            symbol = self.symbol
            if symbol not in self.adapter.cache:
                return Panel(Text("等待数据...", style="dim"), title="📊 Trade Stats")

            trades_deque = self.adapter.cache[symbol].get('trades')
            if not trades_deque:
                return Panel(Text("等待数据...", style="dim"), title="📊 Trade Stats")

            trades = list(trades_deque)
            if not trades:
                return Panel(Text("暂无交易", style="dim"), title="📊 Trade Stats")

            # 获取精度
            symbol_info = self.adapter.get_symbol_info(symbol)
            quantity_precision = symbol_info['quantity_precision'] if symbol_info else 3

            # 统计
            buy_count = sum(1 for t in trades if t['side'] == 'buy')
            sell_count = sum(1 for t in trades if t['side'] == 'sell')

            buy_volume = sum(abs(t['quantity']) for t in trades if t['side'] == 'buy')
            sell_volume = sum(abs(t['quantity']) for t in trades if t['side'] == 'sell')
            net_volume = buy_volume - sell_volume

            buy_value = sum(abs(t['quantity']) * t['price'] for t in trades if t['side'] == 'buy')
            sell_value = sum(abs(t['quantity']) * t['price'] for t in trades if t['side'] == 'sell')

            time_span = (trades[-1]['timestamp'] - trades[0]['timestamp']) / 1000

            # 创建摘要表格
            table = Table(box=None, show_header=False, expand=True, padding=(0, 1))
            table.add_column("Label", style="dim")
            table.add_column("Value", justify="right")
            table.add_column("Label2", style="dim")
            table.add_column("Value2", justify="right")

            # 使用完整精度显示成交量
            buy_vol_fmt = f"{buy_volume:.{quantity_precision}f}"
            sell_vol_fmt = f"{sell_volume:.{quantity_precision}f}"
            net_vol_fmt = f"{net_volume:+.{quantity_precision}f}"

            table.add_row(
                "Buys:", f"[green]{buy_count}[/green]",
                "Sells:", f"[red]{sell_count}[/red]"
            )
            table.add_row(
                "Buy Vol:", f"[green]{buy_vol_fmt}[/green]",
                "Sell Vol:", f"[red]{sell_vol_fmt}[/red]"
            )

            net_style = "green" if net_volume > 0 else "red"
            pressure = "BUY" if net_volume > 0 else "SELL"
            table.add_row(
                "Net Vol:", f"[{net_style}]{net_vol_fmt}[/{net_style}]",
                "Pressure:", f"[{net_style}]{pressure}[/{net_style}]"
            )
            table.add_row(
                "Buy $:", f"[green]${buy_value:,.0f}[/green]",
                "Sell $:", f"[red]${sell_value:,.0f}[/red]"
            )
            table.add_row(
                "Time Span:", f"{time_span:.1f}s",
                "Count:", f"{len(trades)}"
            )

            return Panel(table, title="📊 Trade Stats (60s window)", border_style="magenta")

        except Exception as e:
            return Panel(Text(f"Error: {e}", style="red"), title="📊 Trade Stats")

    def create_footer(self) -> Panel:
        """创建底部状态栏 - 包含系统指标和推送统计"""
        try:
            # 系统指标 (EMA 平滑)
            raw_cpu = psutil.cpu_percent(interval=None)
            self._cpu_ema = self._update_ema(raw_cpu, self._cpu_ema)
            proc_mem = self._process.memory_info()
            proc_mem_mb = proc_mem.rss / (1024 * 1024)
            self._mem_ema = self._update_ema(proc_mem_mb, self._mem_ema)

            # 推送统计
            stats = self.adapter.get_push_stats()
            ob_freq = f"{1/stats['orderbook_avg_interval']:.1f}/s" if stats['orderbook_avg_interval'] > 0 else "N/A"
            tr_freq = f"{1/stats['trades_avg_interval']:.2f}/s" if stats['trades_avg_interval'] > 0 else "N/A"
            ob_avg = f"{stats['orderbook_avg_interval']*1000:.0f}ms" if stats['orderbook_avg_interval'] > 0 else "N/A"
            tr_avg = f"{stats['trades_avg_interval']*1000:.0f}ms" if stats['trades_avg_interval'] > 0 else "N/A"

            # 连接状态
            ws_connected = False
            if self.adapter.ws is not None:
                if hasattr(self.adapter.ws, 'open'):
                    ws_connected = bool(self.adapter.ws.open)
                elif hasattr(self.adapter.ws, 'closed'):
                    ws_connected = not self.adapter.ws.closed
                else:
                    ws_connected = True

            # CPU/MEM 样式
            cpu_style = "green" if self._cpu_ema < 50 else ("yellow" if self._cpu_ema < 80 else "red")
            mem_style = "green" if self._mem_ema < 100 else ("yellow" if self._mem_ema < 500 else "red")

            status = Text()
            if ws_connected:
                status.append("●", style="bold green")
                status.append("Connected", style="green")
            else:
                status.append("●", style="bold red")
                status.append("Disconnected", style="red")
            status.append(" │ ", style="dim")
            status.append("OB:", style="dim")
            status.append(f"{ob_freq}", style="cyan")
            status.append(f"({ob_avg})", style="dim cyan")
            status.append(" │ ", style="dim")
            status.append("TR:", style="dim")
            status.append(f"{tr_freq}", style="magenta")
            status.append(f"({tr_avg})", style="dim magenta")
            status.append(" │ ", style="dim")
            status.append(f"CPU:", style="dim")
            status.append(f"{self._cpu_ema:.0f}%", style=cpu_style)
            status.append(" │ ", style="dim")
            status.append(f"MEM:", style="dim")
            status.append(f"{self._mem_ema:.0f}MB", style=mem_style)
            status.append(" │ ", style="dim")
            status.append("Ctrl+C", style="bold")
            status.append(" exit", style="dim")

            return Panel(status, style="on grey11", box=box.SIMPLE)

        except Exception as e:
            return Panel(Text(f"Error: {e}", style="red"), box=box.SIMPLE)

    def generate_display(self, layout: Layout) -> Layout:
        """生成显示内容"""
        layout["header"].update(self.create_header())
        layout["orderbook"].update(self.create_orderbook_table())
        layout["orderbook_summary"].update(self.create_orderbook_summary())
        layout["trades"].update(self.create_trades_table())
        layout["trades_summary"].update(self.create_trades_summary())
        layout["footer"].update(self.create_footer())
        return layout

    async def run(self):
        """运行监控器"""
        self.console.print("\n[bold cyan]🚀 Starting Binance Monitor...[/bold cyan]\n")
        
        try:
            # 订阅数据
            self.console.print(f"[dim]Symbol: {self.symbol} ({self.display_name})[/dim]")
            self.console.print("[dim]Channels: @depth@100ms, @aggTrade[/dim]")
            self.console.print("[dim]Connecting...[/dim]")
            
            await self.adapter.subscribe("BTC")
            self.console.print("[green]✓ Subscribed successfully[/green]")
            
            # 等待初始数据
            self.console.print("[dim]Waiting for initial data...[/dim]")
            await asyncio.sleep(2)
            self.console.print("[green]✓ Ready[/green]\n")

            # 创建布局
            layout = self.create_layout()

            # 启动实时显示
            with Live(
                self.generate_display(layout),
                console=self.console,
                refresh_per_second=10,
                screen=True,
            ) as live:
                while self.running:
                    try:
                        live.update(self.generate_display(layout))
                        await asyncio.sleep(0.1)
                    except asyncio.CancelledError:
                        break

        except asyncio.CancelledError:
            pass  # 正常退出
        except KeyboardInterrupt:
            pass  # 正常退出
        except Exception as e:
            self.console.print(f"\n[red]❌ Error: {e}[/red]")
            import traceback
            traceback.print_exc()
        finally:
            self.running = False
            try:
                await self.adapter.close()
            except Exception:
                pass  # 忽略关闭时的错误


async def main():
    """主函数"""
    monitor = BinanceMonitor()
    try:
        await monitor.run()
    except KeyboardInterrupt:
        pass
    finally:
        monitor.console.print("\n[green]✓ Goodbye![/green]")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n✓ Exited")
