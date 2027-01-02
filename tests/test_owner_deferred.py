from collections import Counter, defaultdict
from itertools import permutations
import unittest

from scripts.owner_deferred import cases
from scripts.owner_fixed import cases as previous


class DeferredHashes(unittest.TestCase):
    def test_orders_boundaries_and_prior_workloads(self):
        rows = list(cases())
        self.assertEqual(len(rows), 480)
        for old, new in zip(previous(), rows[:432], strict=True):
            self.assertEqual(old[:3], new[:3])
            self.assertGreater(old[4]["config"][2], 193)
            self.assertEqual(old[4:], new[4:])
            self.assertEqual(old[3].translate(str.maketrans("SF", "FD")), new[3])
        groups = defaultdict(Counter)
        edge = {"edge-192-128": (192, "1"), "edge-193-64": (193, "0"),
                "edge-193-128": (193, "1"), "edge-193-192": (193, "2")}
        for name, load, seed, order, work, args in rows:
            groups[name][order] += 1
            if name.startswith("edge-"):
                length, label = edge[name]
                self.assertEqual(work["config"], [1, 1024, length, 128, 0])
                self.assertEqual(work["patterns"], [label * 100])
                self.assertEqual(load, 0)
                self.assertEqual(list(map(int, args[0].split(","))), work["config"])
        self.assertEqual(len(groups), 40)
        self.assertTrue(edge.keys() <= groups.keys())
        for counts in groups.values():
            self.assertEqual(counts, {"".join(p): 2 for p in permutations("LFD")})
