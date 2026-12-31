import json
from itertools import permutations
import unittest

from scripts import turnover


class TurnoverTests(unittest.TestCase):
    folder = turnover.ROOT / "experiments/BLK-015/runs/m6-02"

    def test_six_orders_balanced(self):
        self.assertCountEqual([tuple(p) for p in turnover.schedule()], permutations(turnover.ARMS))

    def test_archived_turnover(self):
        stats = turnover.verify_run(self.folder)
        self.assertEqual(len(stats), 8)
        self.assertLess(stats["nested-4"]["ratio"]["eager"], 1)
        self.assertGreater(stats["nested-16"]["ratio"]["eager"], 1)

    def test_short_batch_and_wrong_survivor_order_rejected(self):
        raw = turnover.read_archive(self.folder / "raw.json.gz")
        ref = json.loads(raw["nested-0-check.json"])
        row = json.loads(raw["nested-0-0-scan.json"])
        for corrupt in (dict(row, survivors=row["survivors"][::-1]),
                        dict(row, samples_ns=row["samples_ns"][:-1])):
            with self.assertRaises(ValueError):
                turnover.verify(corrupt, "nested-0", "scan", ref)

    def test_missing_receipt_even_with_rewritten_checksums(self):
        raw = turnover.read_archive(self.folder / "raw.json.gz")
        removed = "branches-16-5-eager.json"
        del raw[removed]
        hashes = json.loads(raw["checksums.json"])
        del hashes[removed]
        raw["checksums.json"] = json.dumps(hashes)
        with self.assertRaises(KeyError):
            turnover.analyze(raw)

    def test_equal_length_regression_is_preserved(self):
        results = turnover.verify_run(self.folder.parent / "m6-04")
        self.assertEqual(set(results), set(turnover.LENGTH_CASES))
        late = results["equal-64"]["median_us"]
        self.assertGreater(late["shared"], late["scan"])
        self.assertLess(late["guarded"], late["shared"])
