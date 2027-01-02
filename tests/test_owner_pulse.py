from collections import Counter, defaultdict
from itertools import permutations
import unittest

from scripts.owner_pulse import SHAPES, cases


class OwnerPulse(unittest.TestCase):
    def test_orders_and_rate(self):
        groups = defaultdict(Counter)
        pairs = defaultdict(list)
        for name, load, seed, order, work, args in cases():
            pace, shape = name.split("-", 1)
            readers, *config, depth = SHAPES[shape]
            self.assertEqual(len(work["patterns"]), readers)
            if depth is not None:
                self.assertEqual(work["patterns"], [str(depth) * 100] * readers)
            self.assertEqual(list(map(int, args[0].split(","))), config)
            self.assertEqual(sum(work["gaps_us"]), 512000)
            self.assertEqual(len(work["gaps_us"]), 512)
            self.assertEqual(max(work["gaps_us"]), 1000 if pace == "steady" else 7930)
            groups[name][order] += 1
            pairs[shape, seed].append((order, work["patterns"], work["config"]))
        self.assertEqual(len(groups), 28)
        for counts in groups.values():
            self.assertEqual(counts, {"".join(p): 1 for p in permutations("ELTA")})
        for first, second in pairs.values():
            self.assertEqual(first, second)
