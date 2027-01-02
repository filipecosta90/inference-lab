from itertools import permutations
import unittest

from scripts import single_pass as study


class SinglePassTests(unittest.TestCase):
    def test_orders_and_control_pairs(self):
        plan = list(study.design())
        self.assertEqual(len(plan), 48)
        for chars in ("ECST", "EXSA"):
            expected = {"".join(p) for p in permutations(chars)}
            self.assertTrue(expected <= {order for _, order, _ in plan})
        for i in range(0, 48, 2):
            seed, order, cases = plan[i]
            self.assertEqual(set(cases), set(study.CASES))
            self.assertEqual(plan[i+1], (seed, order.translate(str.maketrans("CXTA", "XCAT")), cases))

    def test_no_ratio_for_unstable_or_zero_denominator(self):
        t = dict(E=30, C=20, S=20, T=16)
        self.assertEqual(study.penalties([t]*24)["fraction"]["median"], 0.4)
        self.assertIsNone(study.penalties([t]*23 + [dict(t, E=20)])["fraction"])
        self.assertIsNone(study.penalties([t]*22 + [dict(t, E=19)]*2)["fraction"])

    def test_roomy_long_must_be_resident(self):
        cold = [0, 6132, 0, 20, 10240]
        resident = [10220, 6132, 0, 0, 34816]
        row = dict(case="roomy-long", capacity=65792, reset=[cold]*24,
                   warm=[cold]*8 + [resident]*16, runs="ECST")
        study.warm.check_context(row, study.CASES)
        row["warm"][-1] = cold
        with self.assertRaises(ValueError):
            study.warm.check_context(row, study.CASES)

    def test_truncated_data_fails(self):
        with self.assertRaises(ValueError):
            study.analyze([])
