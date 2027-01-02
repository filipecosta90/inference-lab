from itertools import permutations
import unittest

from scripts import admission as a


class AdmissionTests(unittest.TestCase):
    def test_orders_and_control_pairs(self):
        for selected, arms in [(None, "EHBG"), ("H", "ECHI"), ("B", "ECBJ"), ("G", "ECGA")]:
            trials = list(a.design(selected))
            self.assertEqual(len(trials), 48)
            for i in range(0, 48, 2):
                left, right = trials[i:i+2]
                self.assertEqual(left[0], right[0])
                self.assertEqual(left[-1], right[-1])
                if selected:
                    self.assertEqual({left[2], right[2]}, {200, 1000})
                    self.assertEqual(left[1], right[1])
                else:
                    self.assertEqual(set(left[-1]), set(a.CASES))
                    self.assertEqual(len(left[-1]), 20)
            for order in permutations(arms):
                self.assertEqual(sum(r[1] == "".join(order) for r in trials), 2 if selected else 1)

    def test_writer_percentile_and_fifo(self):
        row = dict(period=200)
        values = [10, 64000, 110000000, [[0, 900]] * 128 + [[0, t] for t in range(1, 385)]]
        self.assertEqual(a.metrics(row, values), dict(ns=200, writer_us=0.365))
        values[-1][0] = [0, 300000]
        with self.assertRaises(ValueError):
            a.metrics(row, values)

    def test_distribution_and_rejection(self):
        d = a.distribution([i / 10 for i in range(1, 25)])
        self.assertEqual(d["bounds"], [0.2, 2.3])
        self.assertEqual(d["wins"], 9)
        with self.assertRaises(ValueError):
            a.analyze([])
        with self.assertRaises(ValueError):
            a.metrics(dict(period=0, case="balanced"), [1] * 95)
