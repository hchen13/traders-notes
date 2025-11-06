#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
测试字符串宽度计算和格式化功能
"""

import sys
import os

# 添加项目路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

# 直接导入模块而不是通过包
from sector_etf_rotation_strategy.utils.string_utils import calculate_display_width, format_string_with_width


def test_string_width():
    """测试字符串宽度计算"""
    test_cases = [
        ("ABC", 3),  # 英文字符
        ("中文", 4),  # 中文字符
        ("A中B文", 6),  # 混合字符
        ("", 0),  # 空字符串
        ("123中文456", 11),  # 数字和中文混合
    ]
    
    print("字符串宽度计算测试:")
    for text, expected in test_cases:
        actual = calculate_display_width(text)
        status = "✓" if actual == expected else "✗"
        print(f"  {status} '{text}' -> 预期: {expected}, 实际: {actual}")
    print()


def test_string_formatting():
    """测试字符串格式化"""
    print("字符串格式化测试:")
    
    # 测试左对齐
    text1 = "中文"
    formatted1 = format_string_with_width(text1, 10, 'left')
    print(f"  左对齐: '{formatted1}' (长度: {len(formatted1)}, 显示宽度: {calculate_display_width(formatted1)})")
    
    # 测试右对齐
    text2 = "ABC"
    formatted2 = format_string_with_width(text2, 10, 'right')
    print(f"  右对齐: '{formatted2}' (长度: {len(formatted2)}, 显示宽度: {calculate_display_width(formatted2)})")
    
    # 测试居中对齐
    text3 = "中英ABC"
    formatted3 = format_string_with_width(text3, 12, 'center')
    print(f"  居中对齐: '{formatted3}' (长度: {len(formatted3)}, 显示宽度: {calculate_display_width(formatted3)})")
    
    print()


def test_table_alignment():
    """测试表格对齐"""
    print("表格对齐测试:")
    
    # 模拟ETF表格数据
    data = [
        ("513110.SH", "纳斯达克100ETF", "46.33", "1.1773", "BUY", "2.190"),
        ("515880.SH", "通信ETF", "19.04", "-0.2054", "KEEP", "2.705"),
        ("515980.SH", "人工智能ETF", "0.11", "-0.2855", "KEEP", "0.848"),
    ]
    
    # 定义列宽
    col_widths = {
        'code': 12,
        'name': 15,
        'momentum': 12,
        'rsrs': 12,
        'signal': 6,
        'price': 12
    }
    
    # 表头
    header = f"  {format_string_with_width('代码', col_widths['code'])} {format_string_with_width('名称', col_widths['name'])} {format_string_with_width('动量得分', col_widths['momentum'])} {format_string_with_width('RSRS得分', col_widths['rsrs'])} {format_string_with_width('信号', col_widths['signal'])} {format_string_with_width('最新价', col_widths['price'])}"
    print(header)
    print(f"  {'-' * 80}")
    
    # 数据行
    for code, name, momentum, rsrs, signal, price in data:
        line = f"  {format_string_with_width(code, col_widths['code'])} {format_string_with_width(name, col_widths['name'])} {format_string_with_width(momentum, col_widths['momentum'])} {format_string_with_width(rsrs, col_widths['rsrs'])} {format_string_with_width(signal, col_widths['signal'])} {format_string_with_width(price, col_widths['price'])}"
        print(line)
    
    print()


if __name__ == "__main__":
    print("=" * 50)
    print("字符串处理工具测试")
    print("=" * 50)
    print()
    
    test_string_width()
    test_string_formatting()
    test_table_alignment()
    
    print("测试完成!")