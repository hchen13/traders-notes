"""
Antarctic Exchange API 客户端

直接调用后端 API 接口，无需解析 DOM
"""

import time
import requests
from typing import Optional, Dict, Any
from urllib.parse import urljoin


class APIClient:
    """Antarctic Exchange API 客户端"""

    def __init__(self, base_url: str = "https://prod-gateway.antarctic.exchange"):
        self.base_url = base_url
        self.session = requests.Session()
        self._contract_sizes = {}  # 缓存交易对的面值信息

        # 设置默认请求头
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'zh-CN',
            'Accept-Encoding': 'gzip, deflate, br, zstd',
            'Origin': 'https://www.antarctic.exchange',
            'Referer': 'https://www.antarctic.exchange/',
            'sec-ch-ua': '"Google Chrome";v="143", "Chromium";v="143", "Not A(Brand";v="24"',
            'sec-ch-ua-mobile': '?0',
            'sec-ch-ua-platform': '"macOS"',
            'sec-fetch-dest': 'empty',
            'sec-fetch-mode': 'cors',
            'sec-fetch-site': 'same-site',
            'source': 'web',
            'ae-platform': 'WEB',
            'ae-application-version': '3b0e80feb',
            'ae-merchant-platform': '123456',
            'ae-time-zone': 'UTC+08:00',
            'ae-os-version': '10.14.01',
            'ae-market-zone': 'H24',
            'lang': 'zh'
        })

    def _format_symbol(self, symbol: str) -> str:
        """格式化交易对名称"""
        # 转换为小写并添加下划线，例如：BTCUSDT -> btc_usdt
        symbol = symbol.upper().replace("_", "")
        # 尝试找到常见基础货币的分割点
        base_currencies = ["BTC", "ETH", "SOL", "BNB", "ADA", "DOGE", "XRP", "DOT", "AVAX", "MATIC", "LINK", "UNI", "LTC"]

        for base in base_currencies:
            if symbol.startswith(base):
                remaining = symbol[len(base):]
                if remaining:  # 如果还有剩余部分，说明是交易对
                    return f"{base.lower()}_{remaining.lower()}"

        # 如果没找到匹配，默认返回原样
        return symbol.lower()

    def _get_contract_size(self, symbol: str) -> float:
        """
        获取交易对的合约面值

        Returns:
            合约面值 (BTC per contract)
        """
        formatted_symbol = self._format_symbol(symbol)

        # 从缓存获取
        if formatted_symbol in self._contract_sizes:
            return self._contract_sizes[formatted_symbol]

        try:
            # 调用 API 获取合约详情
            url = f"{self.base_url}/futures/fapi/market/v1/public/symbol/detail"
            params = {'symbol': formatted_symbol}

            response = self.session.get(url, params=params, timeout=5)
            response.raise_for_status()

            data = response.json()

            if data.get('code') == 0 and data.get('data'):
                contract_size_str = data['data'].get('contractSize', '0.0001')
                contract_size = float(contract_size_str)
                self._contract_sizes[formatted_symbol] = contract_size
                return contract_size
            else:
                # 如果获取失败，使用默认值
                default_size = 0.0001
                self._contract_sizes[formatted_symbol] = default_size
                return default_size

        except Exception:
            # 出错时返回默认面值
            default_size = 0.0001
            self._contract_sizes[formatted_symbol] = default_size
            return default_size

    def _get_volume_divisor(self, symbol: str) -> float:
        """
        获取volume字段的转换除数

        API返回的volume字段是基础货币的最小单位，需要除以特定数值才能得到实际数量
        """
        formatted_symbol = self._format_symbol(symbol)

        # 根据分析结果确定除数
        divisors = {
            'btc_usdt': 1000000,    # 约1M，基于计算除数846690
            'eth_usdt': 10000,      # 确定为10K
            'sol_usdt': 200,        # 约200，基于计算除数188
        }

        return divisors.get(formatted_symbol, 10000)  # 默认使用10K

    def get_orderbook(self, symbol: str, level: int = 300) -> Dict[str, Any]:
        """
        获取订单簿深度数据

        Args:
            symbol: 交易对，如 "BTCUSDT" 或 "btc_usdt"
            level: 深度档位，默认 300

        Returns:
            {
                "symbol": "btc_usdt",
                "timestamp": 1702345678000,
                "asks": [
                    {"price": 92182.16, "amount": 675, "total": 61922958.0},
                    ...
                ],
                "bids": [
                    {"price": 92178.32, "amount": 15665, "total": 1444187758.8},
                    ...
                ]
            }
        """
        try:
            # 格式化交易对
            formatted_symbol = self._format_symbol(symbol)

            # 调用订单簿 API
            url = f"{self.base_url}/futures/fapi/market/v1/public/q/depth"
            params = {
                'symbol': formatted_symbol,
                'level': level
            }

            response = self.session.get(url, params=params, timeout=10)
            response.raise_for_status()

            data = response.json()

            if data.get('code') != 0:
                raise Exception(f"API 错误: {data.get('msg', 'Unknown error')}")

            orderbook_data = data['data']

            # 解析订单簿数据
            asks = []
            bids = []

            # 获取合约面值
            contract_size = self._get_contract_size(symbol)

            # 解析卖单 (asks)
            for ask in orderbook_data.get('a', []):
                if len(ask['items']) >= 2:
                    price = float(ask['items'][0])
                    contracts = float(ask['items'][1])  # 合约张数

                    # 计算实际的USDT金额和等值BTC数量
                    amount_usdt = price * contracts * contract_size  # USDT金额
                    amount_btc = contracts * contract_size  # 等值BTC数量
                    total_usdt = amount_usdt  # 总额就是USDT金额

                    asks.append({
                        'px': price,                           # 价格 (USDT per base currency)
                        'sz': int(contracts),                  # 委托数量，以张为单位
                        'szCcy': amount_btc,                   # 委托数量，以基础货币为单位
                        'szQuote': amount_usdt,                # 委托数量，以计价货币为单位
                        'notionalUsd': total_usdt              # 委托价值，以USDT为单位
                    })

            # 解析买单 (bids)
            for bid in orderbook_data.get('b', []):
                if len(bid['items']) >= 2:
                    price = float(bid['items'][0])
                    contracts = float(bid['items'][1])  # 合约张数

                    # 计算实际的USDT金额和等值BTC数量
                    amount_usdt = price * contracts * contract_size  # USDT金额
                    amount_btc = contracts * contract_size  # 等值BTC数量
                    total_usdt = amount_usdt  # 总额就是USDT金额

                    bids.append({
                        'px': price,                           # 价格 (USDT per base currency)
                        'sz': int(contracts),                  # 委托数量，以张为单位
                        'szCcy': amount_btc,                   # 委托数量，以基础货币为单位
                        'szQuote': amount_usdt,                # 委托数量，以计价货币为单位
                        'notionalUsd': total_usdt              # 委托价值，以USDT为单位
                    })

            return {
                'instId': orderbook_data.get('s', formatted_symbol),   # 产品ID
                'ts': orderbook_data.get('t', int(time.time() * 1000)) // 1000,  # 数据时间戳，秒级
                'asks': asks,                                          # 卖方深度
                'bids': bids,                                          # 买方深度
                'seqId': orderbook_data.get('id'),                     # 序列ID
                'checksum': None                                       # 校验和 (如无可为None)
            }

        except requests.RequestException as e:
            raise Exception(f"网络请求失败: {e}")
        except Exception as e:
            raise Exception(f"获取订单簿失败: {e}")

    def get_tickers(self, symbol: Optional[str] = None) -> Dict[str, Any]:
        """
        获取行情数据

        Args:
            symbol: 可选，指定交易对

        Returns:
            如果指定 symbol: 单个交易对数据
            如果不指定 symbol: 所有交易对数据
        """
        try:
            url = f"{self.base_url}/futures/fapi/market/v1/public/q/agg-tickers"
            params = {}

            if symbol:
                params['symbol'] = self._format_symbol(symbol)

            response = self.session.get(url, params=params, timeout=10)
            response.raise_for_status()

            data = response.json()

            if data.get('code') != 0:
                raise Exception(f"API 错误: {data.get('msg', 'Unknown error')}")

            return data['data']

        except requests.RequestException as e:
            raise Exception(f"网络请求失败: {e}")
        except Exception as e:
            raise Exception(f"获取行情失败: {e}")

    def get_ticker(self, symbol: str) -> Dict[str, Any]:
        """获取单个交易对行情数据"""
        try:
            formatted_symbol = self._format_symbol(symbol)

            # 获取ticker数据
            url = f"{self.base_url}/futures/fapi/market/v1/public/q/agg-tickers"
            params = {'symbol': formatted_symbol}

            response = self.session.get(url, params=params, timeout=10)
            response.raise_for_status()

            data = response.json()

            if data.get('code') != 0:
                raise Exception(f"API 错误: {data.get('msg', 'Unknown error')}")

            ticker_list = data['data']
            if isinstance(ticker_list, dict):
                ticker_list = [ticker_list]

            # 查找指定交易对
            ticker = None
            for t in ticker_list:
                if t.get('s') == formatted_symbol:
                    ticker = t
                    break

            if not ticker:
                raise Exception(f"未找到交易对 {symbol} 的行情数据")

            # 获取持仓量数据
            oi_data = self._get_open_interest(symbol)

            # 获取合约面值
            contract_size = self._get_contract_size(symbol)

            # 解析并转换数据
            last_price = float(ticker.get('c', 0))

            # 根据验证结果：v是成交额(USDT)，a是成交量(张数)
            turnover_24h_usdt = float(ticker.get('v', 0))  # 成交额，单位USDT
            volume_contracts = float(ticker.get('a', 0))   # 成交量，单位张数

            # 将张数转换为实际基础货币数量
            volume_base_currency = volume_contracts * self._get_contract_size(symbol)

            # 为了兼容性，保持原有变量名
            volume_usdt_from_api = turnover_24h_usdt
            volume_base_currency_from_api = volume_base_currency

            return {
                'instId': ticker.get('s', '').upper().replace('_', ''),  # 产品ID，如 BTC-USDT-SWAP
                'last': last_price,                                     # 最新成交价
                'open24h': float(ticker.get('o', 0)),                   # 24小时开盘价
                'high24h': float(ticker.get('h', 0)),                   # 24小时最高价
                'low24h': float(ticker.get('l', 0)),                    # 24小时最低价
                'vol24h': volume_base_currency,                         # 24小时成交量，以基础货币为单位
                'volCcy24h': volume_base_currency,                      # 24小时成交量，以基础货币为单位 (OKX风格)
                'volCcyQuote24h': turnover_24h_usdt,                    # 24小时成交额，以计价货币为单位
                'sodUtc0': float(ticker.get('o', 0)),                   # 今日UTC 0点开盘价
                'sodUtc8': float(ticker.get('o', 0)),                   # 今日UTC 8点开盘价
                'change24h': float(ticker.get('r', 0)),                 # 24小时涨跌额
                'chgPct24h': float(ticker.get('r', 0)) * 100,           # 24小时涨跌幅
                'idxPx': float(ticker.get('i', 0)),                     # 指数价格
                'markPx': float(ticker.get('m', 0)),                    # 标记价格
                'bidPx': float(ticker.get('bp', 0)),                    # 最优买价
                'askPx': float(ticker.get('ap', 0)),                    # 最优卖价
                'openInt': oi_data['open_interest_contracts'],          # 持仓量，以张为单位
                'openIntVal': oi_data['open_interest_usdt'],            # 持仓量，以USDT为单位
                'ctVal': contract_size,                                 # 合约面值
                'ctMult': contract_size,                                # 合约乘数
                'ts': ticker.get('t', int(time.time() * 1000))         // 1000,  # 数据时间戳，秒级
                'updateMs': ticker.get('t', int(time.time() * 1000))     # 数据更新时间，毫秒级时间戳
            }

        except requests.RequestException as e:
            raise Exception(f"网络请求失败: {e}")
        except Exception as e:
            raise Exception(f"获取行情失败: {e}")

    def _get_open_interest(self, symbol: str) -> Dict[str, Any]:
        """
        获取持仓量数据

        Returns:
            {
                'symbol': 'btc_usdt',
                'open_interest_contracts': 1595.22,  # 合约张数
                'open_interest_usdt': 146916849.01,  # USDT价值
                'timestamp': 1765549682824
            }
        """
        try:
            formatted_symbol = self._format_symbol(symbol)
            url = f"{self.base_url}/futures/fapi/market/v1/public/q/open-interest"
            params = {'symbol': formatted_symbol}

            response = self.session.get(url, params=params, timeout=10)
            response.raise_for_status()

            data = response.json()

            if data.get('code') != 0:
                # 如果获取失败，返回默认值
                return {
                    'symbol': formatted_symbol,
                    'open_interest_contracts': 0,
                    'open_interest_usdt': 0,
                    'timestamp': int(time.time() * 1000)
                }

            oi_data = data['data']

            # 解析持仓量数据
            open_interest_raw = float(oi_data.get('openInterest', 0))
            open_interest_usdt = float(oi_data.get('openInterestUsd', 0))

            # openInterest字段返回的是基础货币的完整数量，不是合约张数
            # 需要通过价格和合约面值来计算合约张数
            # 合约张数 = 持仓量(基础货币) ÷ 合约面值

            # 计算合约张数：基础货币数量 ÷ 合约面值
            contract_size = self._get_contract_size(symbol)
            open_interest_contracts = int(round(open_interest_raw / contract_size))

            return {
                'symbol': oi_data.get('symbol', formatted_symbol),
                'open_interest_base_currency': open_interest_raw,  # 基础货币数量 (如 1602.79 BTC)
                'open_interest_contracts': open_interest_contracts,  # 合约张数 (如 16,027,890 张)
                'open_interest_usdt': open_interest_usdt,
                'timestamp': oi_data.get('time', int(time.time() * 1000))
            }

        except requests.RequestException:
            # 网络错误时返回默认值
            return {
                'symbol': self._format_symbol(symbol),
                'open_interest_base_currency': 0,
                'open_interest_contracts': 0,
                'open_interest_usdt': 0,
                'timestamp': int(time.time() * 1000)
            }
        except Exception:
            # 其他错误时返回默认值
            return {
                'symbol': self._format_symbol(symbol),
                'open_interest_base_currency': 0,
                'open_interest_contracts': 0,
                'open_interest_usdt': 0,
                'timestamp': int(time.time() * 1000)
            }

    def _format_ticker(self, ticker: Dict) -> Dict[str, Any]:
        """格式化行情数据"""
        return {
            'symbol': ticker.get('s', '').upper(),
            'timestamp': ticker.get('t', int(time.time() * 1000)),
            'last': float(ticker.get('c', 0)),  # 最新价
            'open': float(ticker.get('o', 0)),  # 开盘价
            'high': float(ticker.get('h', 0)),  # 最高价
            'low': float(ticker.get('l', 0)),   # 最低价
            'volume': float(ticker.get('v', 0)),  # 成交量
            'turnover': float(ticker.get('a', 0)),  # 成交额
            'change': float(ticker.get('r', 0)),   # 涨跌额
            'change_percent': float(ticker.get('r', 0)),  # 涨跌幅 (小数形式)
            'index_price': float(ticker.get('i', 0)),   # 指数价格
            'mark_price': float(ticker.get('m', 0)),    # 标记价格
            'bid_price': float(ticker.get('bp', 0)),    # 最优买价
            'ask_price': float(ticker.get('ap', 0)),    # 最优卖价
        }

    def get_symbol_list(self) -> list:
        """获取交易对列表"""
        try:
            url = f"{self.base_url}/futures/fapi/market/v1/public/symbol/list"

            response = self.session.get(url, timeout=10)
            response.raise_for_status()

            data = response.json()

            if data.get('code') != 0:
                raise Exception(f"API 错误: {data.get('msg', 'Unknown error')}")

            return data.get('data', [])

        except requests.RequestException as e:
            raise Exception(f"网络请求失败: {e}")
        except Exception as e:
            raise Exception(f"获取交易对列表失败: {e}")

    def get_symbol_detail(self, symbol: str) -> Dict[str, Any]:
        """获取交易对详情"""
        try:
            formatted_symbol = self._format_symbol(symbol)
            url = f"{self.base_url}/futures/fapi/market/v1/public/symbol/detail"
            params = {'symbol': formatted_symbol}

            response = self.session.get(url, params=params, timeout=10)
            response.raise_for_status()

            data = response.json()

            if data.get('code') != 0:
                raise Exception(f"API 错误: {data.get('msg', 'Unknown error')}")

            return data.get('data', {})

        except requests.RequestException as e:
            raise Exception(f"网络请求失败: {e}")
        except Exception as e:
            raise Exception(f"获取交易对详情失败: {e}")

    def get_klines(
        self,
        symbol: str,
        interval: str = "1m",
        limit: int = 1500,
        end_time: Optional[int] = None
    ) -> list:
        """
        获取 K 线数据

        Args:
            symbol: 交易对
            interval: 时间间隔 (1m, 5m, 15m, 30m, 1h, 4h, 1d)
            limit: 数量限制
            end_time: 结束时间戳
        """
        try:
            formatted_symbol = self._format_symbol(symbol)
            url = f"{self.base_url}/futures/fapi/market/v1/public/q/kline"
            params = {
                'symbol': formatted_symbol,
                'interval': interval,
                'limit': limit
            }

            if end_time:
                params['endTime'] = end_time

            response = self.session.get(url, params=params, timeout=10)
            response.raise_for_status()

            data = response.json()

            if data.get('code') != 0:
                raise Exception(f"API 错误: {data.get('msg', 'Unknown error')}")

            return data.get('data', [])

        except requests.RequestException as e:
            raise Exception(f"网络请求失败: {e}")
        except Exception as e:
            raise Exception(f"获取 K 线数据失败: {e}")

    def get_funding_rate(self, symbol: str) -> Dict[str, Any]:
        """
        获取资金费率

        Args:
            symbol: 交易对

        Returns:
            {
                'symbol': 'btc_usdt',
                'rate': 0.000211,
                'next_funding_time': 1765555200000,
                'countdown': None  # 需要计算
            }
        """
        try:
            formatted_symbol = self._format_symbol(symbol)
            url = f"{self.base_url}/futures/fapi/market/v1/public/q/funding-rate"
            params = {'symbol': formatted_symbol}

            response = self.session.get(url, params=params, timeout=10)
            response.raise_for_status()

            data = response.json()

            if data.get('code') != 0:
                raise Exception(f"API 错误 (code={data.get('code')}): {data.get('msg', 'Unknown error')}")

            funding_data = data['data']

            # 计算倒计时（秒）
            next_funding_time = funding_data.get('nextCollectionTime', int(time.time() * 1000))
            current_time = int(time.time() * 1000)
            countdown = max(0, (next_funding_time - current_time) // 1000)

            return {
                'instId': funding_data.get('symbol', formatted_symbol),    # 产品ID
                'fundingRate': float(funding_data.get('fundingRate', 0)),  # 资金费率
                'nextFundingTime': next_funding_time // 1000,               # 下次资金费率时间，秒级
                'fundingTime': next_funding_time // 1000,                   # 资金费率计费时间，秒级
                'countdown': countdown                                       # 距离下次结算倒计时，秒
            }

        except requests.RequestException as e:
            raise Exception(f"网络请求失败: {e}")
        except Exception as e:
            raise Exception(f"获取资金费率失败: {e}")