import gzip
import json
import unittest

from scripts import lazy_owners as study


class LazyLookupEvidence(unittest.TestCase):
    runs = study.ROOT / "experiments/BLK-015/runs"

    def test_query_and_contended_runs(self):
        data = study.verify_run(self.runs / "m6-15")
        self.assertEqual(set(data["queries"]), set(study.CASES))
        for name, result in data["queries"].items():
            low = result["interval"][0]
            if name == "shared":
                self.assertGreater(low, 1.05)
            else:
                self.assertGreaterEqual(low, 1 / 1.02)
        self.assertLess(data["locks"]["deep-1"]["p50_ns"]["median_ratio"], 1)

    def test_replay_all_intervals_and_keep_regressions(self):
        rows = study.verify_run(self.runs / "m6-16")["intervals"]
        self.assertEqual(len(rows), 20)
        for period in ("100", "150"):
            self.assertLess(rows[f"{period}:deep-1"]["p50_ns"]["median_ratio"], 1)
        self.assertGreater(rows["jitter:deep-1"]["p50_ns"]["median_ratio"], 1)

    def test_reject_wrong_decision_and_lost_reader(self):
        data = json.loads(gzip.decompress((self.runs / "m6-15/samples.json.gz").read_bytes()))
        data["queries"]["mixed"][0]["decision"][1] = 64
        with self.assertRaisesRegex(ValueError, "decision"):
            study.stats(data)
        data["locks"]["deep-4"][0]["runs"][0]["reads"].pop()
        with self.assertRaisesRegex(ValueError, "contention"):
            study.lock_stats(data["locks"])

    def test_reject_missing_writer_period(self):
        data = json.loads(gzip.decompress((self.runs / "m6-16/samples.json.gz").read_bytes()))
        data["intervals"]["jitter:deep-1"][0]["runs"][0]["sleeps_ns"].pop()
        with self.assertRaisesRegex(ValueError, "sleep"):
            study.stats(data)
