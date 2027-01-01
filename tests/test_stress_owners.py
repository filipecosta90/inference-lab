from collections import Counter, defaultdict
from itertools import permutations
import unittest

from scripts.stress_owners import CASES, cases, stats
from scripts.sustained_owners import summarize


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

    def test_summary_without_eager(self):
        trial = {}
        for label, latency in zip("LSG", (10, 5, 20)):
            trial[label] = {phase: dict(response_p95_us=latency)
                            for phase in ("first", "sustained")}
        report = summarize({"miss-4": [trial] * 12}, "LSG", ("LS", "LG"))
        p95 = report["miss-4"]["sustained"]["response_p95_us"]
        self.assertEqual(p95["LS"]["ratio"], 2)
        self.assertEqual(p95["LG"]["ratio"], 0.5)

    def test_reject_incomplete(self):
        with self.assertRaises(ValueError):
            stats([])
