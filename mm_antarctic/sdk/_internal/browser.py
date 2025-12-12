"""
浏览器会话管理

负责 Playwright 浏览器实例的生命周期管理和页面导航
"""

import asyncio
from typing import Optional, TYPE_CHECKING

from ..exceptions import ConnectionError, AuthenticationError, TimeoutError

if TYPE_CHECKING:
    from playwright.async_api import Browser, BrowserContext, Page


class BrowserSession:
    """浏览器会话管理器"""

    BASE_URL = "https://www.antarctic.exchange"
    TRADE_URL_TEMPLATE = "{base}/zh-MY/trade/perpetual/{symbol}"

    def __init__(self, headless: bool = True):
        self._headless = headless
        self._playwright = None
        self._browser = None  # Browser
        self._context = None  # BrowserContext
        self._page = None  # Page
        self._connected = False
        self._current_symbol: Optional[str] = None

    @property
    def page(self):
        """获取当前页面对象"""
        if self._page is None:
            raise ConnectionError("浏览器未连接，请先调用 connect()")
        return self._page

    @property
    def connected(self) -> bool:
        return self._connected

    async def connect(self, timeout: int = 120, skip_login: bool = False) -> None:
        """
        连接到交易所并等待用户登录

        Args:
            timeout: 等待登录完成的超时时间 (秒)
            skip_login: 是否跳过登录等待 (用于获取公开数据)
        """
        try:
            from playwright.async_api import async_playwright
            print("[DEBUG] 启动 Playwright...")
            self._playwright = await async_playwright().start()
            
            print("[DEBUG] 启动浏览器...")
            self._browser = await self._playwright.chromium.launch(
                headless=self._headless,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                ]
            )
            
            print("[DEBUG] 创建浏览器上下文...")
            self._context = await self._browser.new_context(
                viewport={"width": 1920, "height": 1080},
                user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            self._page = await self._context.new_page()

            # 导航到交易页面
            url = self.TRADE_URL_TEMPLATE.format(base=self.BASE_URL, symbol="btc_usdt")
            print(f"[DEBUG] 导航到: {url}")
            await self._page.goto(url, wait_until="domcontentloaded", timeout=60000)
            self._current_symbol = "BTCUSDT"

            print("[DEBUG] 等待页面 JS 加载...")
            await asyncio.sleep(5)

            # 关闭可能的弹窗
            print("[DEBUG] 关闭弹窗...")
            await self._close_popups()

            # 等待页面数据加载 - 使用更通用的方式
            print("[DEBUG] 等待订单簿数据加载...")
            await self._wait_for_orderbook_data()

            # 等待用户完成钱包登录 (可选)
            if not skip_login:
                await self._wait_for_login(timeout)

            self._connected = True
            print("[DEBUG] 连接完成!")

        except Exception as e:
            print(f"[DEBUG] 连接出错: {e}")
            await self.close()
            raise ConnectionError(f"连接失败: {e}")

    async def _wait_for_orderbook_data(self, timeout: int = 30) -> None:
        """等待订单簿数据加载完成"""
        import time
        start = time.time()
        
        while time.time() - start < timeout:
            # 检查页面标题是否包含价格 (如 "92,404.03 | BTCUSDT")
            title = await self._page.title()
            if "BTCUSDT" in title and "|" in title:
                print(f"[DEBUG] 页面标题: {title}")
                return
            
            # 检查是否能找到 BTCUSDT 文本
            try:
                btc_elem = self._page.locator('text=BTCUSDT')
                if await btc_elem.count() > 0:
                    print("[DEBUG] 找到 BTCUSDT 元素")
                    return
            except:
                pass
            
            await asyncio.sleep(1)
        
        print("[DEBUG] 等待超时，继续执行...")

    async def _close_popups(self) -> None:
        """关闭弹窗"""
        try:
            # 关闭公告弹窗
            close_btn = self._page.locator('button:has-text("关闭")')
            if await close_btn.count() > 0:
                await close_btn.first.click(timeout=2000)
                await asyncio.sleep(0.5)
        except:
            pass

        try:
            # 关闭 Intercom 消息
            dismiss_btn = self._page.locator('button[aria-label="Dismiss notification"]')
            if await dismiss_btn.count() > 0:
                await dismiss_btn.first.click(timeout=2000)
        except:
            pass

    async def _wait_for_login(self, timeout: int) -> None:
        """
        等待用户完成登录

        检测方式：观察账户余额区域是否显示非 "--" 的数值
        """
        print("等待用户完成钱包登录...")
        print("请在浏览器中连接钱包并完成签名")

        start_time = asyncio.get_event_loop().time()
        while True:
            elapsed = asyncio.get_event_loop().time() - start_time
            if elapsed > timeout:
                raise TimeoutError(f"登录超时 ({timeout}秒)")

            # 检查是否已登录 - 查看账户余额是否显示数值
            try:
                # 检查交易账户余额
                balance_elem = self._page.locator('text=交易账户').locator('..').locator('xpath=following-sibling::*[1]')
                balance_text = await balance_elem.text_content(timeout=1000)
                if balance_text and balance_text != "--":
                    print("登录成功!")
                    return
            except:
                pass

            # 也检查登录按钮是否消失
            try:
                login_btn = self._page.locator('button:has-text("登录")')
                if await login_btn.count() == 0:
                    # 登录按钮消失，再等待一下确认数据加载
                    await asyncio.sleep(2)
                    print("登录成功!")
                    return
            except:
                pass

            await asyncio.sleep(1)

    async def navigate_to_symbol(self, symbol: str) -> None:
        """
        导航到指定交易对

        Args:
            symbol: 交易对，如 "BTCUSDT" 或 "btc_usdt"
        """
        # 标准化 symbol 格式
        symbol_lower = symbol.lower().replace("usdt", "_usdt").replace("__", "_")
        symbol_upper = symbol.upper().replace("_", "")

        if self._current_symbol == symbol_upper:
            return

        print(f"[DEBUG] 切换交易对: {symbol_upper}")
        url = self.TRADE_URL_TEMPLATE.format(base=self.BASE_URL, symbol=symbol_lower)
        await self._page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(3)
        await self._close_popups()
        self._current_symbol = symbol_upper

        # 等待订单簿加载
        await self._wait_for_orderbook_data(timeout=15)

    async def close(self) -> None:
        """关闭浏览器会话"""
        self._connected = False
        if self._page:
            await self._page.close()
            self._page = None
        if self._context:
            await self._context.close()
            self._context = None
        if self._browser:
            await self._browser.close()
            self._browser = None
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None

