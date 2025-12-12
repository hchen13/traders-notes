"""
DOM 解析器

负责从页面 DOM 中提取订单簿、持仓、委托等数据
支持英文和中文界面
"""

import re
import time
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from playwright.async_api import Page

from ..models import (
    OrderBook, OrderBookLevel, FundingRate, Ticker,
    Account, Position, Order
)
from ..exceptions import ElementNotFoundError, ParseError


def _parse_number(text: str) -> float:
    """解析数字字符串，处理 K/M/B 后缀和逗号"""
    if not text or text == "--" or text == "N/A" or text == "$--":
        return 0.0

    text = text.strip().replace(",", "").replace("$", "").replace("%", "")

    # 处理 K/M/B 后缀
    multiplier = 1
    if text.endswith("K"):
        multiplier = 1000
        text = text[:-1]
    elif text.endswith("M"):
        multiplier = 1_000_000
        text = text[:-1]
    elif text.endswith("B"):
        multiplier = 1_000_000_000
        text = text[:-1]

    try:
        return float(text) * multiplier
    except ValueError:
        return 0.0


def _parse_countdown(text: str) -> int:
    """解析倒计时字符串 (HH:MM:SS) 为秒数"""
    match = re.match(r"(\d+):(\d+):(\d+)", text)
    if match:
        h, m, s = map(int, match.groups())
        return h * 3600 + m * 60 + s
    return 0


