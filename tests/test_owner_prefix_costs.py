from collections import Counter
from itertools import permutations
import unittest

from scripts.owner_prefix_costs import ORDERS, cases, stats


class PrefixCosts(unittest.TestCase):
    def test_orders(self):
        for column in zip(*ORDERS, strict=True):
            self.assertEqual(Counter(column), Counter("0bcd"))
        pairs = Counter(pair for order in ORDERS for pair in zip(order, order[1:]))
        self.assertEqual(pairs, Counter(permutations("0bcd", 2)))

    def test_matched_neighbors(self):
        cells = list(cases())
        self.assertEqual(len(cells), 120)
        for a, b in zip(cells[::2], cells[1::2], strict=True):
            self.assertEqual(a[1:5], b[1:5])
            self.assertEqual(a[0][:-1], b[0][:-1])
            self.assertEqual({a[0][-1], b[0][-1]}, {"f", "a"})
        with self.assertRaises(ValueError):
            stats([])
