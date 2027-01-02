from itertools import permutations
import unittest

from scripts import warm_admission as warm


class WarmAdmissionTests(unittest.TestCase):
    def test_paired_orders(self):
        for scheduled in (True, False):
            plan = list(warm.design(scheduled))
            self.assertEqual(len(plan), 48)
            for i in range(0, 48, 2):
                left, right = plan[i:i+2]
                self.assertEqual((left[0], left[-1]), (right[0], right[-1]))
                if scheduled:
                    self.assertEqual(left[1], right[1])
                    self.assertEqual({left[2], right[2]}, {200, 1000})
                else:
                    self.assertEqual(len(left[-1]), 10)
                    self.assertEqual(set(left[-1]), set(warm.CASES))
            for order in permutations("EGXA"):
                self.assertEqual(sum(r[1] == "".join(order) for r in plan), 2 if scheduled else 1)

    def test_warm_state_is_required(self):
        cold = [0, 48, 0, 20, 80]
        row = dict(case="half", capacity=224, reset=[cold]*96,
                   warm=[cold]+[[48, 48, 32, 8, 144]]*95, runs="EGCD")
        warm.check_context(row)
        for bad in (cold, [48, 48, 0, 8, 144], [48, 48, 32, 8, 225]):
            row["warm"][-1] = bad
            with self.assertRaises(ValueError):
                warm.check_context(row)

    def test_warmup_and_per_batch_sum(self):
        samples = [[9999, 9]] * 16 + [[32, 96]] * 40 + [[96, 32]] * 40
        row = dict(case="half", period=0)
        self.assertEqual(warm.measure(row, samples), dict(ns=2, release_ns=2, cycle_ns=4))
        with self.assertRaises(ValueError):
            warm.measure(row, samples[1:])

    def test_scheduled_counters_include_every_wrap(self):
        for case, pages in (("half", 4), ("three", 12)):
            row = dict(case=case, period=200)
            batches = 161
            good = [batches, 800000, 110000000, [[0, 100]] * 512, 20000,
                    batches * 24 * pages, batches * 8]
            warm.measure(row, good)
            for column in (5, 6):
                bad = good.copy()
                bad[column] -= 1
                with self.assertRaisesRegex(ValueError, "concurrent samples"):
                    warm.measure(row, bad)

    def test_missing_trials_fail_closed(self):
        with self.assertRaises(ValueError):
            warm.analyze({"fixed": [], "scheduled": []})
