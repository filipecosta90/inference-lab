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
