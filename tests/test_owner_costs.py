from collections import Counter, defaultdict
from itertools import permutations
import unittest

from scripts.owner_costs import ARMS, SHAPES, cases, effects, measures, stats


class OwnerCosts(unittest.TestCase):
    def test_positions_and_neighbors(self):
        groups = defaultdict(list)
        for shape, _, _, order, _, _ in cases():
            groups[shape].append(order)
        self.assertEqual(set(groups), set(SHAPES))
        for orders in groups.values():
            for column in zip(*orders, strict=True):
                self.assertEqual(Counter(column), Counter(ARMS))
            pairs = Counter(pair for order in orders for pair in zip(order, order[1:]))
            self.assertEqual(pairs, Counter(permutations(ARMS, 2)))

    def test_effects(self):
        v = [100 + (0, 12, 8)[i//4] + (i & 1)*7 + (i & 2)*5 for i in range(12)]
        d = effects(v + [101, 125])
        self.assertEqual((d["reacquire"], d["move_hash"], d["split"]), (12, -4, 8))
        self.assertEqual((d["scan"], d["arc"], d["arc_scan_interaction"]), (10, 7, 0))
        self.assertEqual(d["actual_chain_vs_lazy"], 24)
        self.assertEqual(d["all_on_vs_chain"], 0)

    def test_missing_and_unexpected_writes(self):
        with self.assertRaises(ValueError):
            stats([])
        for active in (False, True):
            with self.assertRaisesRegex(ValueError, "writer samples"):
                measures({}, dict(writes_ns=[[1, 2]]), active)
