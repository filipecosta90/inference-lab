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
