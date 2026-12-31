import json
import unittest

from scripts import owner_index as owners


class OwnershipEvidence(unittest.TestCase):
    runs = owners.ROOT / "experiments/BLK-015/runs"

    def test_archived_comparisons(self):
        for run, failed in [
            ("m6-12", ["empty", "wide-miss"]),
            ("m6-13", ["empty", "drained", "sparse", "small-miss"]),
            ("m6-14", []),
        ]:
            folder = self.runs / run
            self.assertEqual(owners.verify_run(folder), failed)
            traces = json.loads((folder / "observations.json").read_text())[2:]
            self.assertEqual(sum(r["queries"] for r in traces), 79737)
            self.assertEqual(sum(r["wrong_vectors"][0] for r in traces), 4367)

    def test_reject_bad_rank_and_missing_sample(self):
        raw = json.loads((self.runs / "m6-14/samples.json").read_text())
        row = raw["middle-update"][0]
        row["decision"][2] = 448
        with self.assertRaisesRegex(ValueError, "decision"):
            owners.analyze(raw)
        row["decision"][2] = 0
        row["ns"][1].pop()
        with self.assertRaisesRegex(ValueError, "timing"):
            owners.analyze(raw)
