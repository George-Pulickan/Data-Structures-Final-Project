"""Performance experiments for the Big-O analysis.

    python3 benchmark.py          # full run (a few seconds)
    python3 benchmark.py --quick  # smaller sizes

1. Custom MinHeap vs heapq: push N then pop N        expect O(N log N) total
2. Order lookup: dict vs linear scan of a list       expect O(1) vs O(N)
3. Best bid peek as the book grows                   expect O(1)
4. Matching engine throughput on a simulated stream
"""

import heapq
import random
import sys
import time

from heap import MinHeap
from orderbook import BUY, OrderBook
from simulator import generate_orders, replay


def timed(fn):
    start = time.perf_counter()
    fn()
    return time.perf_counter() - start


def bench_heaps(sizes):
    print("\n1) Push N then pop N: custom MinHeap vs heapq")
    print(f"{'N':>9} {'custom (s)':>11} {'heapq (s)':>10} {'ratio':>6} "
          f"{'custom us/op':>13} {'N log2 N growth':>16}")
    prev = None
    for n in sizes:
        rng = random.Random(n)
        values = [rng.random() for _ in range(n)]

        def custom():
            h = MinHeap()
            for v in values:
                h.push(v)
            for _ in range(n):
                h.pop()

        def builtin():
            h = []
            for v in values:
                heapq.heappush(h, v)
            for _ in range(n):
                heapq.heappop(h)

        t_custom, t_builtin = timed(custom), timed(builtin)
        per_op = t_custom / (2 * n) * 1e6
        growth = ""
        if prev:
            n0, t0 = prev
            expected = (n * n.bit_length()) / (n0 * n0.bit_length())
            growth = f"{t_custom / t0:5.1f}x (exp {expected:4.1f}x)"
        print(f"{n:>9,} {t_custom:>11.4f} {t_builtin:>10.4f} "
              f"{t_custom / t_builtin:>5.1f}x {per_op:>13.2f} {growth:>16}")
        prev = (n, t_custom)


def bench_lookup(sizes, n_lookups=200):
    print(f"\n2) Order lookup ({n_lookups} random lookups): dict vs linear scan")
    print(f"{'N orders':>9} {'dict us/lookup':>15} {'scan us/lookup':>15} {'speedup':>9}")
    for n in sizes:
        book = OrderBook()
        for i in range(n):
            book.add_limit(BUY, 1 + i % 500, 10, order_id=i)
        as_list = list(book.orders.values())
        rng = random.Random(n)
        targets = [rng.randrange(n) for _ in range(n_lookups)]

        def by_dict():
            for t in targets:
                book.orders[t]

        def by_scan():
            for t in targets:
                for order in as_list:
                    if order.order_id == t:
                        break

        t_dict, t_scan = timed(by_dict), timed(by_scan)
        print(f"{n:>9,} {t_dict / n_lookups * 1e6:>15.3f} "
              f"{t_scan / n_lookups * 1e6:>15.1f} {t_scan / t_dict:>8.0f}x")


def bench_peek(sizes, n_peeks=10_000):
    print(f"\n3) best_bid() peek ({n_peeks:,} calls) as the book grows")
    print(f"{'N levels':>9} {'us/peek':>9}")
    for n in sizes:
        book = OrderBook()
        prices = list(range(1, n + 1))
        random.Random(n).shuffle(prices)
        for p in prices:
            book.add_limit(BUY, p, 10)

        def peeks():
            for _ in range(n_peeks):
                book.best_bid()

        print(f"{n:>9,} {timed(peeks) / n_peeks * 1e6:>9.3f}")


def bench_throughput(sizes):
    print("\n4) Matching engine throughput on a simulated order stream")
    print(f"{'events':>9} {'seconds':>8} {'events/s':>10} {'trades':>8}")
    for n in sizes:
        events = list(generate_orders(n, seed=7))
        book = OrderBook()
        start = time.perf_counter()
        n_trades = replay(book, events)
        elapsed = time.perf_counter() - start
        print(f"{n:>9,} {elapsed:>8.3f} {n / elapsed:>10,.0f} {n_trades:>8,}")


def main():
    quick = "--quick" in sys.argv
    sizes = [1_000, 10_000, 100_000] if quick else [1_000, 10_000, 100_000, 500_000]
    bench_heaps(sizes)
    bench_lookup([1_000, 10_000, 100_000])
    bench_peek([1_000, 10_000, 100_000])
    bench_throughput(sizes[:-1] if not quick else sizes)


if __name__ == "__main__":
    main()
