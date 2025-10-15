"""
可视化配置文件

包含主题、颜色、样式等配置
"""

# 主题配置
THEME_CONFIG = {
    "light": {
        "template": "plotly_white",
        "colors": {
            "up": "#26A69A",        # 上涨（绿色）
            "down": "#EF5350",      # 下跌（红色）
            "buy": "#00E676",       # 买入信号
            "sell": "#FF1744",      # 卖出信号
            "keep": "#FFA726",      # 持有信号
            "background": "#FFFFFF",
            "grid": "#E0E0E0",
            "text": "#000000",
            "regression_up": "#2196F3",    # 上升回归线（蓝色）
            "regression_down": "#F44336",  # 下降回归线（红色）
        }
    },
    "dark": {
        "template": "plotly_dark",
        "colors": {
            "up": "#26A69A",
            "down": "#EF5350",
            "buy": "#00E676",
            "sell": "#FF1744",
            "keep": "#FFA726",
            "background": "#1E1E1E",
            "grid": "#3E3E3E",
            "text": "#FFFFFF",
            "regression_up": "#42A5F5",
            "regression_down": "#EF5350",
        }
    }
}

# 默认布局配置
DEFAULT_LAYOUT = {
    "font": {"family": "Arial, sans-serif", "size": 12},
    "hovermode": "x unified",
    "dragmode": "zoom",
    "showlegend": True,
    "legend": {
        "orientation": "h",
        "yanchor": "bottom",
        "y": 1.02,
        "xanchor": "right",
        "x": 1
    },
    "margin": {"l": 50, "r": 50, "t": 80, "b": 50},
}

# K线图配置
CANDLESTICK_CONFIG = {
    "increasing_line_color": THEME_CONFIG["light"]["colors"]["up"],
    "decreasing_line_color": THEME_CONFIG["light"]["colors"]["down"],
    "increasing_fillcolor": THEME_CONFIG["light"]["colors"]["up"],
    "decreasing_fillcolor": THEME_CONFIG["light"]["colors"]["down"],
}

# 日期范围选择器按钮
RANGE_SELECTOR_BUTTONS = [
    dict(count=1, label="1M", step="month", stepmode="backward"),
    dict(count=3, label="3M", step="month", stepmode="backward"),
    dict(count=6, label="6M", step="month", stepmode="backward"),
    dict(count=1, label="1Y", step="year", stepmode="backward"),
    dict(step="all", label="All")
]

# 性能优化配置
PERFORMANCE_CONFIG = {
    "downsample_threshold": 5000,  # 数据点超过此值时降采样
    "use_webgl_threshold": 10000,  # 数据点超过此值时使用WebGL
}

# 中国法定节假日配置（每年需要更新）
# 格式：YYYY-MM-DD
CHINA_HOLIDAYS_2024 = [
    # 元旦
    "2024-01-01",
    # 春节
    "2024-02-10", "2024-02-11", "2024-02-12", "2024-02-13", 
    "2024-02-14", "2024-02-15", "2024-02-16", "2024-02-17",
    # 清明节
    "2024-04-04", "2024-04-05", "2024-04-06",
    # 劳动节
    "2024-05-01", "2024-05-02", "2024-05-03", "2024-05-04", "2024-05-05",
    # 端午节
    "2024-06-10",
    # 中秋节
    "2024-09-15", "2024-09-16", "2024-09-17",
    # 国庆节
    "2024-10-01", "2024-10-02", "2024-10-03", "2024-10-04",
    "2024-10-05", "2024-10-06", "2024-10-07",
]

CHINA_HOLIDAYS_2025 = [
    # 元旦
    "2025-01-01",
    # 春节
    "2025-01-28", "2025-01-29", "2025-01-30", "2025-01-31",
    "2025-02-01", "2025-02-02", "2025-02-03", "2025-02-04",
    # 清明节
    "2025-04-04", "2025-04-05", "2025-04-06",
    # 劳动节
    "2025-05-01", "2025-05-02", "2025-05-03", "2025-05-04", "2025-05-05",
    # 端午节
    "2025-05-31", "2025-06-01", "2025-06-02",
    # 中秋节
    "2025-10-06", "2025-10-07", "2025-10-08",
    # 国庆节
    "2025-10-01", "2025-10-02", "2025-10-03", "2025-10-04", "2025-10-05",
]

# 合并所有节假日
CHINA_HOLIDAYS = CHINA_HOLIDAYS_2024 + CHINA_HOLIDAYS_2025

