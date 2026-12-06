# Limit Order Book & Matching Engine

CSE 20312 Data Structures — Final Project (Domain: Quant / Trading)

A simulated exchange matching engine in Python. It accepts buy/sell **limit** and
**market** orders, keeps a book ordered by **price-time priority**, produces
full and partial fills, supports cancellation, and reports best bid/ask, spread
and depth.

## Files

| File | What it is |
|---|---|
| `heap.py` | Bootstrap subproject: array-based `MinHeap` / `MaxHeap` written from scratch |
| `orderbook.py` | `Order`, `Trade`, `OrderBook` (matching engine) |
| `simulator.py` | Seeded synthetic order stream (limit / market / cancel) and `replay()` |
| `benchmark.py` | Big-O experiments |
| `demo.py` | Step-by-step walkthrough of the engine (used in the demo video) |
| `tests/` | `unittest` suite (heap invariants and matching engine) |

No third-party packages; Python 3.10+.

```bash
python3 -m unittest discover -s tests -t .   # run tests
python3 benchmark.py                         # run benchmarks (~10 s)
python3 benchmark.py --quick
python3 demo.py                              # interactive walkthrough (--no-wait to skip pauses)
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

Prices can be any comparable number; `simulator.py` uses integer ticks
(cents), so floating-point rounding never affects matching.

## Design

| Need | Structure | Course topic |
|---|---|---|
| Best bid (highest buy price) | `MaxHeap` of prices | Heaps / priority queues |
| Best ask (lowest sell price) | `MinHeap` of prices | Heaps / priority queues |
| FIFO at one price (time priority) | `collections.deque` per price level | Queues / linked lists |
| Price → its queue | `dict` | Hash tables |
| Order ID → order (status, cancel) | `dict` | Hash tables |

- Each price goes on its heap **once**, when its level is created. A price is
  in the heap exactly when it is a key in the levels dict.
- Trades execute at the **resting** order's price.
- **Cancellation is lazy:** `cancel()` marks the order cancelled in O(1)
  instead of searching the deque. Cancelled orders are discarded when they
  reach the front of the best level, and empty levels are popped off the heap
  then. Each order is removed at most once, so the cleanup is amortized O(1)
  per order.
- An unfilled remainder of a market order is dropped, not rested.

## Complexity

N = resting orders, L = price levels, k = fills produced by one incoming order.

| Operation | Cost |
|---|---|
| `get_order` / status | O(1) |
| `cancel` | O(1) |
| `best_bid` / `best_ask` / `spread` | O(1) amortized |
| `add_limit`, no match, existing level | O(1) |
| `add_limit`, no match, new level | O(log L) |
| `add_limit` / `add_market` with k fills | O(k + levels emptied · log L) |
| `depth` | O(N + L log L) (display only) |

## Results

Measured on Apple Silicon with Python 3.13 (`python3 benchmark.py`):

**1. Push N then pop N — custom heap vs `heapq`**

| N | custom (s) | heapq (s) | custom / heapq | growth vs previous (N log N predicts) |
|---:|---:|---:|---:|---:|
| 1,000 | 0.0014 | 0.0001 | 10.2× | |
| 10,000 | 0.0189 | 0.0017 | 11.0× | 13.8× (14.0×) |
| 100,000 | 0.2460 | 0.0232 | 10.6× | 13.0× (12.1×) |
| 500,000 | 1.5428 | 0.1731 | 8.9× | 6.3× (5.6×) |

Both scale as O(N log N); the custom heap's growth closely follows the
predicted N log N ratio. `heapq` is about **10× faster by a constant factor**
because its sift loops are written in C, while each step of the custom heap
runs Python bytecode and calls a method for each comparison.

**2. Order lookup — `dict` vs linear scan**

| N orders | dict (µs) | scan (µs) | speedup |
|---:|---:|---:|---:|
| 1,000 | 0.03 | 6.7 | 237× |
| 10,000 | 0.03 | 60.1 | 1,838× |
| 100,000 | 0.55 | 645.9 | 1,179× |

Linear scan grows about 10× per 10× more orders (O(N)); dict lookup stays
roughly flat (O(1)). The jump at 100k is probably the hash table no longer
fitting in CPU cache, not a change in Big-O.

**3. `best_bid()` peek** — about 0.26 µs at 1k, 10k and 100k price levels: O(1).

**4. Engine throughput** — about 700k–800k events/s on a simulated stream
(70% limit, 10% market, 20% cancel), steady from 1k to 100k events.

## Testing

38 `unittest` tests:

- **Heap:** empty/single-element errors, sorted pop order, duplicates, the
  heap invariant checked after every operation in random push/pop sequences,
  and results compared against `heapq`.
- **Matching:** exact fill, partial fill (incoming rests / resting remains),
  execution at the resting price, limit price boundaries, market sweeps across
  levels, market orders on a thin or empty book.
- **Priority:** FIFO at one price; a better price beats an earlier time.
- **Cancellation:** status update, skipped during matching, cancel in the
  middle of a queue, the next level exposed, unknown/filled/double cancel, a
  new order at a level holding only cancelled orders.
- **Validation:** bad side, quantity, price, duplicate IDs.
- **Simulation:** a 5,000-event random stream, then checks that the book is
  never crossed, every order's fills equal its trades, and the heaps match the
  level dicts.
