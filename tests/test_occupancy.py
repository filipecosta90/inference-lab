import json
import unittest

from scripts import occupancy as trial


class RingOccupancy(unittest.TestCase):
    folder = trial.ROOT / "experiments/BLK-015/runs/m6-09"

    def test_registered_comparison(self):
        result = trial.verify_run(self.folder)
        for stage, names in trial.STAGES.items():
            self.assertEqual(set(result[stage]), set(names))
            self.assertTrue(all(row["passed"] for row in result[stage].values()))
        rows = result["paired"]
        self.assertEqual(rows["replay-23"]["decision"], [0, 32544, False, True])
        self.assertEqual(rows["mixed-64"]["slots"], 45)
        self.assertEqual(rows["turnover-40"]["evictions"], 17)
        self.assertEqual(rows["sparse-64"]["slots"], 64)
        for name, pos in (("branches", 0), ("middle", 12), ("tail", 20)):
            row = rows[name + "-23"]
            self.assertEqual(row["decision"], [pos, 32640, True, False])
            self.assertEqual(row["used"], rows[trial.PRIMARY]["used"])

    def test_reject_inconsistent_states(self):
        checks = json.loads((self.folder / "checks.json").read_text())
        ref = checks["turnover-40"]
        for bad in (dict(ref, peak=trial.LIMIT + 1), dict(ref, victims=ref["victims"][::-1]),
                    dict(ref, decision=[0, 32640, True, True])):
            with self.assertRaises(ValueError):
                trial.check_state(bad, "turnover-40")

    def test_reject_changed_order_even_if_rehashed(self):
        raw = trial.read_archive(self.folder / "raw.json.gz")
        key = "noise-tenant-64-0.json"
        row = json.loads(raw[key])
        row["order"] = "ab"
        raw[key] = json.dumps(row)
        with self.assertRaisesRegex(ValueError, "checksum"):
            trial.analyze(raw)
        hashes = json.loads(raw["checksums.json"])
        hashes[key] = trial.sha(raw[key].encode())
        raw["checksums.json"] = json.dumps(hashes)
        with self.assertRaisesRegex(ValueError, "state or order"):
            trial.analyze(raw)
