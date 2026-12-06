"""Walkthrough of the matching engine, for the project demo video.

    python3 demo.py           # pauses between steps (press Enter)
    python3 demo.py --no-wait # runs straight through
"""

import sys
import time

from orderbook import BUY, SELL, OrderBook
from simulator import generate_orders, replay

WAIT = "--no-wait" not in sys.argv


def step(title):
    if WAIT:
        input("\n[Enter] ")
    print(f"\n=== {title} " + "=" * max(0, 60 - len(title)))


def show(book, levels=5):
    """Print the book as a price ladder: asks on top, bids below."""
    asks = list(reversed(book.depth(SELL, levels)))
    bids = book.depth(BUY, levels)
    print("        price    qty")
    for price, qty in asks:
        print(f"  ASK  {price:>6}  {qty:>5}")
    print("  " + "-" * 20)
    for price, qty in bids:
        print(f"  BID  {price:>6}  {qty:>5}")
    print(f"  best bid={book.best_bid()}  best ask={book.best_ask()}  "
          f"spread={book.spread()}")


def show_trades(trades):
    if not trades:
        print("  (no trades)")
    for t in trades:
        print(f"  TRADE  {t.quantity:>3} @ {t.price}   buyer={t.buy_id}  seller={t.sell_id}")


def main():
    book = OrderBook()

    step("1. Build a book with resting limit orders")
    book.add_limit(SELL, 101, 50, order_id="alice")
    book.add_limit(SELL, 101, 30, order_id="bob")    # same price, arrives later
    book.add_limit(SELL, 102, 40, order_id="carol")
    book.add_limit(BUY, 99, 25, order_id="dave")
    book.add_limit(BUY, 98, 60, order_id="erin")
    show(book)

    step("2. Buy limit @ 101 for 60: time priority at one price")
    trades = book.add_limit(BUY, 101, 60, order_id="frank")
    show_trades(trades)
    print("  alice arrived first, so she fills completely before bob.")
    print(f"  alice: {book.get_order('alice').status}, "
          f"bob: {book.get_order('bob').status} "
          f"({book.get_order('bob').remaining} left)")
    show(book)

    step("3. Market buy for 50: sweeps across price levels")
    trades = book.add_market(BUY, 50, order_id="grace")
    show_trades(trades)
    show(book)

    step("4. Cancel dave (the best bid) in O(1)")
    print(f"  cancel('dave') -> {book.cancel('dave')}")
    print(f"  dave's status: {book.get_order('dave').status}")
    show(book)

    step("5. Sell limit @ 97 for 70: price priority and partial fill")
    trades = book.add_limit(SELL, 97, 70, order_id="heidi")
    show_trades(trades)
    print("  dave was cancelled, so erin @ 98 fills; heidi's leftover 10 rests @ 97.")
    show(book)

    step("6. Simulate 100,000 random orders")
    events = list(generate_orders(100_000, seed=7))
    big = OrderBook()
    start = time.perf_counter()
    n_trades = replay(big, events)
    elapsed = time.perf_counter() - start
    print(f"  {len(events):,} events -> {n_trades:,} trades in {elapsed:.2f} s "
          f"({len(events) / elapsed:,.0f} events/s)")
    show(big)


if __name__ == "__main__":
    main()
