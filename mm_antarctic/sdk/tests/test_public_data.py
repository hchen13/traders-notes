"""
测试公开数据接口

测试不需要登录即可获取的数据：
- 订单簿 (get_orderbook)
- 资金费率 (get_funding_rate)
- 行情摘要 (get_ticker)
"""

import sys
import time
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from mm_antarctic.sdk import Antarctic


def test_orderbook():
    """测试订单簿获取"""
    print("\n" + "=" * 60)
    print("测试: get_orderbook()")
    print("=" * 60)

    ax = Antarctic(headless=False)  # 可视化模式，方便调试
    try:
        print("连接中...")
        ax.connect(skip_login=True)
        print("连接成功!")

        # 测试 BTCUSDT
        print("\n获取 BTCUSDT 订单簿...")
        orderbook = ax.get_orderbook("BTCUSDT", depth=5)

        print(f"  Symbol: {orderbook['symbol']}")
        print(f"  Timestamp: {orderbook['timestamp']}")
        print(f"  Asks 数量: {len(orderbook['asks'])}")
        print(f"  Bids 数量: {len(orderbook['bids'])}")

        if orderbook['asks']:
            best_ask = orderbook['asks'][0]
            print(f"  最优卖价: {best_ask['px']} (USDT金额: {best_ask.get('szQuote', 'N/A'):,.2f})")

        if orderbook['bids']:
            best_bid = orderbook['bids'][0]
            print(f"  最优买价: {best_bid['px']} (USDT金额: {best_bid.get('szQuote', 'N/A'):,.2f})")

        # 验证数据结构
        assert 'symbol' in orderbook
        assert 'timestamp' in orderbook
        assert 'asks' in orderbook
        assert 'bids' in orderbook
        assert len(orderbook['asks']) > 0, "卖单列表为空"
        assert len(orderbook['bids']) > 0, "买单列表为空"

        # 验证新的数据字段
        best_ask = orderbook['asks'][0]
        best_bid = orderbook['bids'][0]
        assert 'sz' in best_ask, "缺少合约张数字段"
        assert 'szCcy' in best_ask, "缺少基础货币数量字段"
        assert 'szQuote' in best_ask, "缺少计价货币数量字段"
        assert 'notionalUsd' in best_ask, "缺少委托价值字段"

        # 验证价格顺序
        if len(orderbook['asks']) > 1:
            assert orderbook['asks'][0]['px'] < orderbook['asks'][1]['px'], "卖单应按价格升序"
        if len(orderbook['bids']) > 1:
            assert orderbook['bids'][0]['px'] > orderbook['bids'][1]['px'], "买单应按价格降序"

        print("\n✅ 订单簿测试通过!")
        return True

    except Exception as e:
        print(f"\n❌ 订单簿测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        ax.close()


def test_funding_rate():
    """测试资金费率获取"""
    print("\n" + "=" * 60)
    print("测试: get_funding_rate()")
    print("=" * 60)

    ax = Antarctic(headless=False)  # 可视化模式，方便调试
    try:
        print("连接中...")
        ax.connect(skip_login=True)
        print("连接成功!")

        print("\n获取 BTCUSDT 资金费率...")
        funding = ax.get_funding_rate("BTCUSDT")

        print(f"  完整数据: {funding}")
        print(f"  Symbol: {funding['symbol']}")

        # 兼容新旧字段名
        if 'fundingRate' in funding:
            print(f"  费率: {funding['fundingRate'] * 100:.4f}%")
        elif 'rate' in funding:
            print(f"  费率: {funding['rate'] * 100:.4f}%")

        print(f"  倒计时: {funding['countdown']} 秒")

        if 'nextFundingTime' in funding:
            print(f"  下次结算: {funding['nextFundingTime']}")
        elif 'next_funding_time' in funding:
            print(f"  下次结算: {funding['next_funding_time']}")

        # 验证数据结构（兼容新旧字段名）
        assert 'symbol' in funding
        assert 'rate' in funding or 'fundingRate' in funding
        assert 'countdown' in funding

        # 获取费率值
        rate_value = funding.get('fundingRate') or funding.get('rate')
        assert -0.01 < rate_value < 0.01, f"费率 {rate_value} 超出合理范围"
        assert 0 <= funding['countdown'] <= 28800, f"倒计时 {funding['countdown']} 超出合理范围"

        print("\n✅ 资金费率测试通过!")
        return True

    except Exception as e:
        print(f"\n❌ 资金费率测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        ax.close()


def test_ticker():
    """测试行情摘要获取"""
    print("\n" + "=" * 60)
    print("测试: get_ticker()")
    print("=" * 60)

    ax = Antarctic(headless=False)  # 可视化模式，方便调试
    try:
        print("连接中...")
        ax.connect(skip_login=True)
        print("连接成功!")

        print("\n获取 BTCUSDT 行情...")
        ticker = ax.get_ticker("BTCUSDT")

        print(f"  Symbol: {ticker['symbol']}")
        print(f"  最新价: {ticker['last']:,.2f} USDT")
        print(f"  指数价格: {ticker['index_price']:,.2f} USDT")
        print(f"  标记价格: {ticker['mark_price']:,.2f} USDT")
        print(f"  24h 涨跌: {ticker['change_24h'] * 100:+.2f}%")
        print(f"  24h 最高: {ticker['high_24h']:,.2f} USDT")
        print(f"  24h 最低: {ticker['low_24h']:,.2f} USDT")
        print(f"  开盘价: {ticker.get('open_price', ticker.get('last', 0)):,.2f} USDT")

        # 显示成交量信息
        if 'volume_24h' in ticker and ticker['volume_24h'] > 1:
            print(f"  24h 成交量: {ticker['volume_24h']:.4f} {ticker['symbol'].replace('USDT', '')}")
            print(f"  24h 成交额: {ticker['volume_24h_usdt']:,.0f} USDT")
            # 验证: 成交量 × 价格 ≈ 成交额
            calculated_turnover = ticker['volume_24h'] * ticker['last']
            print(f"  验证: {ticker['volume_24h']:.4f} × {ticker['last']:,.2f} ≈ {calculated_turnover:,.0f} USDT")
        else:
            print(f"  24h 成交量: {ticker['volume_24h']:,.4f} {ticker['symbol'].replace('USDT', '')}")
            print(f"  24h 成交额: {ticker['volume_24h_usdt']:,.0f} USDT")

        # 显示持仓量信息
        if 'open_interest' in ticker and ticker['open_interest'] > 0:
            oi_usdt = ticker['open_interest']
            print(f"  持仓量: {oi_usdt:,.0f} USDT")

            if 'open_interest_contracts' in ticker:
                oi_contracts = ticker['open_interest_contracts']
                oi_btc = oi_contracts * ticker.get('contract_size', 0.0001)
                print(f"  持仓量(张数): {oi_contracts:,.0f} 张")
                print(f"  持仓量(BTC): {oi_btc:.2f} BTC")

                # 验证计算: 持仓量(BTC) × 当前价格 ≈ 持仓量(USDT)
                calculated_usdt = oi_btc * ticker['last']
                print(f"  验证: {oi_btc:.2f} BTC × {ticker['last']:,.2f} ≈ {calculated_usdt:,.0f} USDT")

                if 'contract_size' in ticker:
                    print(f"  合约面值: {ticker['contract_size']:.6f} {ticker['symbol'].replace('USDT', '')}/张")

        # 显示买卖价
        if 'bid_price' in ticker and ticker['bid_price'] > 0:
            print(f"  最优买价: {ticker['bid_price']:,.2f} USDT")
        if 'ask_price' in ticker and ticker['ask_price'] > 0:
            print(f"  最优卖价: {ticker['ask_price']:,.2f} USDT")

        # 验证数据结构
        assert 'symbol' in ticker
        assert 'last' in ticker
        assert 'mark_price' in ticker

        # 验证数值合理性 (BTC 价格应在合理范围)
        assert 10000 < ticker['last'] < 500000, f"价格 {ticker['last']} 超出合理范围"

        print("\n✅ 行情摘要测试通过!")
        return True

    except Exception as e:
        print(f"\n❌ 行情摘要测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        ax.close()


def test_multi_symbol():
    """测试多交易对切换"""
    print("\n" + "=" * 60)
    print("测试: 多交易对切换")
    print("=" * 60)

    ax = Antarctic(headless=False)  # 可视化模式，方便调试
    try:
        print("连接中...")
        ax.connect(skip_login=True)
        print("连接成功!")

        symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]

        for symbol in symbols:
            print(f"\n获取 {symbol} 数据...")
            orderbook = ax.get_orderbook(symbol, depth=3)
            print(f"  {symbol} 最优买价: {orderbook['bids'][0]['px'] if orderbook['bids'] else 'N/A'}")
            print(f"  {symbol} 最优卖价: {orderbook['asks'][0]['px'] if orderbook['asks'] else 'N/A'}")
            time.sleep(1)  # 避免请求过快

        print("\n✅ 多交易对切换测试通过!")
        return True

    except Exception as e:
        print(f"\n❌ 多交易对切换测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        ax.close()


def run_all_tests():
    """运行所有测试"""
    print("\n" + "#" * 60)
    print("Antarctic SDK 公开数据接口测试")
    print("#" * 60)

    results = {}

    # 运行各项测试
    results['orderbook'] = test_orderbook()
    results['funding_rate'] = test_funding_rate()
    results['ticker'] = test_ticker()
    results['multi_symbol'] = test_multi_symbol()

    # 汇总结果
    print("\n" + "=" * 60)
    print("测试结果汇总")
    print("=" * 60)

    passed = 0
    failed = 0
    for test_name, result in results.items():
        status = "✅ 通过" if result else "❌ 失败"
        print(f"  {test_name}: {status}")
        if result:
            passed += 1
        else:
            failed += 1

    print(f"\n总计: {passed} 通过, {failed} 失败")

    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)

