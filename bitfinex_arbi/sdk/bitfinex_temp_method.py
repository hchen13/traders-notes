def _calculate_price_precision(self, min_order_size_str: Optional[str], actual_price: Optional[float] = None) -> int:
    """计算价格精度（小数位数）

    根据 Bitfinex 文档：
    "The precision level of all trading prices is based on significant figures.
    All pairs on Bitfinex use up to 5 significant digits and up to 8 decimals."

    示例说明（基于实际价格）：
    - BTC价格 87,897.23 → 5位有效数字（8,7,8,9,7,2,3）→ price_precision=0, tick_size=1.0
    - ETH价格 2,900.12 → 5位有效数字（2,9,0,0,1,2）→ price_precision=2, tick_size=0.01
    - SOL价格 95.6745 → 5位有效数字（9,5,6,7,4,5）→ price_precision=4, tick_size=0.0001
    - 价格 100.009 → 5位有效数字（1,0,0,0,0,9）→ price_precision=2, tick_size=0.01

    计算规则：
    1. 如果提供了 actual_price，基于实际价格计算
    2. 有效数字位数 = 整数部分长度
    3. 小数位数 = 8 - 有效数字位数（最多8位）
    4. 返回小数位数

    Args:
        min_order_size_str: MIN_ORDER_SIZE 字符串（仅用于回退）
        actual_price: 实际价格（优先使用）

    Returns:
        价格精度（小数位数）
    """
    # TODO: 应该通过 API 获取实际价格来计算 price_precision
    #       1. 从 orderbook 获取实际价格；2. 支持所有交易对
    #       参考：https://api-pub.bitfinex.com/v2/ticker/tBTCUST
    #       当前仅支持 BTC，价格硬编码为 87,897.23（示例值，会过期）
    
    if actual_price is not None:
        # 如果提供了实际价格，基于实际价格计算
        price_str = f"{actual_price:.2f}"  # 格式化到2位小数
        integer_part = price_str.split('.')[0]
        significant_digits = len(integer_part)
        
        # 小数位数 = 最多8位 - 有效数字位数
        decimal_places = min(8 - significant_digits, 8)
        
        return max(0, decimal_places)
    
    # 回退逻辑：基于 MIN_ORDER_SIZE 估算（不准确，但在没有实际价格时使用）
    if not min_order_size_str:
        return 2  # 默认值

    try:
        # 硬编码 BTC 价格：87,897.23（TODO: 需要动态获取）
        btc_price = 87.89723  # 当前 BTC 价格（示例值，会过期）
        
        # 计算有效数字位数
        price_str = f"{btc_price:.2f}"
        integer_part = price_str.split('.')[0]
        significant_digits = len(integer_part)
        
        # 小数位数 = 最多8位 - 有效数字位数
        decimal_places = min(8 - significant_digits, 8)
        
        return decimal_places

    except Exception as e:
        self.logger.warning(f"计算价格精度失败: {e}")
        return 2  # 默认值

