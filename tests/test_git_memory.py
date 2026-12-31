import hashlib
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from scripts.git_memory import GitMemory
from scripts.memory_contract import MemoryError, Scope


class ProjectHistory(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.email=fixture@example.invalid", "-c", "user.name=fixture",
             "-c", "commit.gpgsign=false", *args], cwd=self.root, text=True
        ).strip()

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "--quiet")
        (self.root / "fixture").write_bytes(b"trace")
        self.git("add", "fixture")
        self.git("commit", "-m", "evidence")
        rev = self.git("rev-parse", "HEAD")
        self.scope = Scope("lab", "cpu")
        self.writer = GitMemory(self.scope, "writer", self.root)
        self.reader = GitMemory(self.scope, "reader", self.root)
        self.item = dict(id="trace", text="prefix trace", experiment_id="BLK-015",
                         git_commit=rev, git_url=f"https://git.example/commit/{rev}",
                         artifacts=[dict(uri="git:/fixture", sha256=hashlib.sha256(b"trace").hexdigest())])

    def test_only_committed_records_visible_across_agents(self):
        self.writer.record(self.item)
        with self.assertRaises(MemoryError):
            self.reader.search("trace")
        self.git("add", "history")
        self.git("commit", "-m", "memory")
        (self.root / "fixture").write_bytes(b"edited")
        envelope = self.reader.search("BLK-015")
        self.assertEqual(envelope["records"][0]["author"], "writer")
        self.assertEqual(envelope["history_commit"], self.git("rev-parse", "HEAD"))
        self.assertEqual(self.reader.search("unrelated")["records"], [])
        with self.assertRaises(MemoryError):
            GitMemory(Scope("lab", "other"), "reader", self.root).search("trace")
        with self.assertRaises(MemoryError):
            self.reader.record(self.item)

    def test_rejects_bad_artifacts_and_paths(self):
        for bad in (dict(id="../test"), dict(artifacts=[dict(uri="git:/fixture", sha256="0"*64)]),
                    dict(artifacts=[dict(uri="git:/missing", sha256="0"*64)])):
            with self.assertRaises(MemoryError):
                self.reader.record(self.item | bad)
