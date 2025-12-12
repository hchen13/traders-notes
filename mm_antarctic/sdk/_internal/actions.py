"""
页面操作封装

负责下单、撤单、平仓等交易操作
"""

import asyncio
import time
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from playwright.async_api import Page

from ..models import Order
from ..exceptions import (
    OrderError, InsufficientBalanceError, OrderNotFoundError,
    PositionNotFoundError, ElementNotFoundError
)


class PageActions:
    """页面操作执行器"""

    def __init__(self, page: "Page"):
        self._page = page

    async def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        amount: float,
        price: Optional[float] = None,
        leverage: Optional[int] = None,
        margin_mode: Optional[str] = None,
        reduce_only: bool = False,
        tp_price: Optional[float] = None,
        sl_price: Optional[float] = None,
    ) -> dict:
        """
        执行下单操作

        Returns:
            订单信息 dict
        """
        try:
            # 1. 确保在开仓标签页
            open_tab = self._page.locator('role=tab[name="开仓"]')
            if await open_tab.count() > 0:
                await open_tab.click()
                await self._page.wait_for_timeout(300)

            # 2. 设置杠杆 (如果指定)
            if leverage:
                await self._set_leverage(leverage)

            # 3. 设置保证金模式 (如果指定)
            if margin_mode:
                await self._set_margin_mode(margin_mode)

            # 4. 选择订单类型
            await self._select_order_type(order_type)

            # 5. 输入价格 (限价单)
            if order_type == "limit" and price is not None:
                await self._input_price(price)

            # 6. 输入数量
            await self._input_amount(amount)

            # 7. 设置止盈止损 (如果指定)
            if tp_price or sl_price:
                await self._set_tp_sl(tp_price, sl_price)

            # 8. 点击下单按钮
            await self._click_order_button(side)

            # 9. 等待订单提交并获取订单信息
            await self._page.wait_for_timeout(1000)

            # 获取最新订单 ID
            order_id = await self._get_latest_order_id()

            return {
                "id": order_id,
                "symbol": symbol,
                "side": side,
                "type": order_type,
                "price": price,
                "amount": amount,
                "status": "open",
                "created_at": int(time.time() * 1000)
            }

        except Exception as e:
            error_msg = str(e).lower()
            if "余额" in error_msg or "balance" in error_msg or "insufficient" in error_msg:
                raise InsufficientBalanceError(f"余额不足: {e}")
            raise OrderError(f"下单失败: {e}")

    async def cancel_order(self, order_id: str) -> bool:
        """撤销指定订单"""
        try:
            # 切换到当前委托标签
            order_tab = self._page.locator('role=tab[name*="当前委托"]')
            await order_tab.click()
            await self._page.wait_for_timeout(500)

            # 查找订单行并点击撤单按钮
            order_row = self._page.locator(f'text={order_id}').locator('xpath=ancestor::tr')
            if await order_row.count() == 0:
                raise OrderNotFoundError(f"订单 {order_id} 不存在")

            cancel_btn = order_row.locator('text=撤单')
            if await cancel_btn.count() == 0:
                cancel_btn = order_row.locator('[cursor=pointer]').last

            await cancel_btn.click()
            await self._page.wait_for_timeout(500)

            # 确认撤单
            confirm_btn = self._page.locator('button:has-text("确认")')
            if await confirm_btn.count() > 0:
                await confirm_btn.click()

            await self._page.wait_for_timeout(500)
            return True

        except OrderNotFoundError:
            raise
        except Exception as e:
            raise OrderError(f"撤单失败: {e}")

    async def cancel_all_orders(self, symbol: Optional[str] = None) -> int:
        """撤销所有订单"""
        cancelled_count = 0

        try:
            # 切换到当前委托标签
            order_tab = self._page.locator('role=tab[name*="当前委托"]')
            await order_tab.click()
            await self._page.wait_for_timeout(500)

            # 查找所有撤单按钮
            cancel_buttons = self._page.locator('text=撤单')
            count = await cancel_buttons.count()

            for i in range(count):
                try:
                    btn = cancel_buttons.nth(i)
                    await btn.click()
                    await self._page.wait_for_timeout(300)

                    # 确认撤单
                    confirm_btn = self._page.locator('button:has-text("确认")')
                    if await confirm_btn.count() > 0:
                        await confirm_btn.click()

                    await self._page.wait_for_timeout(300)
                    cancelled_count += 1
                except:
                    continue

            return cancelled_count

        except Exception as e:
            raise OrderError(f"批量撤单失败: {e}")

    async def close_position(
        self,
        symbol: str,
        side: Optional[str] = None,
        amount: Optional[float] = None,
        order_type: str = "market",
        price: Optional[float] = None,
    ) -> dict:
        """平仓"""
        try:
            # 切换到当前持仓标签
            position_tab = self._page.locator('role=tab[name*="当前持仓"]')
            await position_tab.click()
            await self._page.wait_for_timeout(500)

            # 查找对应持仓行
            position_rows = self._page.locator('table tbody tr')
            row_count = await position_rows.count()

            target_row = None
            for i in range(row_count):
                row = position_rows.nth(i)
                row_text = await row.text_content()
                if symbol.upper().replace("_", "") in row_text:
                    if side:
                        side_match = ("多" in row_text or "Long" in row_text) if side == "long" else ("空" in row_text or "Short" in row_text)
                        if side_match:
                            target_row = row
                            break
                    else:
                        target_row = row
                        break

            if target_row is None:
                raise PositionNotFoundError(f"未找到 {symbol} 的持仓")

            # 点击平仓按钮
            close_btn = target_row.locator('text=平仓')
            if await close_btn.count() == 0:
                close_btn = target_row.locator('[cursor=pointer]').last

            await close_btn.click()
            await self._page.wait_for_timeout(500)

            # 如果有弹窗，需要设置数量和确认
            if amount:
                amount_input = self._page.locator('input[placeholder*="数量"]')
                if await amount_input.count() > 0:
                    await amount_input.fill(str(amount))

            # 确认平仓
            confirm_btn = self._page.locator('button:has-text("确认")')
            if await confirm_btn.count() > 0:
                await confirm_btn.click()

            await self._page.wait_for_timeout(1000)

            return {
                "symbol": symbol,
                "side": "sell" if side == "long" else "buy",
                "type": order_type,
                "amount": amount,
                "status": "filled",
                "created_at": int(time.time() * 1000)
            }

        except PositionNotFoundError:
            raise
        except Exception as e:
            raise OrderError(f"平仓失败: {e}")

    async def _set_leverage(self, leverage: int) -> None:
        """设置杠杆"""
        try:
            # 点击杠杆设置按钮
            leverage_btn = self._page.locator(f'text={leverage}X')
            if await leverage_btn.count() == 0:
                leverage_btn = self._page.locator('[cursor=pointer]:has-text("X")')

            if await leverage_btn.count() > 0:
                await leverage_btn.first.click()
                await self._page.wait_for_timeout(300)

                # 在弹窗中设置杠杆
                slider = self._page.locator('input[type="range"]')
                if await slider.count() > 0:
                    # 使用滑块设置杠杆值
                    await slider.fill(str(leverage))

                # 确认
                confirm_btn = self._page.locator('button:has-text("确认")')
                if await confirm_btn.count() > 0:
                    await confirm_btn.click()

                await self._page.wait_for_timeout(300)
        except:
            pass  # 杠杆设置失败不阻止下单

    async def _set_margin_mode(self, mode: str) -> None:
        """设置保证金模式"""
        try:
            mode_text = "全仓" if mode == "cross" else "逐仓"
            mode_btn = self._page.locator(f'text={mode_text}')
            if await mode_btn.count() > 0:
                await mode_btn.first.click()
                await self._page.wait_for_timeout(300)
        except:
            pass

    async def _select_order_type(self, order_type: str) -> None:
        """选择订单类型"""
        type_map = {
            "market": "市价",
            "limit": "限价",
            "plan": "计划"
        }
        type_text = type_map.get(order_type, "市价")

        tab = self._page.locator(f'role=tab[name="{type_text}"]')
        if await tab.count() > 0:
            await tab.click()
            await self._page.wait_for_timeout(300)

    async def _input_price(self, price: float) -> None:
        """输入价格"""
        price_input = self._page.locator('input[placeholder*="价格"], input[placeholder*="请输入价格"]')
        if await price_input.count() > 0:
            await price_input.first.fill(str(price))
        else:
            # 备用定位
            price_input = self._page.locator('text=价格').locator('xpath=following::input[1]')
            await price_input.fill(str(price))

    async def _input_amount(self, amount: float) -> None:
        """输入数量"""
        amount_input = self._page.locator('input[placeholder*="数量"], input[placeholder*="请输入数量"]')
        if await amount_input.count() > 0:
            await amount_input.first.fill(str(amount))
        else:
            # 备用定位
            amount_input = self._page.locator('text=数量').locator('xpath=following::input[1]')
            await amount_input.fill(str(amount))

    async def _set_tp_sl(self, tp_price: Optional[float], sl_price: Optional[float]) -> None:
        """设置止盈止损"""
        try:
            # 勾选止盈止损复选框
            tp_sl_checkbox = self._page.locator('text=止盈止损').locator('xpath=preceding-sibling::input')
            if await tp_sl_checkbox.count() > 0:
                checked = await tp_sl_checkbox.is_checked()
                if not checked:
                    await tp_sl_checkbox.click()
                    await self._page.wait_for_timeout(300)

            # 输入止盈价
            if tp_price:
                tp_input = self._page.locator('input[placeholder*="止盈"]')
                if await tp_input.count() > 0:
                    await tp_input.fill(str(tp_price))

            # 输入止损价
            if sl_price:
                sl_input = self._page.locator('input[placeholder*="止损"]')
                if await sl_input.count() > 0:
                    await sl_input.fill(str(sl_price))
        except:
            pass

    async def _click_order_button(self, side: str) -> None:
        """点击下单按钮"""
        if side == "buy":
            btn = self._page.locator('button:has-text("买入/开多"), button:has-text("买入")')
        else:
            btn = self._page.locator('button:has-text("卖出/开空"), button:has-text("卖出")')

        if await btn.count() == 0:
            raise ElementNotFoundError(f"未找到{side}按钮")

        await btn.first.click()

    async def _get_latest_order_id(self) -> str:
        """获取最新订单 ID"""
        try:
            # 切换到当前委托标签
            order_tab = self._page.locator('role=tab[name*="当前委托"]')
            await order_tab.click()
            await self._page.wait_for_timeout(500)

            # 获取第一行订单的 ID
            table = self._page.locator('table').first
            first_row = table.locator('tbody tr').first
            cells = first_row.locator('td')
            cell_texts = await cells.all_text_contents()

            # 订单 ID 通常在第 7 列
            if len(cell_texts) >= 7:
                return cell_texts[6].strip()

            return f"order_{int(time.time() * 1000)}"
        except:
            return f"order_{int(time.time() * 1000)}"

