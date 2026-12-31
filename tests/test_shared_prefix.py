import json
from pathlib import Path
import tempfile
import unittest

from scripts import blk015
from scripts.prefix_patch import generate
from scripts.verify_blk015 import check_run, read_archive, verify_run


class SharedEvidence(unittest.TestCase):
    folder = blk015.ROOT / "experiments/BLK-015/runs/m6-03"

    def test_paired_results_include_each_control(self):
        results = verify_run(self.folder)
        self.assertEqual(len(results), 11)
        self.assertEqual(sum(r["evictions"] for r in results.values()), 5192)
        for row in results.values():
            self.assertEqual(len(row["ratios"]), 10)

    def test_omitted_sample_breaks_replay_even_with_fresh_checksums(self):
        raw = read_archive(self.folder / "paired.json.gz")
        name = "shared-late64-00-candidate.json"
        raw.pop(name)
        hashes = json.loads(raw["checksums.json"])
        del hashes[name]
        raw["checksums.json"] = json.dumps(hashes)
        with self.assertRaises(ValueError):
            check_run(raw, blk015.SHARED_CASES)

    def test_claim_cannot_drop_the_patch_checksum(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for path in self.folder.iterdir():
                if path.name != "manifest.json":
                    (root / path.name).write_bytes(path.read_bytes())
            doc = json.loads((self.folder / "manifest.json").read_text())
            doc["artifacts"] = [a for a in doc["artifacts"] if a["role"] != "candidate"]
            (root / "manifest.json").write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError, "artifact"):
                verify_run(root)

    def test_patcher_rejects_unexpected_extra_function(self):
        original = ("/// Compute the longest strictly shorter\n"
                    "pub fn a() {}\npub fn b() {}\n"
                    "/// Minimal view of one active sequence\n")
        with self.assertRaisesRegex(ValueError, "Unexpected upstream"):
            generate(original, "")

    def test_guarded_results_use_stability_pilot_and_uniform_controls(self):
        folder = self.folder.parent / "m6-05"
        results = verify_run(folder)
        self.assertEqual(len(results), 14)
        self.assertEqual(sum(r["evictions"] for r in results.values()), 6596)
        self.assertEqual(set(results), set(blk015.GUARDED_CASES))
        self.assertEqual(len(blk015.schedule(6)), 6)
        self.assertEqual(blk015.schedule(6).count(blk015.ARMS), 3)

    def test_stability_pilot_cannot_count_as_confirmation(self):
        raw = read_archive(self.folder.parent / "m6-05/stability.json.gz")
        self.assertEqual(check_run(raw, blk015.GUARDED_CASES), {})
        ctx = json.loads(raw["context.json"])
        ctx["mode"] = "paired"
        raw["context.json"] = json.dumps(ctx)
        checks = json.loads(raw["checksums.json"])
        checks["context.json"] = blk015.sha(raw["context.json"].encode())
        raw["checksums.json"] = json.dumps(checks)
        with self.assertRaisesRegex(ValueError, "missing or extra"):
            check_run(raw, blk015.GUARDED_CASES)

    def test_patch_includes_the_regression_test_and_measured_algorithm(self):
        root = blk015.ROOT / "benchmarks/cpu/src/eviction"
        tests = (root / "policy_tests.rs").read_text()
        function = (root / "common.rs").read_text()
        patch = (self.folder.parent / "m6-05/prefix-policy.patch").read_text()
        self.assertIn("shorter_ancestors_match_reference_at_block", patch)
        self.assertIn("varied_length_ancestors", patch)
        original = ("/// Compute the longest strictly shorter\n"
                    "pub fn a() {}\n"
                    "/// Minimal view of one active sequence\n"
                    "    #[test]\n    fn compute_shorter_ancestors_isolates_salts() {}\n")
        _, output = generate(original, function, tests)
        self.assertTrue(output.startswith(function))
        self.assertEqual(output.count("fn shorter_ancestors_match_reference_at_block"), 1)
