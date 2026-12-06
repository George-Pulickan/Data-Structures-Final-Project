# Limit Order Book & Matching Engine

CSE 20312 Data Structures final project (quant/trading domain)

A simple exchange matching engine in Python. You can send buy/sell limit and
market orders, and it matches them using price-time priority (best price first,
then whoever got there first). It handles partial fills and cancels, and can
report the best bid/ask, spread and depth.

## Files

| File | What it is |
|---|---|
| `heap.py` | bootstrap project: my own array-based MinHeap / MaxHeap |
| `orderbook.py` | Order, Trade and OrderBook (the matching engine) |
| `simulator.py` | generates random order streams for testing/benchmarks |
| `benchmark.py` | timing experiments for the Big-O analysis |
| `demo.py` | walkthrough of the engine used in my demo video |
| `tests/` | unit tests |

Only uses the standard library (Python 3.10+).

```bash
python3 -m unittest discover -s tests -t .   # run tests
python3 benchmark.py                         # benchmarks, takes ~10s
python3 benchmark.py --quick
python3 demo.py                              # demo (--no-wait to skip the pauses)
```

## Usage

```python
from orderbook import OrderBook, BUY, SELL

book = OrderBook()
book.add_limit(SELL, 101, 50, order_id="s1")
book.add_limit(SELL, 102, 50, order_id="s2")
book.add_limit(BUY, 99, 30, order_id="b1")

book.best_bid(), book.best_ask(), book.spread()   # (99, 101, 2)
book.add_market(BUY, 70)    # fills 50 @ 101 from s1, then 20 @ 102 from s2
book.cancel("b1")
book.get_order("s2").status # 'partial'
book.depth(SELL)            # [(102, 30)]
```

The simulator uses integer prices (think cents) so there are no float rounding issues.

## Design

| What I need | Structure | Course topic |
|---|---|---|
| Best bid (highest buy price) | `MaxHeap` of prices | Heaps / priority queues |
| Best ask (lowest sell price) | `MinHeap` of prices | Heaps / priority queues |
| FIFO at one price (time priority) | `collections.deque` per price level | Queues / linked lists |
| price -> queue at that price | `dict` | Hash tables |
| order id -> order (status, cancel) | `dict` | Hash tables |

Some notes:
- A price only gets pushed onto the heap once, when the first order at that
  price shows up. So a price is in the heap iff it's a key in the levels dict.
- Trades happen at the price of the order that was already sitting in the book.
- Cancels are lazy. cancel() just marks the order as cancelled (O(1)) instead of
  searching through the deque for it. Cancelled orders get thrown away later when
  they end up at the front of the best level, and empty levels get popped off the
  heap at that point. Each order only gets removed once so this is amortized O(1).
- If a market order can't be fully filled, the rest of it is dropped.

## Complexity

N = resting orders, L = price levels, k = fills produced by one incoming order.

| Operation | Cost |
|---|---|
| `get_order` / status | O(1) |
| `cancel` | O(1) |
| `best_bid` / `best_ask` / `spread` | O(1) amortized |
| `add_limit`, no match, existing level | O(1) |
| `add_limit`, no match, new level | O(log L) |
| `add_limit` / `add_market` with k fills | O(k + (levels emptied) * log L) |
| `depth` | O(N + L log L), only used for printing |

## Results

Ran on my Mac (Apple Silicon, Python 3.13) with `python3 benchmark.py`.

### 1. Push N then pop N: my heap vs heapq

| N | mine (s) | heapq (s) | mine / heapq | growth vs previous row (N log N predicts) |
|---:|---:|---:|---:|---:|
| 1,000 | 0.0014 | 0.0001 | 10.2x | |
| 10,000 | 0.0189 | 0.0017 | 11.0x | 13.8x (14.0x) |
| 100,000 | 0.2460 | 0.0232 | 10.6x | 13.0x (12.1x) |
| 500,000 | 1.5428 | 0.1731 | 8.9x | 6.3x (5.6x) |

Both are O(N log N) and my heap's growth is pretty close to what N log N
predicts. heapq is around 10x faster, but that's a constant factor: it's written
in C, and mine is plain Python with a method call for every comparison.

### 2. Order lookup: dict vs linear scan

| N orders | dict (us) | scan (us) | speedup |
|---:|---:|---:|---:|
| 1,000 | 0.03 | 6.7 | 237x |
| 10,000 | 0.03 | 60.1 | 1,838x |
| 100,000 | 0.55 | 645.9 | 1,179x |

The scan goes up about 10x every time N goes up 10x (O(N)), and the dict stays
basically flat (O(1)). The dict got a bit slower at 100k, I think because of
cache misses once the table gets big, not because of the Big-O.

### 3. best_bid()
About 0.26 us per call with 1k, 10k and 100k price levels, so O(1).

### 4. Throughput
Around 700k-800k events/s on a random stream (70% limit, 10% market, 20% cancel),
and it stays about the same from 1k up to 100k events.

## Testing

38 unittest tests, covering:

- heap: errors on empty, pops come out sorted, duplicates, checking the heap
  property after every op in a long random sequence, and comparing to heapq
- matching: exact and partial fills, trade price, limit prices, market orders
  going through multiple levels, market orders on an empty book
- priority: FIFO at the same price, better price beats earlier time
- cancels: status, cancelled orders get skipped, cancelling in the middle of a
  queue, cancelling twice / cancelling a filled order, etc.
- bad input: bad side, quantity, price, duplicate ids
- a 5000-event random simulation where I check the book never crosses, each
  order's filled amount matches its trades, and the heaps match the level dicts