class DOMParser:
    """DOM 数据解析器"""

    def __init__(self, page: "Page"):
        self._page = page

    async def parse_orderbook(self, symbol: str, depth: int = 8) -> OrderBook:
        """
        解析订单簿数据

        Returns:
            OrderBook 对象
        """
        asks = []
        bids = []

        try:
            print("[DEBUG] 开始解析订单簿...")
            
            # 直接查找订单簿中所有带 cursor=pointer 且包含价格格式的行
            # 价格格式: XX,XXX.XX (如 92,339.06)
            
            # 方案: 找到订单簿表头，然后定位数据区域
            # 表头文本是 "价格(USDT)"，找到它的容器
            price_header = self._page.locator('text=价格(USDT)').first
            if await price_header.count() == 0:
                price_header = self._page.locator('text=Price(USDT)').first
            
            if await price_header.count() == 0:
                raise ParseError("找不到订单簿表头")
            
            print("[DEBUG] 找到价格表头")
            
            # 从表头往上找到数据容器
            # 结构: 价格(USDT) -> 表头行 -> 数据容器
            header_row = price_header.locator('xpath=..')
            data_container = header_row.locator('xpath=..')
            
            # 调试: 输出数据容器的文本
            container_text = await data_container.text_content()
            print(f"[DEBUG] 数据容器文本长度: {len(container_text)}")
            
            # 查找所有价格行 - 它们都有 cursor=pointer 属性
            price_rows = data_container.locator('[cursor=pointer]')
            total_rows = await price_rows.count()
            print(f"[DEBUG] 找到 {total_rows} 个价格行")
            
            if total_rows == 0:
                raise ParseError("找不到订单簿数据行")
            
            # 收集所有行的数据
            all_rows_data = []
            for i in range(total_rows):
                row = price_rows.nth(i)
                row_text = await row.text_content()
                
                # 尝试获取子元素文本
                cells = row.locator('> *')
                cell_count = await cells.count()
                
                if cell_count >= 3:
                    texts = await cells.all_text_contents()
                    all_rows_data.append({
                        'index': i,
                        'texts': texts,
                        'raw': row_text
                    })
                    print(f"[DEBUG] 行{i}: {texts[:3] if len(texts) >= 3 else texts}")
                elif cell_count > 0:
                    # 可能是中间价格行
                    texts = await cells.all_text_contents()
                    print(f"[DEBUG] 行{i} (中间?): {texts}")
            
            # 找到中间价格行的位置 (通常只有2-3个子元素，且包含当前价格)
            mid_index = -1
            for i, row_data in enumerate(all_rows_data):
                if len(row_data['texts']) < 3 or len(row_data['texts']) == 3 and not any(c.isdigit() for c in row_data['texts'][1]):
                    mid_index = i
                    break
            
            if mid_index == -1:
                # 如果没找到中间行，假设前半是卖单，后半是买单
                mid_index = len(all_rows_data) // 2
            
            print(f"[DEBUG] 中间行索引: {mid_index}")
            
            # 解析卖单 (中间行之前的数据)
            for row_data in all_rows_data[:mid_index]:
                texts = row_data['texts']
                if len(texts) >= 3:
                    asks.append(OrderBookLevel(
                        price=_parse_number(texts[0]),
                        amount=_parse_number(texts[1]),
                        total=_parse_number(texts[2])
                    ))
            
            # 卖单反转 (页面显示从高到低，我们要从低到高)
            asks.reverse()
            print(f"[DEBUG] 解析到 {len(asks)} 个卖单")
            
            # 解析买单 (中间行之后的数据)
            for row_data in all_rows_data[mid_index+1:]:
                texts = row_data['texts']
                if len(texts) >= 3:
                    bids.append(OrderBookLevel(
                        price=_parse_number(texts[0]),
                        amount=_parse_number(texts[1]),
                        total=_parse_number(texts[2])
                    ))
            
            print(f"[DEBUG] 解析到 {len(bids)} 个买单")

        except Exception as e:
            print(f"[DEBUG] 解析出错: {e}")
            import traceback
            traceback.print_exc()
            # 备用方案
            try:
                asks, bids = await self._parse_orderbook_fallback(depth)
            except:
                raise ParseError(f"解析订单簿失败: {e}")

        return OrderBook(
            symbol=symbol,
            timestamp=int(time.time() * 1000),
            asks=asks[:depth],
            bids=bids[:depth]
        )

    async def _parse_orderbook_fallback(self, depth: int) -> tuple:
        """备用订单簿解析方案"""
        asks = []
        bids = []
        
        # 从页面 snapshot 提取订单簿数据
        # 查找 Order Book 标签
        order_book_tab = self._page.locator('text=Order Book').first
        
        # 获取订单簿区域的所有文本
        container = order_book_tab.locator('xpath=ancestor::*[3]')
        
        # 查找所有价格格式的文本 (如 92,404.03)
        price_pattern = re.compile(r'\d{2,3},\d{3}\.\d{2}')
        
        all_text = await container.text_content()
        prices = price_pattern.findall(all_text)
        
        # 简单解析：假设价格交替出现
        for i, price in enumerate(prices[:depth*2]):
            level = OrderBookLevel(
                price=_parse_number(price),
                amount=0,
                total=0
            )
            if i < depth:
                asks.append(level)
            else:
                bids.append(level)
        
        return asks, bids

    async def parse_funding_rate(self, symbol: str) -> FundingRate:
        """解析资金费率"""
        try:
            # 英文标签: "Funding Rate / Countdown"
            # 从顶部信息栏提取
            funding_text = await self._get_text_by_label_patterns([
                "Funding Rate / Countdown",
                "Funding Rate",
                "资金费率"
            ])
            
            if funding_text:
                # 解析格式: "0.0236% / 00:06:39" 或直接是数值
                parts = funding_text.split("/")
                rate_str = parts[0].strip().replace("%", "")
                countdown_str = parts[1].strip() if len(parts) > 1 else "00:00:00"
                
                rate = float(rate_str) / 100  # 转换为小数
                countdown = _parse_countdown(countdown_str)
            else:
                rate = 0.0
                countdown = 0

            # 计算下次结算时间
            next_funding_time = int(time.time() * 1000) + countdown * 1000

            return FundingRate(
                symbol=symbol,
                rate=rate,
                countdown=countdown,
                next_funding_time=next_funding_time
            )

        except Exception as e:
            raise ParseError(f"解析资金费率失败: {e}")

    async def parse_ticker(self, symbol: str) -> Ticker:
        """解析行情摘要"""
        try:
            # 从顶部信息栏获取数据
            # 英文标签映射
            index_price = await self._get_text_by_label_patterns(["Index Price", "指数价格"]) or "0"
            mark_price = await self._get_text_by_label_patterns(["Mark Price", "标记价格"]) or "0"
            change_24h = await self._get_text_by_label_patterns(["24h Change", "24h 涨跌"]) or "0%"
            high_24h = await self._get_text_by_label_patterns(["24h High", "24h 最高价"]) or "0"
            low_24h = await self._get_text_by_label_patterns(["24h Low", "24h 最低价"]) or "0"
            volume_24h = await self._get_text_by_label_patterns(["24h Volume", "24h 成交量"]) or "0"
            turnover_24h = await self._get_text_by_label_patterns(["24h Turnover", "24h 成交额"]) or "0"
            open_interest = await self._get_text_by_label_patterns(["Open Interest", "合约持仓量"]) or "0"

            # 获取最新价格 (页面顶部大字显示的价格)
            last_price = 0.0
            try:
                # 查找大号价格显示
                price_elem = self._page.locator('text=/^\\d{2,3},\\d{3}\\.\\d{2}$/').first
                last_text = await price_elem.text_content(timeout=2000)
                last_price = _parse_number(last_text)
            except:
                # 备用方案
                try:
                    title = await self._page.title()
                    # 标题格式: "92,404.03 | BTCUSDT | ..."
                    price_match = re.search(r'([\d,]+\.\d+)', title)
                    if price_match:
                        last_price = _parse_number(price_match.group(1))
                except:
                    pass

            return Ticker(
                symbol=symbol,
                last=last_price,
                index_price=_parse_number(index_price),
                mark_price=_parse_number(mark_price),
                change_24h=_parse_number(change_24h.replace("%", "").replace("+", "")) / 100,
                high_24h=_parse_number(high_24h),
                low_24h=_parse_number(low_24h),
                volume_24h=_parse_number(volume_24h),
                turnover_24h=_parse_number(turnover_24h),
                open_interest=_parse_number(open_interest)
            )

        except Exception as e:
            raise ParseError(f"解析行情失败: {e}")

    async def parse_account(self) -> Account:
        """解析账户信息"""
        try:
            # 英文标签
            fund_balance = await self._get_text_by_label_patterns(["Funding Account", "资金账户"]) or "0"
            trade_balance = await self._get_text_by_label_patterns(["Trading Account", "交易账户"]) or "0"
            available_margin = await self._get_text_by_label_patterns(["Available (Cross)", "Available", "全仓可用"]) or "0"
            leverage = await self._get_text_by_label_patterns(["Leverage", "账户杠杆"]) or "0"
            margin_ratio = await self._get_text_by_label_patterns(["Margin Rate", "Margin Ratio", "保证金率"]) or "0"
            unrealized_pnl = await self._get_text_by_label_patterns(["Unrealized PNL", "未实现盈亏"]) or "0"
            position_value = await self._get_text_by_label_patterns(["Position Value", "仓位价值"]) or "0"
            maintenance_margin = await self._get_text_by_label_patterns(["Maintenance Margin", "维持保证金"]) or "0"

            return Account(
                fund_balance=_parse_number(fund_balance),
                trade_balance=_parse_number(trade_balance),
                available_margin=_parse_number(available_margin),
                leverage=_parse_number(leverage.replace("X", "").replace("x", "")),
                margin_ratio=_parse_number(margin_ratio.replace("%", "")) / 100 if "%" in margin_ratio else _parse_number(margin_ratio),
                unrealized_pnl=_parse_number(unrealized_pnl),
                position_value=_parse_number(position_value),
                maintenance_margin=_parse_number(maintenance_margin)
            )

        except Exception as e:
            raise ParseError(f"解析账户信息失败: {e}")

    async def parse_positions(self, symbol: Optional[str] = None) -> list[Position]:
        """解析持仓列表"""
        positions = []

        try:
            # 点击持仓标签 (英文/中文)
            position_tab = self._page.locator('text=/Open Positions|当前持仓/').first
            await position_tab.click()
            await self._page.wait_for_timeout(500)

            # 检查是否有持仓数据
            no_data = self._page.locator('text=/No Data|暂无数据/')
            if await no_data.count() > 0:
                return []

            # 获取持仓表格行
            table = self._page.locator('table').first
            rows = table.locator('tbody tr')
            row_count = await rows.count()

            for i in range(row_count):
                row = rows.nth(i)
                cells = row.locator('td')
                cell_texts = await cells.all_text_contents()

                if len(cell_texts) < 10:
                    continue

                pos_symbol = cell_texts[0].strip().replace("/", "")
                if symbol and pos_symbol != symbol.upper():
                    continue

                # 解析方向
                side = "long" if "Long" in cell_texts[1] or "多" in cell_texts[1] else "short"
                mode = "cross" if "Cross" in cell_texts[1] or "全仓" in cell_texts[1] else "isolated"

                positions.append(Position(
                    symbol=pos_symbol,
                    side=side,
                    mode=mode,
                    size=_parse_number(cell_texts[2]),
                    contracts=0,
                    entry_price=_parse_number(cell_texts[3]),
                    mark_price=_parse_number(cell_texts[4]),
                    liq_price=_parse_number(cell_texts[5]),
                    margin=_parse_number(cell_texts[6]),
                    margin_ratio=_parse_number(cell_texts[7].replace("%", "")) / 100,
                    unrealized_pnl=_parse_number(cell_texts[9]),
                    realized_pnl=_parse_number(cell_texts[10]),
                    tp_price=None,
                    sl_price=None
                ))

        except Exception as e:
            raise ParseError(f"解析持仓失败: {e}")

        return positions

    async def parse_open_orders(
        self,
        symbol: Optional[str] = None,
        order_type: Optional[str] = None
    ) -> list[Order]:
        """解析当前委托"""
        orders = []

        try:
            # 点击委托标签 (英文/中文)
            order_tab = self._page.locator('text=/Open Orders|当前委托/').first
            await order_tab.click()
            await self._page.wait_for_timeout(500)

            # 切换委托类型
            if order_type:
                type_map = {
                    "limit": ["Limit Order", "限价委托"],
                    "tp_sl": ["TP/SL", "止盈止损"],
                    "plan": ["Trigger Order", "计划委托"]
                }
                type_labels = type_map.get(order_type, ["Limit Order"])
                for label in type_labels:
                    type_radio = self._page.locator(f'text={label}')
                    if await type_radio.count() > 0:
                        await type_radio.click()
                        await self._page.wait_for_timeout(300)
                        break

            # 检查是否有委托数据
            no_data = self._page.locator('text=/No Data|暂无数据/')
            if await no_data.count() > 0:
                return []

            # 获取委托表格行
            table = self._page.locator('table').first
            rows = table.locator('tbody tr')
            row_count = await rows.count()

            for i in range(row_count):
                row = rows.nth(i)
                cells = row.locator('td')
                cell_texts = await cells.all_text_contents()

                if len(cell_texts) < 7:
                    continue

                order_symbol = cell_texts[0].strip().replace("/", "")
                if symbol and order_symbol != symbol.upper():
                    continue

                # 解析方向和模式
                mode_side = cell_texts[1]
                side = "buy" if "Buy" in mode_side or "Long" in mode_side or "买" in mode_side else "sell"
                mode = "cross" if "Cross" in mode_side or "全仓" in mode_side else "isolated"

                orders.append(Order(
                    id=cell_texts[6].strip(),
                    symbol=order_symbol,
                    side=side,
                    type=order_type or "limit",
                    price=_parse_number(cell_texts[5]),
                    amount=_parse_number(cell_texts[3]),
                    filled=_parse_number(cell_texts[2]),
                    status="partial" if _parse_number(cell_texts[2]) > 0 else "open",
                    mode=mode,
                    created_at=0
                ))

        except Exception as e:
            raise ParseError(f"解析委托失败: {e}")

        return orders

    async def _get_text_by_label_patterns(self, patterns: list[str]) -> Optional[str]:
        """根据多个可能的标签模式获取文本内容"""
        for pattern in patterns:
            try:
                elem = self._page.locator(f'text={pattern}').first
                if await elem.count() > 0:
                    # 尝试获取相邻元素的文本
                    sibling = elem.locator('xpath=following-sibling::*[1]')
                    if await sibling.count() > 0:
                        text = await sibling.text_content(timeout=1000)
                        if text and text != "--":
                            return text
                    
                    # 或者查找父元素的下一个子元素
                    parent = elem.locator('..')
                    next_elem = parent.locator('xpath=following-sibling::*[1]')
                    if await next_elem.count() > 0:
                        text = await next_elem.text_content(timeout=1000)
                        if text and text != "--":
                            return text
            except:
                continue
        return None

    async def _get_text_after_label(self, label: str) -> Optional[str]:
        """获取标签后面的文本内容"""
        return await self._get_text_by_label_patterns([label])
