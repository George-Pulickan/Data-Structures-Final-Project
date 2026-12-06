import heapq
import random
import unittest

from heap import MaxHeap, MinHeap


def is_heap(data, before):
    """Every parent belongs above (or ties with) its children."""
    for i in range(1, len(data)):
        if before(data[i], data[(i - 1) // 2]):
            return False
    return True


class TestMinHeap(unittest.TestCase):
    def test_empty(self):
        h = MinHeap()
        self.assertTrue(h.is_empty())
        self.assertEqual(len(h), 0)
        with self.assertRaises(IndexError):
            h.pop()
        with self.assertRaises(IndexError):
            h.peek()

    def test_single_element(self):
        h = MinHeap()
        h.push(5)
        self.assertEqual(h.peek(), 5)
        self.assertEqual(h.pop(), 5)
        self.assertTrue(h.is_empty())

    def test_pops_in_sorted_order(self):
        rng = random.Random(1)
        values = [rng.randint(-1000, 1000) for _ in range(500)]
        h = MinHeap()
        for v in values:
            h.push(v)
        self.assertEqual([h.pop() for _ in range(len(values))], sorted(values))

    def test_duplicates(self):
        h = MinHeap()
        for v in [3, 1, 3, 1, 2, 2]:
            h.push(v)
        self.assertEqual([h.pop() for _ in range(6)], [1, 1, 2, 2, 3, 3])

    def test_invariant_holds_after_mixed_ops(self):
        rng = random.Random(2)
        h = MinHeap()
        for _ in range(2000):
            if h.is_empty() or rng.random() < 0.6:
                h.push(rng.randint(0, 100))
            else:
                h.pop()
            self.assertTrue(is_heap(h._data, lambda a, b: a < b))

    def test_matches_heapq(self):
        rng = random.Random(3)
        h, ref = MinHeap(), []
        for _ in range(1000):
            if ref and rng.random() < 0.4:
                self.assertEqual(h.pop(), heapq.heappop(ref))
            else:
                v = rng.random()
                h.push(v)
                heapq.heappush(ref, v)
            self.assertEqual(len(h), len(ref))


class TestMaxHeap(unittest.TestCase):
    def test_empty(self):
        h = MaxHeap()
        with self.assertRaises(IndexError):
            h.pop()
        with self.assertRaises(IndexError):
            h.peek()

    def test_pops_in_descending_order(self):
        rng = random.Random(4)
        values = [rng.uniform(0, 100) for _ in range(500)]
        h = MaxHeap()
        for v in values:
            h.push(v)
        self.assertEqual(h.peek(), max(values))
        self.assertEqual([h.pop() for _ in range(len(values))],
                         sorted(values, reverse=True))

    def test_invariant_holds_after_mixed_ops(self):
        rng = random.Random(5)
        h = MaxHeap()
        for _ in range(2000):
            if h.is_empty() or rng.random() < 0.6:
                h.push(rng.randint(0, 100))
            else:
                h.pop()
            self.assertTrue(is_heap(h._data, lambda a, b: a > b))


if __name__ == "__main__":
    unittest.main()
