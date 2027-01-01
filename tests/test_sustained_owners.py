from collections import Counter, defaultdict
from itertools import permutations
import unittest

from scripts.sustained_owners import design, phases, WRITES


class SustainedOwners(unittest.TestCase):
    def test_orders(self):
        cases = defaultdict(Counter)
        for shape, load, seed, order in design():
            cases[shape, load][order] += 1
        self.assertEqual(len(cases), 8)
        for counts in cases.values():
            self.assertEqual(counts, {"".join(order): 2 for order in permutations("ELS")})

    def test_continuous_reader_and_backlog(self):
        trace = dict(gaps_us=[100] * WRITES, patterns=["01" * 50])
        writes = [[0, 1000]] * (WRITES * 5)
        writes[WRITES-1] = [0, 130000]
        writes[WRITES] = [30000, 2000]
        counts = [[1, 0, 0, 0, 0, 500], [0, 1, 0, 0, 0, 500]]
        run = dict(writes_ns=writes, reads=[counts])
        self.assertEqual(phases(trace, run)["sustained"]["queued_pct"], 100 / 2048)
        counts[1] = counts[0]
        with self.assertRaisesRegex(ValueError, "sequence"):
            phases(trace, run)
        writes[WRITES] = [0, 2000]
        with self.assertRaisesRegex(ValueError, "FIFO"):
            phases(trace, run)
