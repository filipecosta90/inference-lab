from collections import Counter, defaultdict
from itertools import permutations
import unittest

from scripts.stress_owners import CASES, cases, stats


class StressOwners(unittest.TestCase):
    def test_orders_and_config(self):
        counts = defaultdict(Counter)
        for name, load, seed, order, work, args in cases():
            self.assertEqual(load, 0)
            self.assertEqual((len(work["patterns"]), *work["config"]), CASES[name])
            self.assertEqual(list(map(int, args[0].split(","))), work["config"])
            counts[name][order] += 1
        self.assertEqual(set(counts), set(CASES))
        for orders in counts.values():
            self.assertEqual(orders, {"".join(o): 2 for o in permutations("LSG")})

    def test_reject_incomplete(self):
        with self.assertRaises(ValueError):
            stats([])
