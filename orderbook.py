"""Limit order book and matching engine with price-time priority.

Data structures
---------------
- orders : dict  order_id -> Order          O(1) lookup / status / cancel
- levels : dict  price -> deque[Order]      FIFO queue at each price (time priority)
- bid heap (MaxHeap of prices)              best bid in O(1)
- ask heap (MinHeap of prices)              best ask in O(1)

Invariant: a price is in a side's heap exactly when it is a key in that
side's levels dict, so each price is pushed onto the heap only once.

Cancellation uses lazy deletion: the order is marked cancelled in O(1) and
left in its deque. Cancelled orders are discarded when they reach the front
of the best price level, and empty levels are popped off the heap then.
"""

from collections import deque
from dataclasses import dataclass, field
from itertools import count

from heap import MaxHeap, MinHeap

BUY = "buy"
SELL = "sell"

OPEN = "open"
PARTIAL = "partial"
FILLED = "filled"
CANCELLED = "cancelled"


@dataclass
class Order:
    order_id: int
    side: str
    price: float | None  # None for market orders
    quantity: int        # original quantity
    timestamp: int
    filled: int = 0
    cancelled: bool = False

    @property
    def remaining(self):
        return self.quantity - self.filled

    @property
    def status(self):
        if self.cancelled:
            return CANCELLED
        if self.filled == self.quantity:
            return FILLED
        if self.filled > 0:
            return PARTIAL
        return OPEN

    @property
    def is_active(self):
        return not self.cancelled and self.remaining > 0


@dataclass(frozen=True)
class Trade:
    buy_id: int
    sell_id: int
    price: float
    quantity: int


@dataclass
class _Side:
    heap: object
    levels: dict = field(default_factory=dict)


class OrderBook:
    def __init__(self):
        self._bids = _Side(MaxHeap())
        self._asks = _Side(MinHeap())
        self.orders = {}
        self.trades = []
        self._clock = count()
        self._ids = count(1)

    # ------------------------------------------------------------------ orders

    def add_limit(self, side, price, quantity, order_id=None):
        """Submit a limit order. Returns the list of trades it produced."""
        if price is None or price <= 0:
            raise ValueError("limit price must be positive")
        order = self._new_order(side, price, quantity, order_id)
        trades = self._match(order, limit=price)
        if order.remaining > 0:
            self._rest(order)
        return trades

    def add_market(self, side, quantity, order_id=None):
        """Submit a market order. Any quantity left unfilled is dropped."""
        order = self._new_order(side, None, quantity, order_id)
        trades = self._match(order, limit=None)
        if order.remaining > 0:
            order.cancelled = True  # nothing left to trade against
        return trades

    def cancel(self, order_id):
        """Cancel a resting order in O(1). Returns True if it was cancelled."""
        order = self.orders.get(order_id)
        if order is None or not order.is_active:
            return False
        order.cancelled = True
        return True

    def get_order(self, order_id):
        return self.orders.get(order_id)

    # ------------------------------------------------------------- market data

    def best_bid(self):
        return self._best_price(self._bids)

    def best_ask(self):
        return self._best_price(self._asks)

    def spread(self):
        bid, ask = self.best_bid(), self.best_ask()
        if bid is None or ask is None:
            return None
        return ask - bid

    def depth(self, side, n_levels=5):
        """Top n price levels as [(price, total active quantity), ...]."""
        book = self._side(side)
        rows = []
        for price, queue in book.levels.items():
            qty = sum(o.remaining for o in queue if o.is_active)
            if qty > 0:
                rows.append((price, qty))
        rows.sort(key=lambda row: row[0], reverse=(side == BUY))
        return rows[:n_levels]

    # ---------------------------------------------------------------- internal

    def _side(self, side):
        if side == BUY:
            return self._bids
        if side == SELL:
            return self._asks
        raise ValueError(f"side must be {BUY!r} or {SELL!r}")

    def _new_order(self, side, price, quantity, order_id):
        self._side(side)  # validates side
        if not isinstance(quantity, int) or quantity <= 0:
            raise ValueError("quantity must be a positive integer")
        if order_id is None:
            order_id = next(self._ids)
            while order_id in self.orders:
                order_id = next(self._ids)
        elif order_id in self.orders:
            raise ValueError(f"duplicate order_id {order_id!r}")
        order = Order(order_id, side, price, quantity, next(self._clock))
        self.orders[order_id] = order
        return order

    def _rest(self, order):
        book = self._side(order.side)
        queue = book.levels.get(order.price)
        if queue is None:
            queue = deque()
            book.levels[order.price] = queue
            book.heap.push(order.price)
        queue.append(order)

    def _clean_top(self, book):
        """Drop cancelled/filled orders at the best level; drop empty levels."""
        while not book.heap.is_empty():
            price = book.heap.peek()
            queue = book.levels[price]
            while queue and not queue[0].is_active:
                queue.popleft()
            if queue:
                return price, queue
            del book.levels[price]
            book.heap.pop()
        return None, None

    def _best_price(self, book):
        price, _ = self._clean_top(book)
        return price

    def _match(self, incoming, limit):
        opposite = self._asks if incoming.side == BUY else self._bids
        trades = []
        while incoming.remaining > 0:
            price, queue = self._clean_top(opposite)
            if price is None:
                break
            if limit is not None:
                if incoming.side == BUY and price > limit:
                    break
                if incoming.side == SELL and price < limit:
                    break
            resting = queue[0]
            qty = min(incoming.remaining, resting.remaining)
            incoming.filled += qty
            resting.filled += qty
            if incoming.side == BUY:
                trade = Trade(incoming.order_id, resting.order_id, price, qty)
            else:
                trade = Trade(resting.order_id, incoming.order_id, price, qty)
            trades.append(trade)
            if resting.remaining == 0:
                queue.popleft()
        self.trades.extend(trades)
        return trades
