"""Driver checks use synthetic durations. No measurements or service access."""

import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import blk015


def fixture(case, arm):
    capacity = blk015.CASES[case]
    removals = (1000 - capacity) // 2
    row = dict(case=case, arm=arm, mutations=1000, victims=list(range(removals)),
               survivors=list(range(removals, removals + capacity)))
    if arm == "check":
        row["peak_logical_bytes"] = 16 * 1024**3
    else:
        row["elapsed_ns"] = 100
    return row


class TraceDriver(unittest.TestCase):
    def setUp(self):
        quiet = patch("builtins.print")
        quiet.start()
        self.addCleanup(quiet.stop)

    def test_check_runs_only_untimed_arms(self):
        calls = []

        def worker(case, arm):
            calls.append((case, arm))
            return fixture(case, arm)

        with TemporaryDirectory() as work:
            blk015.run_series(worker, Path(work), blk015.CASES, "check")
            self.assertEqual(calls, [(case, "check") for case in blk015.CASES])
            self.assertFalse((Path(work) / "timings.json").exists())

    def test_mismatch_fails_before_reporting_a_speedup(self):
        def worker(case, arm):
            row = fixture(case, arm)
            if arm == "candidate":
                row["victims"][:2] = [1, 0]
            return row

        with TemporaryDirectory() as work:
            with self.assertRaisesRegex(ValueError, "disagreement"):
                blk015.run_series(worker, Path(work), ["nested8"], "paired")
            self.assertFalse((Path(work) / "timings.json").exists())
            self.assertTrue(list(Path(work).glob("*candidate.json")))

    def test_incomplete_or_impossible_traces_fail(self):
        for edit in ["backwards", "duplicate", "over_cap", "timed"]:
            row = fixture("nested64", "check")
            if edit == "backwards":
                row["victims"][0], row["victims"][70] = 70, 0
            elif edit == "duplicate":
                row["survivors"][1] = row["survivors"][0]
            elif edit == "over_cap":
                row["peak_logical_bytes"] += 1
            else:
                row["elapsed_ns"] = 100
            with self.assertRaises(ValueError):
                blk015.verify(row, "nested64", "check")

    def test_pairing_and_order_statistics(self):
        with TemporaryDirectory() as work:
            out = Path(work)
            blk015.run_series(fixture, out, ["nested64"], "paired")
            orders = json.loads((out / "schedule.json").read_text())
            self.assertEqual(orders.count(["baseline", "candidate"]), 5)
            self.assertEqual(orders.count(["candidate", "baseline"]), 5)
            self.assertEqual(len(json.loads((out / "timings.json").read_text())["nested64"]["pairs_ns"]), 10)
        pairs = [dict(baseline=n, candidate=100) for n in range(101, 111)]
        self.assertEqual(blk015.summary(pairs)["interval"], [1.02, 1.09])
        with self.assertRaises(ValueError):
            blk015.summary(pairs[:-1])

    @patch("scripts.blk015.subprocess.check_output")
    def test_unavailable_or_development_memory_blocks_timing(self, call):
        call.side_effect = subprocess.CalledProcessError(1, ["search"])
        with self.assertRaises(subprocess.CalledProcessError):
            blk015.history()
        call.side_effect = None
        call.return_value = json.dumps(dict(provider="sqlite", records=[], query=blk015.QUERIES[0],
                                            scope={"owner": "inference-lab", "namespace": "research"}))
        with self.assertRaises(ValueError):
            blk015.history()


class ReplayEvidence(unittest.TestCase):
    def test_confirmed_measurements_and_artifacts(self):
        from scripts.verify_blk015 import verify_run
        result = verify_run(blk015.ROOT / "experiments/BLK-015/runs/m6-01")
        self.assertEqual(len(result), 5)
        self.assertEqual(sum(r["evictions"] for r in result.values()), 2384)
        self.assertEqual(round(result["nested64"]["median_ratio"], 3), 8.042)

    def test_modified_worker_output_fails_integrity_check(self):
        from scripts.verify_blk015 import check_run, read_archive
        raw = read_archive(blk015.ROOT / "experiments/BLK-015/runs/m6-01/paired.json.gz")
        raw["nested64-00-baseline.json"] += " "
        with self.assertRaisesRegex(ValueError, "raw checksum"):
            check_run(raw)
