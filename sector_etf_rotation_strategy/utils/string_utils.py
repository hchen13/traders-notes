"""
字符串处理工具

提供计算包含中文字符的字符串在终端中的显示宽度等功能
"""

import unicodedata
import re


def remove_ansi_escape_sequences(text: str) -> str:
    """
    移除字符串中的ANSI转义序列
    
    Args:
        text: 包含ANSI转义序列的字符串
        
    Returns:
        str: 移除ANSI转义序列后的字符串
    """
    ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
    return ansi_escape.sub('', text)


def calculate_display_width(text: str) -> int:
    """
    计算字符串在终端中的实际显示宽度
    
    中文字符在终端中通常占用2个字符宽度，而英文字符占用1个字符宽度
    这个函数根据字符的Unicode属性来判断其显示宽度
    
    Args:
        text: 要计算宽度的字符串
        
    Returns:
        int: 字符串在终端中的实际显示宽度
    """
    if not text:
        return 0
    
    # 移除ANSI转义序列后再计算宽度
    clean_text = remove_ansi_escape_sequences(text)
    
    width = 0
    for char in clean_text:
        # 获取字符的东亚宽度属性
        eaw = unicodedata.east_asian_width(char)
        # F(全宽), W(宽) 类字符占用2个字符宽度
        if eaw in ('F', 'W'):
            width += 2
        # A(模糊) 类字符在某些上下文中可能占用2个字符宽度，但在大多数终端中占用1个
        # N(中性), H(半宽), Na(窄) 类字符占用1个字符宽度
        else:
            width += 1
    
    return width


def format_string_with_width(text: str, width: int, align: str = 'left') -> str:
    """
    根据显示宽度格式化字符串
    
    Args:
        text: 要格式化的字符串
        width: 目标显示宽度
        align: 对齐方式 ('left', 'right', 'center')
        
    Returns:
        str: 格式化后的字符串
    """
    if not text:
        return ' ' * width
    
    # 计算字符串的实际显示宽度（移除ANSI转义序列后）
    clean_text = remove_ansi_escape_sequences(text)
    display_width = calculate_display_width(clean_text)
    
    # 计算需要填充的空格数
    padding = width - display_width
    
    if padding <= 0:
        # 如果字符串宽度超过目标宽度，直接返回原字符串
        return text
    
    # 根据对齐方式添加空格
    if align == 'left':
        return text + ' ' * padding
    elif align == 'right':
        return ' ' * padding + text
    elif align == 'center':
        left_padding = padding // 2
        right_padding = padding - left_padding
        return ' ' * left_padding + text + ' ' * right_padding
    else:
        return text + ' ' * padding


# 兼容旧版本的函数名
get_display_width = calculate_display_width
format_with_width = format_string_with_width