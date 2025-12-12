# Antarctic Exchange SDK

基于 Playwright 浏览器自动化的 Antarctic Exchange 做市 SDK。

## 文档

- [使用文档](docs/usage.md) - API 参考、快速开始、使用示例
- [开发文档](docs/development.md) - 技术架构、函数定义、实现原理

## 快速开始

```python
from mm_antarctic.sdk import Antarctic

ax = Antarctic(headless=False)
ax.connect()

orderbook = ax.get_orderbook("BTCUSDT")
print(f"最优买价: {orderbook['bids'][0]['price']}")

ax.close()
```

## 安装依赖

```bash
pip install playwright
playwright install chromium
```

## 目录结构

```
mm_antarctic/sdk/
├── __init__.py          # SDK 入口
├── client.py            # Antarctic 主类
├── models.py            # 数据模型
├── exceptions.py        # 异常定义
├── docs/                # 文档目录
│   ├── usage.md         # 使用文档
│   └── development.md   # 开发文档
└── _internal/           # 内部实现
    ├── browser.py       # 浏览器管理
    ├── parser.py        # DOM 解析
    ├── actions.py       # 页面操作
    └── poller.py        # 事件轮询
```
