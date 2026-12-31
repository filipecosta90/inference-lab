import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from scripts.validate_manifest import validate

ROOT = Path(__file__).resolve().parents[1]


def plan():
    return json.loads((ROOT / "experiments/HOP-001/plan.json").read_text())


def completed():
    doc = plan()
    doc.update(status="completed", lab_commit="a" * 40, baseline_commit="b" * 40,
               candidate_commit="c" * 40, conclusion="No comparison attempted", next_steps="Repeat")
    doc["hardware"] = dict(gpu="Test fixture GPU", cpu="Test CPU", ram="1 GiB fixture", topology="Fixture")
    doc["software"] = dict(os="Fixture", driver="Fixture", cuda="Fixture", compiler="Fixture", libraries="Fixture")
    doc["memory_search"]["status"] = "completed"
    doc["correctness"].update(status="passed", observed="0 mismatches")
    doc["performance"]["summary"] = "Synthetic test fixture only, not a result"
    doc["cost"].update(gpu_hours=0, actual_total=0, approval_reference="CPU fixture; no resources")
    doc["artifacts"] = [dict(role=role, uri="https://example.invalid/fixture", path=f"{role}.txt",
                             sha256=hashlib.sha256(b"fixture").hexdigest())
                        for role in ("memory_search", "measurements", "correctness", "environment", "billing")]
    return doc


class ManifestTests(unittest.TestCase):
    def test_plan_is_valid(self):
        self.assertEqual(validate(plan()), [])

    def test_blackwell_ids_and_prepared_plan(self):
        for index in range(1, 17):
            doc = plan()
            doc['experiment_id'] = f'BLK-{index:03d}'
            self.assertEqual(validate(doc), [])
        self.assertEqual(validate(json.loads((ROOT / 'experiments/BLK-002/plan.json').read_text())), [])

    def test_unknown_or_malformed_experiment_ids(self):
        for value in ('BLK-000', 'BLK-017', 'BLK-2', 'HOP-011', 'blk-002', None, [], {}):
            doc = plan()
            doc['experiment_id'] = value
            self.assertTrue(validate(doc))

    def test_complete_metadata_is_valid(self):
        self.assertEqual(validate(completed()), [])

    def test_incomplete_plan_cannot_be_reported_complete(self):
        doc = plan()
        doc["status"] = "completed"
        self.assertGreater(len(validate(doc)), 10)

    def test_mutable_revision_rejected(self):
        doc = plan()
        doc["upstream_commit"] = "main"
        self.assertTrue(validate(doc))

    def test_missing_and_malformed_structures(self):
        for doc in (None, [], {}, {**plan(), "artifacts": [None]}, {**completed(), "cost": None},
                    {**completed(), "hardware": []}, {**completed(), "reproduction_commands": "true"}):
            with self.subTest(doc=type(doc)):
                self.assertTrue(validate(doc))

    def test_failed_correctness_prevents_win_claim(self):
        doc = completed()
        doc["correctness"]["status"] = "failed"
        doc["performance"]["outcome"] = "improvement"
        self.assertTrue(validate(doc))

    def test_negative_result_is_publishable(self):
        doc = completed()
        doc["correctness"]["status"] = "failed"
        doc["performance"]["outcome"] = "regression"
        self.assertEqual(validate(doc), [])

    def test_memory_outage_is_not_empty_search(self):
        doc = completed()
        doc["memory_search"]["status"] = "blocked"
        self.assertTrue(validate(doc))

    def test_nonfinite_negative_or_boolean_costs_rejected(self):
        for value in (float("nan"), float("inf"), -1, True, "0"):
            doc = completed()
            doc["cost"]["actual_total"] = value
            with self.subTest(value=value):
                self.assertTrue(validate(doc))

    def test_evidence_roles_required(self):
        doc = completed()
        doc["artifacts"].pop()
        self.assertTrue(validate(doc))

    def test_artifact_contents_and_tampering(self):
        with tempfile.TemporaryDirectory() as directory:
            doc = completed()
            for item in doc["artifacts"]:
                (Path(directory) / item["path"]).write_bytes(b"fixture")
            self.assertEqual(validate(doc, directory), [])
            (Path(directory) / "measurements.txt").write_bytes(b"tampered")
            self.assertTrue(any("checksum mismatch" in x for x in validate(doc, directory)))

    def test_artifact_escape_and_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "root"
            root.mkdir()
            outside = Path(directory) / "outside"
            outside.write_bytes(b"fixture")
            (root / "link").symlink_to(outside)
            for path in ("../outside", "link", str(outside)):
                doc = plan()
                item = copy.deepcopy(completed()["artifacts"][0])
                item["path"] = path
                doc["artifacts"] = [item]
                self.assertTrue(validate(doc, root))

    def test_missing_artifact_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertTrue(validate(completed(), directory))


if __name__ == "__main__":
    unittest.main()
