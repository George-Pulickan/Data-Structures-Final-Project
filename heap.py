"""Array-based binary heaps (bootstrap subproject).

The heap is stored in a Python list. For the item at index i:
    parent      = (i - 1) // 2
    left child  = 2 * i + 1
    right child = 2 * i + 2

MinHeap keeps the smallest item on top (used for asks / sell prices).
MaxHeap keeps the largest item on top (used for bids / buy prices).

    push  O(log N)
    pop   O(log N)
    peek  O(1)
"""


class _BinaryHeap:
    """Shared heap logic. Subclasses define _before(a, b): True if a belongs above b."""

    def __init__(self):
        self._data = []

    def _before(self, a, b):
        raise NotImplementedError

    def __len__(self):
        return len(self._data)

    def is_empty(self):
        return len(self._data) == 0

    def peek(self):
        if not self._data:
            raise IndexError("peek from empty heap")
        return self._data[0]

    def push(self, item):
        self._data.append(item)
        self._sift_up(len(self._data) - 1)

    def pop(self):
        if not self._data:
            raise IndexError("pop from empty heap")
        top = self._data[0]
        last = self._data.pop()
        if self._data:
            self._data[0] = last
            self._sift_down(0)
        return top

    def _sift_up(self, i):
        data = self._data
        while i > 0:
            parent = (i - 1) // 2
            if self._before(data[i], data[parent]):
                data[i], data[parent] = data[parent], data[i]
                i = parent
            else:
                break

    def _sift_down(self, i):
        data = self._data
        n = len(data)
        while True:
            left = 2 * i + 1
            right = left + 1
            best = i
            if left < n and self._before(data[left], data[best]):
                best = left
            if right < n and self._before(data[right], data[best]):
                best = right
            if best == i:
                break
            data[i], data[best] = data[best], data[i]
            i = best


class MinHeap(_BinaryHeap):
    def _before(self, a, b):
        return a < b


class MaxHeap(_BinaryHeap):
    def _before(self, a, b):
        return a > b
