import json
import unittest

from scripts import lookup


class LookupEvidence(unittest.TestCase):
    folder = lookup.ROOT / "experiments/BLK-015/runs/m6-06"

    def test_paired_data_and_tuning_history(self):
        results = lookup.verify_run(self.folder)
        self.assertEqual(len(results), 22)
        self.assertEqual(results["restore-hit"]["decision"], [63, 32766, False, False])
        self.assertEqual(results["restore-lengths"]["decision"], [0, 32767, True, False])
        self.assertTrue(results["restore-offsets"]["decision"][3])
        self.assertEqual(results["save-headhit"]["decision"], [0, 0, True, False])

    def test_reject_incomplete_or_wrong_decisions(self):
        raw = lookup.read_archive(self.folder / "paired.json.gz")
        row = json.loads(raw["restore-offsets-0-candidate.json"])
        oracle = json.loads(raw["restore-offsets-check.json"])
        for bad in (dict(row, samples_ns=row["samples_ns"][:-1]),
                    dict(row, decision=row["decision"][:3] + [False]),
                    dict(row, batch=2)):
            with self.assertRaises(ValueError):
                lookup.check(bad, "restore-offsets", "candidate", oracle)

    def test_synthetic_order_change_rejected(self):
        raw = lookup.read_archive(self.folder / "paired.json.gz")
        raw["schedule.json"] = json.dumps([list(lookup.ARMS)]*10)
        hashes = json.loads(raw["checksums.json"])
        hashes["schedule.json"] = lookup.sha(raw["schedule.json"].encode())
        raw["checksums.json"] = json.dumps(hashes)
        with self.assertRaisesRegex(ValueError, "wrong order"):
            lookup.analyze(raw)
