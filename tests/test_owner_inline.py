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

    def test_paired_replay_and_dispatch_controls(self):
        from statistics import median
        from scripts.blk015 import ROOT
        from scripts.owner_inline import verify_run as inline
        from scripts.owner_pushed import SELECTED, verify_run as pushed

        runs = ROOT / "experiments/BLK-015/runs"
        first = inline(runs / "m6-31")
        second = pushed(runs / "m6-32")
        self.assertEqual(len(first), 39)
        self.assertEqual(set(second), SELECTED)
        for name, group in second.items():
            prior = first[name]["trials"]
            self.assertEqual(len(prior), 12)
            for a, b in zip(prior, group["trials"], strict=True):
                self.assertEqual(a["seed"], b["seed"])
                self.assertEqual(a["order"].replace("I", "P"), b["order"])
        for summary, code in ((first, "I"), (second, "P")):
            group = summary["01-512"]
            ratios = sorted(t[code]["sustained"]["reads_per_s"] / t["F"]["sustained"]["reads_per_s"]
                            for t in group["trials"])
            comparison = group["sustained"]["reads_per_s"]["F" + code]
            self.assertEqual(comparison["ratio"], median(ratios))
            self.assertEqual(comparison["bounds"], [ratios[1], ratios[10]])
