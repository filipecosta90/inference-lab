from itertools import permutations
from statistics import median
import unittest

from scripts.blk015 import ROOT
from scripts.owner_second_block import verify_run


class SecondBlock(unittest.TestCase):
    def test_paired_replay(self):
        results = verify_run(ROOT / "experiments/BLK-015/runs/m6-28")
        self.assertEqual(len(results), 13)
        for group in results.values():
            self.assertCountEqual(
                [trial["order"] for trial in group["trials"]],
                ["".join(order) for order in permutations("LZS")] * 2,
            )
        # Recompute the primary ratios in the prespecified directions.
        for case, metric, pair, numerator, denominator in (
            ("early", "reads_per_s", "ZS", "S", "Z"),
            ("long-read", "response_p95_us", "LS", "L", "S"),
        ):
            group = results[case]
            ratios = sorted(
                t[numerator]["sustained"][metric] / t[denominator]["sustained"][metric]
                for t in group["trials"]
            )
            comparison = group["sustained"][metric][pair]
            self.assertEqual(comparison["ratio"], median(ratios))
            self.assertEqual(comparison["bounds"], [ratios[1], ratios[10]])
