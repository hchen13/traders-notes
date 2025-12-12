"""
Antarctic SDK 异常类定义
"""


class AntarcticError(Exception):
    """SDK 基础异常"""
    pass


class ConnectionError(AntarcticError):
    """连接失败"""
    pass


class AuthenticationError(AntarcticError):
    """登录/认证失败"""
    pass


class OrderError(AntarcticError):
    """下单失败"""
    pass


class InsufficientBalanceError(OrderError):
    """余额不足"""
    pass


class OrderNotFoundError(OrderError):
    """订单不存在"""
    pass


class PositionNotFoundError(AntarcticError):
    """持仓不存在"""
    pass


class TimeoutError(AntarcticError):
    """操作超时"""
    pass


class ElementNotFoundError(AntarcticError):
    """页面元素未找到"""
    pass


class ParseError(AntarcticError):
    """数据解析错误"""
    pass

