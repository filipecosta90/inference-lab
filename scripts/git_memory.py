"""Explicit offline project history. Search committed evidence in the local lab clone."""

import hashlib
import json
from pathlib import Path
import re
import subprocess

from scripts.memory_contract import MemoryError, normalize_record, search_request, search_result


class GitMemory:
    def __init__(self, scope, agent, root=None):
        self.scope, self.agent = scope, agent
        self.root = root or Path(__file__).resolve().parents[1]
        if not all(re.fullmatch(r"[a-zA-Z0-9_-]+", s) for s in (scope.owner, scope.namespace)):
            raise MemoryError("Use simple project scope names with Git history")
        self.directory = Path("history", scope.owner, scope.namespace)

    def git(self, *args):
        try:
            return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=self.root,
                                           stderr=subprocess.DEVNULL)
        except (OSError, subprocess.CalledProcessError):
            raise MemoryError("Cannot load committed project history") from None

    def checked(self, record):
        item = normalize_record(record, self.agent)
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", item["id"]):
            raise MemoryError("Invalid history record name")
        for artifact in item["artifacts"]:
            uri = artifact["uri"]
            if not uri.startswith("git:/") or ".." in Path(uri).parts:
                raise MemoryError("Git history needs repository-relative git:/ artifacts")
            raw = self.git("cat-file", "blob", item["git_commit"] + ":" + uri[5:])
            if hashlib.sha256(raw).hexdigest() != artifact["sha256"]:
                raise MemoryError("Evidence checksum mismatch")
        return item

    def record(self, record):
        item = self.checked(record)
        path = self.root / self.directory / (item["id"] + ".json")
        if self.git("ls-tree", "HEAD", "--", str(path.relative_to(self.root))):
            raise MemoryError("Record already committed")
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with path.open("x") as f:
                json.dump(item, f, indent=2, allow_nan=False)
                f.write("\n")
        except FileExistsError:
            raise MemoryError("Record already exists") from None
        return item

    def search(self, query, limit=10):
        search_request(query, limit)
        terms = set(re.findall(r"[\w-]+", query.casefold()))
        if not terms:
            raise MemoryError("Lexical search needs at least one word")
        head = self.git("rev-parse", "HEAD").decode().strip()
        paths = self.git("ls-tree", "-r", "--name-only", "-z", head, "--",
                         str(self.directory)).decode().split("\0")
        rows = []
        count = 0
        for path in filter(None, paths):
            raw = self.git("cat-file", "blob", head + ":" + path)
            item = self.checked(json.loads(raw))
            if Path(path) != self.directory / (item["id"] + ".json"):
                raise MemoryError("History record path mismatch")
            count += 1
            text = (item["experiment_id"] + " " + item["text"]).casefold()
            score = sum(t in text for t in terms)
            if score:
                rows.append((score, item["id"], item))
        if not count:
            raise MemoryError("No committed project history in this scope")
        rows.sort(key=lambda hit: (-hit[0], hit[1]))
        return dict(search_result("git", self.scope, query, limit,
                                  [r[2] for r in rows[:limit]], "lexical"),
                    history_commit=head, records_scanned=count)
