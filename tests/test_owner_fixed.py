from collections import Counter, defaultdict
from itertools import permutations
import unittest

from scripts.outside_owners import cases as controls
from scripts.owner_fixed import analyze, cases
from scripts.owner_occupancy import cases as sweep


class FixedComparisons(unittest.TestCase):
    def test_matched_sweep_and_controls(self):
        prior = list(sweep()) + [r for r in controls("LZS") if r[0] not in ("sparse", "short-1")]
        groups = defaultdict(Counter)
        for old, new in zip(prior, cases(), strict=True):
            self.assertEqual(old[:3], new[:3])
            self.assertEqual(old[4:], new[4:])
            self.assertEqual(old[3].translate(str.maketrans("ZS", "SF")), new[3])
            groups[new[0]][new[3]] += 1
        self.assertEqual(len(groups), 36)
        for counts in groups.values():
            self.assertEqual(counts, {"".join(p): 2 for p in permutations("LSF")})

    def test_rejects_prior_arm(self):
        name, load, seed, order, work, _ = next(cases())
        with self.assertRaisesRegex(ValueError, "wrong workload"):
            analyze([dict(shape=name, load=load, seed=seed, order=order, inputs=work,
                          runs=[dict(arm=c) for c in order.replace("F", "Z")])])

    def test_paired_results(self):
        from statistics import median
        from scripts.owner_fixed import ROOT, verify_run

        summary = verify_run(ROOT / "experiments/BLK-015/runs/m6-30")
        self.assertEqual(len(summary), 36)
        for name, metric, pair, numerator, denominator in (
            ("01-512", "reads_per_s", "SF", "F", "S"),
            ("01-mix", "reads_per_s", "LF", "F", "L"),
            ("long-read", "response_p95_us", "LF", "L", "F"),
        ):
            group = summary[name]
            ratios = sorted(
                t[numerator]["sustained"][metric] / t[denominator]["sustained"][metric]
                for t in group["trials"]
            )
            observed = group["sustained"][metric][pair]
            self.assertEqual(observed["ratio"], median(ratios))
            self.assertEqual(observed["bounds"], [ratios[1], ratios[10]])
