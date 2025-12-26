#!/usr/bin/env python3
"""
Bitfinex Push Interval Test

Diagnose orderbook and trades push intervals to identify stale data issues.
"""

import asyncio
import sys
import os
import time
from collections import deque
from datetime import datetime
from typing import List
import statistics

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sdk.bitfinex import BitfinexAdapter


class PushIntervalTester:
    """Push interval tester for Bitfinex"""

    def __init__(self, test_duration: int = 120, market_type: str = "spot"):
        self.test_duration = test_duration
        self.market_type = market_type

        # Push records
        self.orderbook_pushes: deque = deque(maxlen=10000)
        self.trades_pushes: deque = deque(maxlen=10000)

        # Stale count
        self.stale_orderbook_count = 0
        self.total_orderbook_checks = 0
        self.fresh_orderbook_checks = 0

        # Adapter
        self.adapter = BitfinexAdapter(trades_window=60.0)
        self.cache_threshold = self.adapter.cache_threshold

    async def run(self):
        """Run the test"""
        print("=" * 60)
        print("Bitfinex Push Interval Test")
        print(f"Market Type: {self.market_type}")
        print(f"Test Duration: {self.test_duration} seconds")
        print(f"Start Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 60)
        print()

        try:
            # Subscribe
            print("[1/3] Subscribing to data stream...")
            await self.adapter.subscribe("BTC", market_type=self.market_type)

            # Get symbol info
            symbol = self.adapter.get_symbol("BTC", self.market_type)
            symbol_info = self.adapter.get_symbol_info(symbol)
            if symbol_info:
                print(f"[2/3] Subscribed: {symbol}")
                print(f"    - Cache threshold: {self.cache_threshold} seconds")
                print(f"    - Price precision: {symbol_info.get('price_precision')}")
                print(f"    - Tick size: {symbol_info.get('tick_size')}")
                print(f"    - Trades window: {self.adapter.trades_window} seconds")
            print()

            # Stage 1: Record push intervals
            print(f"Stage 1: Recording push intervals ({self.test_duration} seconds)...")
            print("-" * 60)
            await self._stage1_record_intervals()

            # Stage 2: Check data freshness
            print()
            print(f"Stage 2: Checking data freshness ({self.test_duration} seconds)...")
            print("-" * 60)
            await self._stage2_check_freshness()

            # Print summary
            self._print_summary()

        except Exception as e:
            print(f"\n[ERROR] Test failed: {e}")
            import traceback
            traceback.print_exc()
        finally:
            await self.adapter.close()
            print("\n" + "=" * 60)
            print(f"End Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print("=" * 60)

    async def _stage1_record_intervals(self):
        """Stage 1: Record push intervals"""
        print("Recording push intervals...")

        start_time = time.time()
        end_time = start_time + self.test_duration

        while time.time() < end_time:
            await asyncio.sleep(0.1)  # 100ms sampling

            current_time = time.time()

            # Record orderbook timestamps
            symbol = self.adapter.get_symbol("BTC", self.market_type)
            if symbol in self.adapter.cache:
                orderbook = self.adapter.cache[symbol].get('orderbook')
                if orderbook:
                    timestamp = orderbook.get('timestamp', 0)
                    self.orderbook_pushes.append(timestamp)

            # Record trades timestamps
            if symbol in self.adapter.cache:
                trades = self.adapter.cache[symbol].get('trades')
                if trades and len(trades) > 0:
                    latest_trade = trades[-1]
                    timestamp = latest_trade.get('timestamp', 0) / 1000.0
                    self.trades_pushes.append(timestamp)

        ob_count = len(self.orderbook_pushes)
        trades_count = len(self.trades_pushes)
        print(f"  Orderbook pushes: {ob_count}")
        print(f"  Trades pushes: {trades_count}")
        print()

        # Calculate and display statistics
        if ob_count > 1:
            print("Orderbook push interval statistics (seconds):")
            self._print_intervals(list(self.orderbook_pushes))

        if trades_count > 1:
            print()
            print("Trades push interval statistics (seconds):")
            self._print_intervals(list(self.trades_pushes))

    async def _stage2_check_freshness(self):
        """Stage 2: Check data freshness every 1 second"""
        print("Checking data freshness every 1 second...")

        for i in range(self.test_duration):
            await asyncio.sleep(1.0)
            self.total_orderbook_checks += 1

            current_time = time.time()

            # Check orderbook freshness
            symbol = self.adapter.get_symbol("BTC", self.market_type)
            if symbol in self.adapter.cache:
                is_fresh = self.adapter.is_orderbook_fresh("BTC", self.market_type)
                if is_fresh:
                    self.fresh_orderbook_checks += 1
                else:
                    self.stale_orderbook_count += 1

                    # Show stale details
                    orderbook = self.adapter.cache[symbol].get('orderbook')
                    if orderbook:
                        ob_timestamp = orderbook.get('timestamp', 0)
                        time_since = current_time - ob_timestamp

                        # Only show details for first few or when stale
                        if i < 5 or time_since > self.cache_threshold:
                            print(f"  Check {i+1}: Orderbook STALE ({time_since:.3f}s, threshold={self.cache_threshold}s)")

        print(f"Total checks: {self.total_orderbook_checks}")
        print(f"Fresh checks: {self.fresh_orderbook_checks}")
        print(f"Stale checks: {self.stale_orderbook_count}")
        if self.total_orderbook_checks > 0:
            print(f"Stale ratio: {self.stale_orderbook_count/self.total_orderbook_checks*100:.2f}%")

    def _print_intervals(self, timestamps: List[float]):
        """Print interval statistics"""
        if len(timestamps) < 2:
            print("  No data")
            return

        intervals = []
        for i in range(1, len(timestamps)):
            interval = timestamps[i] - timestamps[i-1]
            if 0.001 < interval < 10.0:  # Filter outliers
                intervals.append(interval)

        if not intervals:
            print("  No valid intervals")
            return

        mean = statistics.mean(intervals)
        median = statistics.median(intervals)
        min_val = min(intervals)
        max_val = max(intervals)
        stdev = statistics.stdev(intervals) if len(intervals) > 1 else 0.0

        print(f"  Samples: {len(intervals)}")
        print(f"  Mean interval: {mean:.4f}s ({mean*1000:.1f}ms)")
        print(f"  Median interval: {median:.4f}s ({median*1000:.1f}ms)")
        print(f"  Min interval: {min_val:.4f}s ({min_val*1000:.1f}ms)")
        print(f"  Max interval: {max_val:.4f}s ({max_val*1000:.1f}ms)")
        print(f"  Std dev: {stdev:.4f}s ({stdev*1000:.1f}ms)")

        # Analysis
        print()
        print("  Push frequency analysis:")
        freq = 1.0 / mean
        print(f"    Push frequency: {freq:.2f} Hz")

        if mean > 0.1:
            print(f"    [WARNING] Mean interval {mean:.3f}s is slow, possible latency issues")
        if max_val - min_val > 0.5:
            print(f"    [WARNING] Interval range {max_val-min_val:.3f}s is large, unstable pushes")
        if max_val > 1.0:
            print(f"    [WARNING] Max interval {max_val:.3f}s exceeds cache threshold {self.cache_threshold}s")

    def _print_summary(self):
        """Print summary"""
        print()
        print("=" * 60)
        print("Test Summary")
        print("=" * 60)

        # Use adapter's built-in stats
        stats = self.adapter.get_push_stats()

        print("Adapter built-in statistics (real-time calculation):")
        print()
        print("Orderbook statistics:")
        print(f"  Mean interval: {stats['orderbook_avg_interval']:.4f}s ({stats['orderbook_avg_interval']*1000:.1f}ms)")
        print(f"  Min interval: {stats['orderbook_min_interval']:.4f}s ({stats['orderbook_min_interval']*1000:.1f}ms)")
        print(f"  Max interval: {stats['orderbook_max_interval']:.4f}s ({stats['orderbook_max_interval']*1000:.1f}ms)")

        print()
        print("Trades statistics:")
        print(f"  Mean interval: {stats['trades_avg_interval']:.4f}s ({stats['trades_avg_interval']*1000:.1f}ms)")
        print(f"  Min interval: {stats['trades_min_interval']:.4f}s ({stats['trades_min_interval']*1000:.1f}ms)")
        print(f"  Max interval: {stats['trades_max_interval']:.4f}s ({stats['trades_max_interval']*1000:.1f}ms)")

        print()
        print("Diagnostic recommendations:")
        print("-" * 60)

        if stats['orderbook_max_interval'] > self.cache_threshold:
            print(f"[ISSUE 1] Orderbook max interval {stats['orderbook_max_interval']:.3f}s > cache threshold {self.cache_threshold}s")
            print(f"    - Recommendation: Investigate main loop delay or network latency")
        else:
            print(f"[OK] Orderbook max interval {stats['orderbook_max_interval']:.3f}s within cache threshold {self.cache_threshold}s")

        # Check push frequency
        ob_freq = 1.0 / stats['orderbook_avg_interval'] if stats['orderbook_avg_interval'] > 0 else 0
        if ob_freq > 5:
            print(f"[ISSUE 2] Orderbook push frequency {ob_freq:.2f} Hz is very high")
        elif ob_freq > 1:
            print(f"[INFO] Orderbook push frequency {ob_freq:.2f} Hz")
        else:
            print(f"[OK] Orderbook push frequency {ob_freq:.2f} Hz")

        # Check stale warnings
        if self.stale_orderbook_count > 0:
            stale_ratio = self.stale_orderbook_count / self.total_orderbook_checks if self.total_orderbook_checks > 0 else 0
            print(f"[ISSUE 3] Stale warnings: {self.stale_orderbook_count} / {self.total_orderbook_checks} ({stale_ratio*100:.2f}%)")
            print(f"    - Possible causes: Main loop delay, strict cache threshold, or race condition")
        else:
            print(f"[OK] No stale warnings detected")

        print("=" * 60)


async def main():
    """Main function"""
    import argparse

    parser = argparse.ArgumentParser(
        description='Test Bitfinex push interval and diagnose stale data issues'
    )

    parser.add_argument(
        '--market',
        choices=['spot', 'perp'],
        default='spot',
        help='Market type: spot (spot) or perp (perpetual)'
    )
    parser.add_argument(
        '--duration',
        type=int,
        default=120,
        help='Test duration in seconds, default 120'
    )

    args = parser.parse_args()

    # Create and run tester
    tester = PushIntervalTester(test_duration=args.duration, market_type=args.market)
    await tester.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
        sys.exit(0)

