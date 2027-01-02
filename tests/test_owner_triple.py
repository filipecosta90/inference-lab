from collections import Counter, defaultdict
from itertools import permutations
import unittest

from scripts.owner_triple import cases
from scripts.owner_deferred import cases as previous


class ThirdScalar(unittest.TestCase):
    def test_orders_depths_and_prior_conditions(self):
        rows = list(cases())
        self.assertEqual(len(rows), 576)
        for old, new in zip(previous(), rows[:480], strict=True):
            self.assertEqual(old[:3], new[:3])
            self.assertEqual(old[4:], new[4:])
            self.assertEqual(old[3].translate(str.maketrans("FD", "DT")), new[3])
        groups = defaultdict(Counter)
        for name, load, seed, order, work, args in rows:
            groups[name][order] += 1
            if name.startswith(("edge-", "probe-")):
                length, depth, *rest = map(int, name.split("-")[1:])
                slots, readers = rest or [1, 1]
                self.assertEqual(work["config"], [slots, 1024, length, 128, 0])
                self.assertEqual(work["patterns"], [str(depth // 64 - 1) * 100] * readers)
                self.assertLess(depth, length)
                self.assertEqual(load, 0)
                self.assertEqual(list(map(int, args[0].split(","))), work["config"])
            else:
                self.assertGreater(work["config"][2], 257)
        self.assertEqual(len(groups), 48)
        for counts in groups.values():
            self.assertEqual(counts, {"".join(p): 2 for p in permutations("LDT")})

    def test_paired_replay(self):
        from statistics import median
        from scripts.owner_triple import ROOT, verify_run

        summary = verify_run(ROOT / "experiments/BLK-015/runs/m6-34")
        self.assertEqual(len(summary), 48)
        for name, metric, pair, numerator, denominator in (
            ("01-64", "reads_per_s", "DT", "T", "D"),
            ("01-512", "reads_per_s", "DT", "T", "D"),
            ("edge-193-128", "reads_per_s", "LT", "T", "L"),
            ("long-read", "response_p95_us", "LT", "L", "T"),
        ):
            group = summary[name]
            ratios = sorted(
                t[numerator]["sustained"][metric] / t[denominator]["sustained"][metric]
                for t in group["trials"]
            )
            observed = group["sustained"][metric][pair]
            self.assertEqual(observed["ratio"], median(ratios))
            self.assertEqual(observed["bounds"], [ratios[1], ratios[10]])
