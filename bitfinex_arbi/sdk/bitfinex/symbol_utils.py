"""
交易对和精度相关工具模块
"""

from typing import Dict, Any, Optional


class SymbolUtilsMixin:
    """交易对信息处理混入类"""

    def get_symbol(self, asset: str, market_type: str = "perp") -> str:
        """获取完整的交易对符号

        Args:
            asset: 资产名称，如 'BTC'
            market_type: 'perp' (永续合约) 或 'spot' (现货)

        Returns:
            完整的交易对符号：
            - 现货市场：
                - 高价值货币：tBTCUST, tETHUST（无冒号）
                - 低价值代币：tDOGE:UST, tSHIB:UST（使用冒号分隔）
            - 永续市场：tBTCF0:USTF0

        注意:
            - 现货市场使用 UST 而不是 USD，UST 是 USDt (Tether) 的映射符号
            - 低价值代币使用冒号分隔（如 tDOGE:UST）
            - 这种格式规则需要根据实际 API 返回的交易对列表确定
        """
        asset = asset.upper()
        if market_type == "spot":
            # 现货市场: tBTCUST, tETHUST 等 (使用 UST 而不是 USD)
            return f"t{asset}UST"
        else:
            # 永续合约: tBTCF0:USTF0
            return f"t{asset}F0:USTF0"

    async def fetch_exchange_info(self, target_symbol: str):
        """通过REST API获取指定交易对的信息并缓存

        Args:
            target_symbol: 目标交易对，如 'tBTCUST'
        """
        import asyncio
        import aiohttp

        url = f"{self.rest_url}/conf/pub:info:pair"

        # 添加重试逻辑
        max_retries = 3
        for attempt in range(max_retries):
            try:
                timeout = aiohttp.ClientTimeout(total=10)
                connector = aiohttp.TCPConnector(
                    limit=10,
                    ttl_dns_cache=300,
                    use_dns_cache=True,
                    ssl=False
                )

                async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
                    headers = {
                        "User-Agent": "BitfinexPythonSDK/1.0"
                    }
                    async with session.get(url, headers=headers) as response:
                        if response.status != 200:
                            raise Exception(f"HTTP错误: {response.status}")

                        data = await response.json()

                        # 只查找并缓存目标交易对的信息
                        # 注意：API返回的symbol格式：BTCUST, ETHUST, DOGE:UST（无t前缀）
                        # 我们传入的target_symbol有t前缀：tBTCUST, tETHUST, tDOGE:UST

                        # 简单比较逻辑：去掉t前缀后比较
                        for item in data[0]:  # data[0] 是数组，每个元素是 [symbol, details]
                            if len(item) >= 2:
                                api_symbol = item[0]
                                details = item[1]

                                # 去掉t前缀后比较
                                # tBTCUST vs BTCUST -> BTCUST == BTCUST ✅
                                # tDOGE:UST vs DOGE:UST -> DOGEUST == DOGEUST ✅
                                target_normalized = target_symbol.lstrip('t')
                                api_normalized = api_symbol.lstrip('t')

                                if api_normalized != target_normalized:
                                    continue

                                # details 数组结构: [null, null, null, MIN_ORDER_SIZE, MAX_ORDER_SIZE, null, null, null, INITIAL_MARGIN, MIN_MARGIN]
                                # 注意：实际有10个元素，索引0-9
                                if len(details) >= 10:
                                    min_order_size_str = details[3]
                                    max_order_size_str = details[4]
                                    initial_margin_str = details[8] if len(details) > 8 else None
                                    min_margin_str = details[9] if len(details) > 9 else None

                                    # 从 MIN_ORDER_SIZE 计算 lot_size（数量步长）
                                    # 例如 MIN_ORDER_SIZE = "0.00004"，则 lot_size 应该是 0.00001
                                    lot_size = self._calculate_lot_size_from_min_order(min_order_size_str)

                                    # 计算价格精度（基于实际价格）
                                    # TODO: 后续需要从 orderbook 获取实际价格
                                    # 当前先使用 MIN_ORDER_SIZE 估算（不准确）
                                    price_precision = self._calculate_price_precision(min_order_size_str)

                                    # 根据 price_precision 计算 tick_size
                                    tick_size = self._calculate_tick_size(price_precision)

                                    # 计算数量精度（基于 lot_size）
                                    quantity_precision = self._calculate_quantity_precision(lot_size)

                                    self.symbol_info_cache[target_symbol] = {
                                        'base_asset': target_symbol.replace('t', '').split('UST')[0],  # 从 tBTCUST 提取 BTC
                                        'quote_asset': 'UST',  # Bitfinex 使用 UST
                                        'price_precision': price_precision,
                                        'quantity_precision': quantity_precision,
                                        'tick_size': tick_size,  # 根据 price_precision 计算的 tick_size
                                        'step_size': lot_size,
                                        'lot_size': lot_size,
                                        'min_order_size': float(min_order_size_str) if min_order_size_str else None,
                                        'max_order_size': float(max_order_size_str) if max_order_size_str else None,
                                        'initial_margin': float(initial_margin_str) if initial_margin_str else None,
                                        'min_margin': float(min_margin_str) if min_margin_str else None,
                                        '_raw': {  # 保存原始完整信息
                                            'min_order_size': min_order_size_str,
                                            'max_order_size': max_order_size_str,
                                            'initial_margin': initial_margin_str,
                                            'min_margin': min_margin_str,
                                        }
                                    }

                                    self.logger.info(f"获取到{target_symbol}的交易对信息")
                                    return  # 成功获取，退出函数

                        # 未找到目标交易对
                        self.logger.warning(f"未找到交易对: {target_symbol}")
                        return

            except Exception as e:
                self.logger.warning(f"获取交易对信息尝试 {attempt + 1}/{max_retries} 失败: {e}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(1)
                else:
                    self.logger.error(f"获取交易对信息失败: {e}")
                    raise

    def _calculate_lot_size_from_min_order(self, min_order_size_str: Optional[str]) -> Optional[float]:
        """从 MIN_ORDER_SIZE 计算 lot_size（数量步长）

        策略：
        - 分析 MIN_ORDER_SIZE 的数值特征，找出合理的步长
        - 例如：0.00004 -> 0.00001（步长是10^-4）
        - 例如：0.0008 -> 0.0001（步长是10^-4）

        Args:
            min_order_size_str: MIN_ORDER_SIZE 字符串

        Returns:
            lot_size 数量步长
        """
        if not min_order_size_str:
            return None

        try:
            min_order = float(min_order_size_str)

            # 转换为字符串，避免科学计数法的问题
            # 例如：0.00004 应该是 "0.00004"，而不是 "4e-5"
            # 使用 Decimal 来精确处理小数
            from decimal import Decimal, getcontext
            getcontext().prec = 10  # 设置足够的精度

            min_order_decimal = Decimal(str(min_order))

            # 找到小数位数
            if min_order_decimal == min_order_decimal.to_integral():
                # 整数，没有小数位
                decimal_places = 0
                lot_size = 1.0
            else:
                # 有小数位，找到最后一个非零数字的位置
                min_str = str(min_order_decimal)
                if '.' in min_str:
                    integer_part, decimal_part = min_str.split('.')
                    # 去掉末尾的0
                    decimal_part = decimal_part.rstrip('0')
                    decimal_places = len(decimal_part)

                    # 计算步长：10^(-decimal_places)
                    # 但如果 MIN_ORDER_SIZE 本身就是最小的非零值，则使用它作为步长
                    # 例如：0.00004 -> 步长是 0.00001
                    # 例如：0.0008 -> 步长是 0.0001
                    lot_size = float(f"1e-{decimal_places}")

                    # 如果 MIN_ORDER_SIZE 比 lot_size 小，则使用 MIN_ORDER_SIZE 作为步长
                    # 这可能发生在 MIN_ORDER_SIZE 是非标准值时
                    if min_order < lot_size:
                        lot_size = min_order
                else:
                    decimal_places = 0
                    lot_size = 1.0

            return lot_size

        except Exception as e:
            self.logger.warning(f"计算 lot_size 失败: {e}, min_order_size={min_order_size_str}")
            return None

    def _calculate_price_precision(self, min_order_size_str: Optional[str], actual_price: Optional[float] = None) -> int:
        """计算价格精度

        根据 Bitfinex 文档：
        "The precision level of all trading prices is based on significant figures.
        All pairs on Bitfinex use up to 5 significant digits and up to 8 decimals."

        注意：MIN_ORDER_SIZE 是最小订单数量（lot），不是价格精度。
        由于 API 没有直接返回价格精度信息，这里使用经验值：
        - 高价值货币（BTC）：price_precision=0, tick_size=1
        - 中等价值货币（ETH）：price_precision=2, tick_size=0.01
        - 低价值货币（SOL, AVAX等）：price_precision=3-4, tick_size=0.001-0.0001

        Args:
            min_order_size_str: MIN_ORDER_SIZE 字符串（已不使用）
            actual_price: 实际价格（可选，用于动态推断）

        Returns:
            价格精度（小数位数）
        """
        # 从目标交易对符号中提取基础资产
        # 例如：从 'target_symbol' 参数中提取（调用方传入）
        # 由于 fetch_exchange_info 中 target_symbol 包含完整的符号，我们需要提取资产名
        # 但这个方法没有直接访问 target_symbol，所以使用 lot_size 的数量级来推断

        if not min_order_size_str:
            return 2  # 默认值

        try:
            min_order = float(min_order_size_str)

            # 基于 lot_size（最小订单数量）推断基础资产价值级别
            # 高价值货币（BTC）：lot_size 很小（0.00001 BTC = 1 USD），但价格以美元计
            # 实际上价格精度取决于报价单位（USD），而不是基础资产（BTC）

            # 对于 USD 计价的货币对，根据 MIN_ORDER_SIZE 推断价格精度
            # 注意：MIN_ORDER_SIZE 是最小订单数量，反映基础资产价值
            # - BTC：MIN_ORDER_SIZE=0.00004，约4美元，单价高 -> price_precision=0, tick_size=1
            # - ETH：MIN_ORDER_SIZE=0.001，约3美元，单价中等 -> price_precision=2, tick_size=0.01
            # - SOL/AVAX：MIN_ORDER_SIZE=0.01，约1美元，单价较低 -> price_precision=2, tick_size=0.01
            # - DOGE/ADA：MIN_ORDER_SIZE=0.1，约0.1美元，单价极低 -> price_precision=4, tick_size=0.0001

            if min_order < 0.0001:  # 极小订单量，高价值货币（BTC）
                return 0  # BTCUST 使用整数价格，tick_size=1
            elif min_order <= 0.01:  # 中等价值货币（ETH, SOL, AVAX等）
                return 2  # 这类货币使用2位小数，tick_size=0.01
            else:  # 超低价值货币（DOGE, ADA, SHIB等）
                return 4  # 这类货币需要4位小数，tick_size=0.0001

        except Exception as e:
            self.logger.warning(f"计算价格精度失败: {e}")
            return 2  # 默认值

    def _calculate_quantity_precision(self, lot_size: Optional[float]) -> int:
        """计算数量精度

        基于 lot_size 计算小数位数

        Args:
            lot_size: 数量步长

        Returns:
            数量精度（小数位数）
        """
        if not lot_size or lot_size == 0:
            return 8  # 默认最大精度

        try:
            # 使用 Decimal 来精确处理，避免科学计数法问题
            from decimal import Decimal, getcontext
            getcontext().prec = 15  # 设置足够的精度

            lot_decimal = Decimal(str(lot_size))

            # 使用 as_tuple() 来获取小数位数
            # 返回 (sign, digits_tuple, exponent)
            # 例如：Decimal('0.00001').as_tuple() -> (0, (1,), -5)
            sign, digits, exponent = lot_decimal.as_tuple()

            # 如果 exponent 是负数，表示有小数位
            if exponent < 0:
                return abs(exponent)
            else:
                # 没有小数位，可能是科学计数法的大数
                # 例如：1e+5 = 100000
                return 0

        except Exception as e:
            self.logger.warning(f"计算数量精度失败: {e}")
            return 8  # 默认最大精度

    def _calculate_tick_size(self, price_precision: int) -> Optional[float]:
        """计算价格步长（tick_size）

        基于 price_precision 计算：tick_size = 10^(-price_precision)

        根据 Bitfinex 文档：
        "The precision level of all trading prices is based on significant figures.
        All pairs on Bitfinex use up to 5 significant digits and up to 8 decimals."

        Args:
            price_precision: 价格精度（小数位数）

        Returns:
            tick_size 价格步长
        """
        try:
            return 10 ** (-price_precision)
        except Exception as e:
            self.logger.warning(f"计算tick_size失败: {e}")
            return 0.01  # 默认值

    def get_symbol_info(self, symbol: str) -> Optional[Dict[str, Any]]:
        """从缓存中获取特定交易对的精度信息（同步方法）

        Args:
            symbol: 交易对符号，如 'tBTCUST', 'tBTCF0:USTF0'

        Returns:
            交易对信息字典，包含：
            - base_asset: 基础资产
            - quote_asset: 报价资产（UST）
            - price_precision: 价格精度（小数位数）
            - quantity_precision: 数量精度（小数位数）
            - tick_size: 价格步长（Bitfinex 不提供，为 None）
            - step_size: 数量步长（lot_size 的别名）
            - lot_size: 数量步长（从 MIN_ORDER_SIZE 解析）
            - min_order_size: 最小订单量
            - max_order_size: 最大订单量
            - initial_margin: 初始保证金比例
            - min_margin: 最小保证金比例
        """
        return self.symbol_info_cache.get(symbol)

