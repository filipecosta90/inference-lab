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
