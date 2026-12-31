import json
import unittest

from scripts import lookup


class RestoreSelection(unittest.TestCase):
    runs = lookup.ROOT / "experiments/BLK-015/runs"

    def test_pilots_and_registered_controls(self):
        for run, cases, failed in [
            ("m6-07", lookup.PRUNE_CASES, ["bounds-tenantmiss", "perfect-first"]),
            ("m6-08", lookup.WINNER_CASES, ["winner-early", "winner-first", "winner-tenantmiss"]),
        ]:
            with self.subTest(run=run):
                result = lookup.verify_run(self.runs / run)
                self.assertEqual(set(result), set(cases))
                self.assertEqual(lookup.selection_failures(result),
                                 [(case, "lower endpoint") for case in failed])
                for case, values in result.items():
                    if case.endswith("-tie"):
                        self.assertEqual(values["decision"], [32, 32760, True, False])

    def test_reject_tampering_or_dropped_controls(self):
        raw = lookup.read_archive(self.runs / "m6-08/paired.json.gz")
        name = "winner-first-0-baseline.json"
        raw.pop(name)
        with self.assertRaisesRegex(ValueError, "checksum"):
            lookup.analyze(raw, lookup.WINNER_CASES)
        hashes = json.loads(raw["checksums.json"])
        del hashes[name]
        raw["checksums.json"] = json.dumps(hashes)
        with self.assertRaisesRegex(ValueError, "missing receipt"):
            lookup.analyze(raw, lookup.WINNER_CASES)

    def test_boundaries(self):
        row = dict(interval=[1 / 1.02, 1.1], order_ratio=0.90, drift_ratio=1.10)
        values = {"winner-early": row, "perfect-repeat": dict(row, interval=[1.05, 1.1]),
                  "bounds-branches": dict(row, interval=[1.06, 1.1], order_ratio=1.101)}
        self.assertEqual(lookup.selection_failures(values),
                         [("perfect-repeat", "lower endpoint"), ("bounds-branches", "order_ratio")])
