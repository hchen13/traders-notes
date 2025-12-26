"""
Bitfinex 套利策略日志配置
支持彩色输出
"""

import logging
import os
import sys
from datetime import datetime


class ColorFormatter(logging.Formatter):
    """彩色格式化器"""
    
    # ANSI 颜色代码
    COLORS = {
        'DEBUG': '\033[94m',      # 蓝色
        'INFO': '\033[32m',       # 翠绿色
        'WARNING': '\033[93m',    # 黄色
        'ERROR': '\033[91m',      # 红色
        'CRITICAL': '\033[95m',   # 紫红色
        'FATAL': '\033[97m',       # 白色
    }
    
    RESET = '\033[0m'
    LIGHT_BLUE = '\033[96m'  # 浅蓝色用于文件位置
    
    def format(self, record):
        # 获取日志级别对应的颜色
        level_color = self.COLORS.get(record.levelname, '')
        
        # 格式化时间
        timestamp = datetime.fromtimestamp(record.created).strftime('%Y-%m-%d %H:%M:%S,%f')[:-3]
        
        # 获取文件名和行号
        filename = os.path.basename(record.pathname)
        
        # 获取消息内容
        message = record.getMessage()
        
        # 处理自定义颜色标记 [color]text[/]
        # 查找所有 [color]...[/] 模式并替换为ANSI颜色代码
        import re
        color_pattern = r'\[(\w+)\](.*?)\[/\]'
        
        def replace_color_tag(match):
            tag_color = match.group(1).lower()
            text = match.group(2)
            
            # 映射到ANSI颜色代码
            color_map = {
                'green': '\033[32m',      # 翠绿色
                'red': '\033[91m',
                'yellow': '\033[93m',
                'blue': '\033[94m',       # 深蓝色
                'light_blue': '\033[36m',   # 浅蓝色
                'magenta': '\033[95m',
                'cyan': '\033[96m',
                'white': '\033[97m',
                'reset': '\033[0m'
            }
            
            ansi_color = color_map.get(tag_color, '')
            if ansi_color:
                return f"{ansi_color}{text}{color_map['reset']}"
            return text
        
        # 替换消息中的颜色标记
        colored_message = re.sub(color_pattern, replace_color_tag, message)
        
        # 格式化日志消息：
        # 1. 只有日志级别使用对应颜色
        # 2. 时间戳也使用与日志等级相同的颜色
        # 3. 文件名和行号使用浅蓝色
        # 4. 消息内容使用默认颜色（但保留自定义颜色标记）
        reset_color = '\033[0m'  # 重置为默认颜色
        
        formatted_msg = f"{level_color}[{record.levelname}]{level_color}{timestamp} @ {self.LIGHT_BLUE}{filename}:{record.lineno}{reset_color}: {colored_message}{self.RESET}"
        
        return formatted_msg


def setup_logging():
    """设置彩色日志配置"""
    # 获取根logger
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    
    # 清除现有handlers避免重复
    logger.handlers.clear()
    
    # 设置控制台输出
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(ColorFormatter())
    logger.addHandler(console_handler)
    
    # 防止向上级传播
    logger.propagate = False
    
    return logger


if __name__ == "__main__":
    # 测试彩色日志
    logger = setup_logging()
    logger.info("这是一条信息")
    logger.warning("这是一条警告")
    logger.error("这是一条错误")
    logger.debug("这是一条调试信息")
    
    # 测试带颜色的消息
    logger.info("测试颜色: [green]绿色文本[/] 和 [red]红色文本[/]")
