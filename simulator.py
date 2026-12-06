"""Synthetic order stream generator.

Prices are whole numbers of ticks (e.g. cents) around a mid price that
follows a random walk, so floating-point rounding never affects matching.
"""

import random

from orderbook import BUY, SELL


def generate_orders(n, seed=0, mid=10_000, spread=20,
                    p_market=0.10, p_cancel=0.20):
    """Yield n events, as tuples of one of these shapes:

        ("limit", side, price, quantity)
        ("market", side, quantity)
        ("cancel", order_id)        # an id from an earlier limit order
    """
    rng = random.Random(seed)
    limit_ids = []
    next_id = 1
    for _ in range(n):
        mid = max(spread + 1, mid + rng.choice((-1, 0, 1)))
        side = rng.choice((BUY, SELL))
        qty = rng.randint(1, 100)
        r = rng.random()
        if r < p_cancel and limit_ids:
            yield ("cancel", rng.choice(limit_ids))
            continue
        if r < p_cancel + p_market:
            yield ("market", side, qty)
        else:
            offset = rng.randint(0, spread)
            price = mid - offset if side == BUY else mid + offset
            yield ("limit", side, price, qty)
            limit_ids.append(next_id)
        next_id += 1


def replay(book, events):
    """Feed events into an OrderBook. Returns the number of trades produced."""
    n_trades = 0
    for event in events:
        kind = event[0]
        if kind == "limit":
            n_trades += len(book.add_limit(event[1], event[2], event[3]))
        elif kind == "market":
            n_trades += len(book.add_market(event[1], event[2]))
        else:
            book.cancel(event[1])
    return n_trades
