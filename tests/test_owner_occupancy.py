from collections import Counter, defaultdict
from itertools import permutations
import unittest

from scripts.outside_owners import cases as prior_cases
from scripts.owner_occupancy import analyze, cases


class OwnerOccupancy(unittest.TestCase):
    def test_crossed_design(self):
        old = {(name, seed): work for name, _, seed, _, work, _ in prior_cases("LZS")}
        orders = defaultdict(Counter)
        blocks = defaultdict(dict)
        for name, load, seed, order, work, args in cases():
            self.assertEqual(load, 0)
            slots, kind = name.split("-")
            self.assertEqual(work["config"], [int(slots), 1024, 513, 128, 0])
            self.assertEqual(list(map(int, args[0].split(","))), work["config"])
            if name in ("01-mix", "64-mix"):
                self.assertEqual(work, old["sparse" if slots == "01" else "short-1", seed])
            pattern, = work["patterns"]
            self.assertEqual(len(pattern), 100)
            self.assertEqual(pattern.count("0"), {"64": 100, "512": 0}.get(kind, 20))
            self.assertNotIn(name, blocks[seed])
            blocks[seed][name] = order, pattern
            orders[name][order] += 1
        self.assertEqual(len(orders), 25)
        self.assertEqual(len(blocks), 12)
        for counts in orders.values():
            self.assertEqual(counts, {"".join(o): 2 for o in permutations("LZS")})
        for block in blocks.values():
            self.assertEqual(len({o for o, p in block.values()}), 1)
            for slots in ("01", "64"):
                mixed, two, grouped = (block[slots + k][1] for k in ("-mix", "-two", "-group"))
                self.assertEqual(two, "".join("0" if c == "0" else "1" for c in mixed))
                self.assertEqual(grouped, "".join(sorted(two)))

    def test_rejects_mislabeled_depth(self):
        name, load, seed, order, work, _ = next(cases())
        with self.assertRaisesRegex(ValueError, "wrong workload"):
            analyze([dict(shape=name, load=load, seed=seed, order=order,
                          inputs=dict(work, patterns=["4" * 100]), runs=[])])

    def test_seed_paired_contrasts(self):
        # The 20/80 prediction must use elapsed times, with the subtraction
        # inside each seed. Use different slopes for the baseline and candidate.
        from scripts.owner_occupancy import SLOTS, contrasts

        groups = {}
        for slots in SLOTS:
            for kind in ("64", "512", "mix", "two", "group"):
                trials = []
                for i in range(12):
                    delta = {"64": -4, "512": 16, "mix": 17, "two": 16, "group": 12}[kind]
                    times = {"L": 100 + i, "Z": 105 + i, "S": 100 + delta + slots + 2 * i}
                    trials.append(dict(seed=i, **{
                        arm: {"sustained": {"reads_per_s": 1e9 / ns}}
                        for arm, ns in times.items()
                    }))
                groups[f"{slots:02}-{kind}"] = {"trials": trials}
        gaps = contrasts(groups)
        for key, expected in (("predicted", 18.5), ("residual", 5), ("switching", 4),
                              ("labels", 1), ("depth", 20)):
            self.assertAlmostEqual(gaps[1][key][0], expected)
        self.assertAlmostEqual(gaps[1]["mixed"][1], 19)
        self.assertAlmostEqual(gaps[1]["mixed"][2], 28)
        self.assertAlmostEqual(gaps["dense_minus_sparse"]["mix"][0], 63)
        self.assertAlmostEqual(contrasts(groups, "Z")[1]["mixed"][0], 18.5)
