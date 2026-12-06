import unittest

from orderbook import (BUY, CANCELLED, FILLED, OPEN, PARTIAL, SELL, OrderBook,
                       Trade)
from simulator import generate_orders, replay


class TestRestingOrders(unittest.TestCase):
    def setUp(self):
        self.book = OrderBook()

    def test_empty_book(self):
        self.assertIsNone(self.book.best_bid())
        self.assertIsNone(self.book.best_ask())
        self.assertIsNone(self.book.spread())

    def test_best_bid_ask_and_spread(self):
        self.book.add_limit(BUY, 99, 10)
        self.book.add_limit(BUY, 100, 10)
        self.book.add_limit(SELL, 103, 10)
        self.book.add_limit(SELL, 102, 10)
        self.assertEqual(self.book.best_bid(), 100)
        self.assertEqual(self.book.best_ask(), 102)
        self.assertEqual(self.book.spread(), 2)

    def test_non_crossing_orders_do_not_trade(self):
        self.assertEqual(self.book.add_limit(BUY, 100, 10), [])
        self.assertEqual(self.book.add_limit(SELL, 101, 10), [])
        self.assertEqual(self.book.trades, [])

    def test_depth_aggregates_levels(self):
        self.book.add_limit(BUY, 100, 10)
        self.book.add_limit(BUY, 100, 5)
        self.book.add_limit(BUY, 98, 7)
        self.book.add_limit(BUY, 99, 1)
        self.assertEqual(self.book.depth(BUY), [(100, 15), (99, 1), (98, 7)])
        self.assertEqual(self.book.depth(BUY, n_levels=1), [(100, 15)])


class TestMatching(unittest.TestCase):
    def setUp(self):
        self.book = OrderBook()

    def test_exact_fill(self):
        self.book.add_limit(SELL, 100, 50, order_id="s1")
        trades = self.book.add_limit(BUY, 100, 50, order_id="b1")
        self.assertEqual(trades, [Trade("b1", "s1", 100, 50)])
        self.assertEqual(self.book.get_order("s1").status, FILLED)
        self.assertEqual(self.book.get_order("b1").status, FILLED)
        self.assertIsNone(self.book.best_ask())
        self.assertIsNone(self.book.best_bid())

    def test_partial_fill_incoming_rests(self):
        self.book.add_limit(SELL, 100, 40, order_id="s1")
        trades = self.book.add_limit(BUY, 100, 100, order_id="b1")
        self.assertEqual(trades, [Trade("b1", "s1", 100, 40)])
        b1 = self.book.get_order("b1")
        self.assertEqual(b1.status, PARTIAL)
        self.assertEqual(b1.remaining, 60)
        self.assertEqual(self.book.best_bid(), 100)
        self.assertEqual(self.book.depth(BUY), [(100, 60)])

    def test_partial_fill_resting_stays(self):
        self.book.add_limit(SELL, 100, 100, order_id="s1")
        self.book.add_limit(BUY, 100, 30, order_id="b1")
        self.assertEqual(self.book.get_order("s1").status, PARTIAL)
        self.assertEqual(self.book.depth(SELL), [(100, 70)])

    def test_trade_happens_at_resting_price(self):
        self.book.add_limit(SELL, 100, 10, order_id="s1")
        trades = self.book.add_limit(BUY, 105, 10, order_id="b1")
        self.assertEqual(trades[0].price, 100)

    def test_sell_limit_matches_bids(self):
        self.book.add_limit(BUY, 101, 10, order_id="b1")
        self.book.add_limit(BUY, 100, 10, order_id="b2")
        trades = self.book.add_limit(SELL, 100, 15, order_id="s1")
        self.assertEqual(trades, [Trade("b1", "s1", 101, 10),
                                  Trade("b2", "s1", 100, 5)])

    def test_limit_stops_at_its_price(self):
        self.book.add_limit(SELL, 100, 10, order_id="s1")
        self.book.add_limit(SELL, 102, 10, order_id="s2")
        trades = self.book.add_limit(BUY, 101, 25, order_id="b1")
        self.assertEqual(trades, [Trade("b1", "s1", 100, 10)])
        self.assertEqual(self.book.best_bid(), 101)
        self.assertEqual(self.book.best_ask(), 102)

    def test_market_order_sweeps_levels(self):
        self.book.add_limit(SELL, 100, 10, order_id="s1")
        self.book.add_limit(SELL, 101, 10, order_id="s2")
        self.book.add_limit(SELL, 102, 10, order_id="s3")
        trades = self.book.add_market(BUY, 25, order_id="m1")
        self.assertEqual(trades, [Trade("m1", "s1", 100, 10),
                                  Trade("m1", "s2", 101, 10),
                                  Trade("m1", "s3", 102, 5)])
        self.assertEqual(self.book.best_ask(), 102)
        self.assertEqual(self.book.depth(SELL), [(102, 5)])

    def test_market_order_unfilled_remainder_dropped(self):
        self.book.add_limit(BUY, 100, 10, order_id="b1")
        trades = self.book.add_market(SELL, 50, order_id="m1")
        self.assertEqual(sum(t.quantity for t in trades), 10)
        m1 = self.book.get_order("m1")
        self.assertEqual(m1.filled, 10)
        self.assertEqual(m1.status, CANCELLED)
        self.assertIsNone(self.book.best_ask())  # market orders never rest

    def test_market_order_on_empty_book(self):
        self.assertEqual(self.book.add_market(BUY, 10), [])


