import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

from scripts.iris import Client
from scripts.memory_backends import IrisBackend, SQLiteBackend, from_environment
from scripts.memory_contract import MemoryError, Scope, normalize_record


def record():
    return dict(id="HOP-003-unpack", experiment_id="HOP-003", text="Hopper unpack negative result",
                git_commit="a" * 40, git_url="https://gitlab.example/lab/project/-/commit/" + "a" * 40,
                artifacts=[dict(uri="s3://lab/measurements", sha256="b" * 64)])


class FakeIrisTransport:
    """Stateful protocol double, not a claim about a live service."""

    def __init__(self):
        self.rows = {}
        self.fail_search = False
        self.search_payload = None

    def __call__(self, message):
        if "id" not in message:
            return None
        method = message["method"]
        if method == "initialize":
            result = {"protocolVersion": "2025-11-25"}
        elif method == "tools/list":
            result = {"tools": [{"name": "create_long_term_memories"}, {"name": "search_long_term_memory"}]}
        else:
            args = message["params"]["arguments"]
            if message["params"]["name"] == "create_long_term_memories":
                row = args["memories"][0]
                if row["id"] in self.rows:
                    result = {"structuredContent": {"errors": ["duplicate"]}}
                else:
                    self.rows[row["id"]] = json.loads(json.dumps(row))
                    result = {"structuredContent": {"memories": [row]}}
            elif self.fail_search:
                result = {"isError": True}
            else:
                rows = [r for r in self.rows.values() if r["owner_id"] == args["owner_id"]
                        and r["namespace_id"] == args["namespace_id"]
                        and args["text"].casefold() in r["text"].casefold()][:args["limit"]]
                result = {"structuredContent": self.search_payload if self.search_payload is not None else {"memories": rows}}
        return {"jsonrpc": "2.0", "id": message["id"], "result": result}


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "memory.sqlite"
        SQLiteBackend.initialize(self.path)
        self.transport = FakeIrisTransport()

    def backend(self, kind, owner="lab", namespace="research", agent="codex"):
        scope = Scope(owner, namespace)
        if kind == "sqlite":
            return SQLiteBackend(self.path, scope, agent)
        client = Client(dict(owner=owner, namespace=namespace, agent=agent), self.transport)
        client.initialize()
        return IrisBackend(client, scope, agent)

    def test_same_contract_across_backends_and_agents(self):
        for kind in ("sqlite", "iris"):
            with self.subTest(kind=kind):
                written = self.backend(kind).record(record())
                self.assertEqual(written["author"], "codex")
                for agent in ("claude-code", "mistral-vibe", "any-future-runtime"):
                    result = self.backend(kind, agent=agent).search("Hopper")
                    self.assertEqual(result["records"], [written])
                    self.assertEqual(result["schema_version"], 1)
                    self.assertEqual(result["scope"], dict(owner="lab", namespace="research"))
                    self.assertEqual(result["coverage"], "top_k_not_exhaustive")
                    self.assertEqual(result["provider"], kind)

    def test_isolation_and_scope_local_ids(self):
        for kind in ("sqlite", "iris"):
            original = self.backend(kind).record(record())
            for scope in (dict(owner="other"), dict(namespace="other")):
                other = self.backend(kind, **scope)
                self.assertEqual(other.search("Hopper")["records"], [])
                different = {**record(), "text": "Different scoped finding"}
                other.record(different)  # Same logical ID must work in another scope.
                self.assertEqual(self.backend(kind).search("Hopper")["records"], [original])

    def test_duplicates_never_overwrite(self):
        for kind in ("sqlite", "iris"):
            backend = self.backend(kind)
            before = backend.record(record())
            with self.assertRaises(MemoryError):
                backend.record({**record(), "text": "Changed evidence"})
            self.assertEqual(backend.search("Hopper")["records"], [before])

    def test_portable_json_replay_preserves_author_and_extensions(self):
        original = {**record(), "attributes": {"hypothesis": "decode", "tags": ["negative"]}}
        written = self.backend("sqlite").record(original)
        replay = json.loads(json.dumps(written))
        migrated = self.backend("iris", agent="migration-worker").record(replay)
        self.assertEqual(migrated, written)
        result = self.backend("iris", agent="vibe").search("Hopper")
        self.assertEqual(result["records"], [written])
        restored = self.backend("sqlite", namespace="restored", agent="restore").record(result["records"][0])
        self.assertEqual(restored, written)

    def test_retrieval_modes_are_not_equated(self):
        self.assertEqual(self.backend("sqlite").search("Hopper")["retrieval_mode"], "lexical")
        self.assertEqual(self.backend("iris").search("Hopper")["retrieval_mode"], "semantic")

    def test_invalid_queries_rejected_by_both_adapters(self):
        for kind in ("sqlite", "iris"):
            for query, limit in (("", 10), ("Hopper", 0), ("Hopper", True), ("Hopper", 101)):
                with self.subTest(kind=kind, limit=limit), self.assertRaises(MemoryError):
                    self.backend(kind).search(query, limit)

    def test_unknown_provider_and_missing_identity_fail_closed(self):
        env = dict(LAB_MEMORY_OWNER="lab", LAB_MEMORY_NAMESPACE="research", LAB_AGENT_ID="codex")
        for settings in ({**env, "LAB_MEMORY_BACKEND": "unknown"}, {},
                         {**env, "LAB_MEMORY_BACKEND": "sqlite", "LAB_AGENT_ID": ""}):
            with self.assertRaises(MemoryError):
                from_environment(settings)

    def test_provider_outage_never_selects_local_fallback(self):
        env = dict(LAB_MEMORY_OWNER="lab", LAB_MEMORY_NAMESPACE="research", LAB_AGENT_ID="codex",
                   LAB_MEMORY_BACKEND="iris", LAB_MEMORY_SQLITE_PATH=str(self.path),
                   IRIS_AGENT_MEMORY_URL="https://iris.example", IRIS_AGENT_MEMORY_STORE_ID="store",
                   IRIS_AGENT_MEMORY_API_KEY="fixture-value")
        with patch("scripts.iris.Client.initialize", side_effect=MemoryError("outage")), \
                patch("scripts.memory_backends.SQLiteBackend") as local:
            with self.assertRaises(MemoryError):
                from_environment(env)
            local.assert_not_called()

    def test_local_store_must_exist(self):
        path = self.path.with_name("missing.sqlite")
        with self.assertRaises(MemoryError):
            SQLiteBackend(path, Scope("lab", "research"), "agent")
        self.assertFalse(path.exists())

    def test_removed_store_does_not_reappear_as_empty(self):
        backend = self.backend("sqlite")
        self.path.unlink()
        with self.assertRaises(MemoryError):
            backend.search("Hopper")
        self.assertFalse(self.path.exists())

    def test_iris_failure_and_malformed_hits_are_not_empty_success(self):
        backend = self.backend("iris")
        self.transport.fail_search = True
        with self.assertRaises(MemoryError):
            backend.search("Hopper")
        self.transport.fail_search = False
        for response in ({}, {"memories": [None]}, {"memories": [{"id": "legacy", "attributes": {}}]}):
            self.transport.search_payload = response
            with self.assertRaises(MemoryError):
                backend.search("Hopper")

    def test_foreign_scope_remote_hit_rejected(self):
        self.backend("iris", owner="other").record(record())
        self.transport.search_payload = {"memories": list(self.transport.rows.values())}
        with self.assertRaises(MemoryError):
            self.backend("iris").search("Hopper")

    def test_unsupported_schema_and_invalid_evidence_rejected(self):
        for change in (dict(schema_version=2), dict(artifacts=[]), dict(author=""),
                       dict(git_commit="main"), dict(extra=float("nan"))):
            with self.assertRaises(MemoryError):
                normalize_record({**record(), **change}, "agent")

    def test_identity_is_not_an_authorization_boundary(self):
        # Scope is configured independently of author, and attribution survives
        # replay. Deployment credentials/OS permissions enforce actual access.
        normalized = normalize_record({**record(), "author": "original"}, "migration-agent")
        self.assertEqual(normalized["author"], "original")

    def test_concurrent_local_creates_preserve_one_record(self):
        def create(agent):
            try:
                return self.backend("sqlite", agent=agent).record(record())
            except MemoryError:
                return None

        with ThreadPoolExecutor(max_workers=4) as executor:
            outcomes = list(executor.map(create, ("codex", "claude-code", "vibe", "another")))
        successes = [item for item in outcomes if item is not None]
        self.assertEqual(len(successes), 1)
        self.assertEqual(self.backend("sqlite").search("Hopper")["records"], successes)

    def test_cli_cross_agent_record_and_search(self):
        path = self.path.with_name("cli.sqlite")
        env = {**os.environ, "LAB_MEMORY_BACKEND": "sqlite", "LAB_MEMORY_SQLITE_PATH": str(path),
               "LAB_MEMORY_OWNER": "cli-test", "LAB_MEMORY_NAMESPACE": "fixtures", "LAB_AGENT_ID": "writer"}

        def run(*args, agent="writer"):
            return subprocess.run([sys.executable, "-m", "scripts.memory", *args],
                                  cwd=Path(__file__).resolve().parents[1], env={**env, "LAB_AGENT_ID": agent},
                                  text=True, capture_output=True)

        self.assertNotEqual(run("search", "Hopper").returncode, 0)
        self.assertEqual(run("init-local").returncode, 0)
        evidence_file = path.with_suffix(".json")
        evidence_file.write_text(json.dumps(record()))
        written = run("record", str(evidence_file))
        self.assertEqual(written.returncode, 0, written.stderr)
        result = run("search", "Hopper", agent="reader")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["records"], [json.loads(written.stdout)])
        self.assertNotEqual(run("record", str(evidence_file)).returncode, 0)


if __name__ == "__main__":
    unittest.main()
