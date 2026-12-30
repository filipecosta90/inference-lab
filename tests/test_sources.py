import json
from pathlib import Path
import unittest

from scripts.validate_manifest import SHA, SHA256


class SourceTests(unittest.TestCase):
    def test_all_revisions_are_immutable(self):
        root = Path(__file__).resolve().parents[1]
        lock = json.loads((root / "sources.lock.json").read_text())
        for source in (lock["upstream"], lock["model"], *lock["kernel_candidates"].values(),
                       *lock["research_guides"].values()):
            self.assertRegex(source["revision"], "^" + SHA.pattern + "$")
        self.assertRegex(lock["model"]["config_sha256"], "^" + SHA256.pattern + "$")
        plan = json.loads((root / "experiments/HOP-001/plan.json").read_text())
        self.assertEqual(plan["upstream_commit"], lock["upstream"]["revision"])
        self.assertEqual(plan["model_revision"], lock["model"]["revision"])
        self.assertEqual(plan["design"]["guide"]["revision"], lock["research_guides"]["gpu_performance"]["revision"])


if __name__ == "__main__":
    unittest.main()