class TestPriceTimePriority(unittest.TestCase):
    def test_fifo_at_same_price(self):
        book = OrderBook()
        book.add_limit(SELL, 100, 10, order_id="first")
        book.add_limit(SELL, 100, 10, order_id="second")
        book.add_limit(SELL, 100, 10, order_id="third")
        trades = book.add_limit(BUY, 100, 15, order_id="b")
        self.assertEqual([t.sell_id for t in trades], ["first", "second"])
        self.assertEqual(book.get_order("second").remaining, 5)
        self.assertEqual(book.get_order("third").status, OPEN)

    def test_better_price_beats_earlier_time(self):
        book = OrderBook()
        book.add_limit(BUY, 99, 10, order_id="early")
        book.add_limit(BUY, 100, 10, order_id="better")
        trades = book.add_market(SELL, 10)
        self.assertEqual(trades[0].buy_id, "better")


class TestCancellation(unittest.TestCase):
    def setUp(self):
        self.book = OrderBook()

    def test_cancel_updates_status(self):
        self.book.add_limit(BUY, 100, 10, order_id="b1")
        self.assertTrue(self.book.cancel("b1"))
        self.assertEqual(self.book.get_order("b1").status, CANCELLED)
        self.assertIsNone(self.book.best_bid())

    def test_cancelled_order_is_skipped_in_matching(self):
        self.book.add_limit(SELL, 100, 10, order_id="s1")
        self.book.add_limit(SELL, 100, 10, order_id="s2")
        self.book.cancel("s1")
        trades = self.book.add_limit(BUY, 100, 10, order_id="b1")
        self.assertEqual(trades, [Trade("b1", "s2", 100, 10)])

    def test_cancel_middle_of_queue(self):
        for oid in ("a", "b", "c"):
            self.book.add_limit(SELL, 100, 10, order_id=oid)
        self.book.cancel("b")
        trades = self.book.add_market(BUY, 30)
        self.assertEqual([t.sell_id for t in trades], ["a", "c"])

    def test_cancel_best_level_exposes_next(self):
        self.book.add_limit(BUY, 101, 10, order_id="b1")
        self.book.add_limit(BUY, 100, 10, order_id="b2")
        self.book.cancel("b1")
        self.assertEqual(self.book.best_bid(), 100)
        self.assertEqual(self.book.depth(BUY), [(100, 10)])

    def test_cancel_unknown_or_filled_returns_false(self):
        self.assertFalse(self.book.cancel("nope"))
        self.book.add_limit(SELL, 100, 10, order_id="s1")
        self.book.add_limit(BUY, 100, 10, order_id="b1")
        self.assertFalse(self.book.cancel("s1"))
        self.assertEqual(self.book.get_order("s1").status, FILLED)

    def test_cancel_twice(self):
        self.book.add_limit(BUY, 100, 10, order_id="b1")
        self.assertTrue(self.book.cancel("b1"))
        self.assertFalse(self.book.cancel("b1"))

    def test_partial_then_cancel_keeps_fill(self):
        self.book.add_limit(BUY, 100, 10, order_id="b1")
        self.book.add_market(SELL, 4)
        self.assertTrue(self.book.cancel("b1"))
        b1 = self.book.get_order("b1")
        self.assertEqual((b1.filled, b1.status), (4, CANCELLED))

    def test_new_order_at_level_of_only_cancelled_orders(self):
        self.book.add_limit(SELL, 100, 10, order_id="s1")
        self.book.cancel("s1")
        self.book.add_limit(SELL, 100, 5, order_id="s2")
        self.assertEqual(self.book.best_ask(), 100)
        trades = self.book.add_market(BUY, 10)
        self.assertEqual(trades, [Trade(trades[0].buy_id, "s2", 100, 5)])


class TestValidation(unittest.TestCase):
    def setUp(self):
        self.book = OrderBook()

    def test_bad_side(self):
        with self.assertRaises(ValueError):
            self.book.add_limit("hold", 100, 10)

    def test_bad_quantity(self):
        for qty in (0, -5, 1.5):
            with self.assertRaises(ValueError):
                self.book.add_limit(BUY, 100, qty)

    def test_bad_price(self):
        for price in (0, -1, None):
            with self.assertRaises(ValueError):
                self.book.add_limit(BUY, price, 10)

    def test_duplicate_id(self):
        self.book.add_limit(BUY, 100, 10, order_id=7)
        with self.assertRaises(ValueError):
            self.book.add_limit(BUY, 100, 10, order_id=7)

    def test_auto_ids_skip_taken_ids(self):
        self.book.add_limit(BUY, 100, 10, order_id=1)
        self.book.add_limit(BUY, 100, 10)
        self.assertEqual(len(self.book.orders), 2)


class TestSimulatedStream(unittest.TestCase):
    """Run a long random stream and check book-wide invariants."""

    def test_invariants_hold(self):
        book = OrderBook()
        replay(book, generate_orders(5000, seed=42))

        # Book is never crossed.
        bid, ask = book.best_bid(), book.best_ask()
        if bid is not None and ask is not None:
            self.assertLess(bid, ask)

        # Shares bought == shares sold, and match each order's fills.
        filled = {}
        for t in book.trades:
            self.assertGreater(t.quantity, 0)
            filled[t.buy_id] = filled.get(t.buy_id, 0) + t.quantity
            filled[t.sell_id] = filled.get(t.sell_id, 0) + t.quantity
        for oid, order in book.orders.items():
            self.assertEqual(order.filled, filled.get(oid, 0))
            self.assertLessEqual(order.filled, order.quantity)

        # Every price in a heap has a level, and vice versa.
        for side in (book._bids, book._asks):
            self.assertEqual(sorted(side.heap._data), sorted(side.levels))


if __name__ == "__main__":
    unittest.main()
