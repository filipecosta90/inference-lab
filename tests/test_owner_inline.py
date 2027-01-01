from collections import Counter, defaultdict
from itertools import permutations
import unittest
from unittest.mock import patch

from scripts.owner_fixed import cases as previous
from scripts.owner_inline import analyze, cases


class InlineHashes(unittest.TestCase):
    def test_orders_depths_and_prior_conditions(self):
        rows = list(cases())
        groups = defaultdict(Counter)
        self.assertEqual(len(rows), 468)
        for old, new in zip(previous(), rows[:432], strict=True):
            self.assertEqual(old[:3], new[:3])
            self.assertEqual(old[4:], new[4:])
            self.assertEqual(old[3].translate(str.maketrans("SF", "FI")), new[3])
        for name, load, seed, order, work, args in rows:
            groups[name][order] += 1
            if name.startswith("edge-"):
                _, length, depth = name.split("-")
                self.assertEqual(work["config"], [1, 1024, int(length), 128, 0])
                self.assertEqual(work["patterns"], [("1" if depth == "512" else "2") * 100])
                self.assertEqual(load, 0)
                self.assertEqual(list(map(int, args[0].split(","))), work["config"])
            else:
                self.assertEqual((work["config"][2] - 1) % 64, 0)
        self.assertEqual(len(groups), 39)
        for counts in groups.values():
            self.assertEqual(counts, {"".join(p): 2 for p in permutations("LFI")})

    def test_wrong_boundary_length(self):
        name, load, seed, order, work, _ = next(r for r in cases() if r[0] == "edge-576-512")
        work["config"][2] = 577
        reference = next(r for r in cases() if r[0] == name)
        row = dict(shape=name, load=load, seed=seed, order=order, inputs=work,
                   runs=[dict(arm=c) for c in order])
        with patch("scripts.owner_inline.cases", return_value=[reference]):
            with self.assertRaisesRegex(ValueError, "wrong workload"):
                analyze([row])
