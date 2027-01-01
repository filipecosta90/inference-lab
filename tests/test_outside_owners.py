from collections import Counter, defaultdict
from itertools import permutations
import unittest

from scripts.outside_owners import CASES, cases, stats


class OutsideOwners(unittest.TestCase):
    def test_orders_and_depths(self):
        groups = defaultdict(Counter)
        for name, load, seed, order, work, args in cases():
            groups[name][order] += 1
            self.assertEqual(load, 2 if name == "loaded" else 0)
            self.assertEqual(list(map(int, args[0].split(","))), work["config"])
            if name in CASES:
                self.assertEqual((len(work["patterns"]), *work["config"]), CASES[name])
            if name in ("early", "deep"):
                self.assertEqual(work["patterns"], [("0" if name == "early" else "4") * 100] * 4)
        self.assertEqual(len(groups), 13)
        for orders in groups.values():
            self.assertEqual(orders, {"".join(o): 2 for o in permutations("LTB")})

    def test_wrong_order_and_missing_pairs(self):
        with self.assertRaises(ValueError):
            stats([])
        name, load, seed, order, work, _ = next(cases())
        with self.assertRaisesRegex(ValueError, "wrong workload"):
            stats([dict(shape=name, load=load, seed=seed, order=order, inputs=work,
                        runs=[dict(arm=c) for c in order[::-1]])])

    def test_chain_conditions_match(self):
        for prior, guided in zip(cases(), cases("LCH"), strict=True):
            self.assertEqual(prior[:3], guided[:3])
            self.assertEqual(prior[4:], guided[4:])
            self.assertEqual(prior[3].translate(str.maketrans("TB", "CH")), guided[3])
