"""Adapters for the shared memory contract. No automatic provider fallback."""

from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from scripts.memory_contract import MemoryBackend, MemoryError, Scope, normalize_record, search_request, search_result


class SQLiteBackend:
    """Explicit local reference backend; same-machine sharing, lexical retrieval."""

    def __init__(self, path, scope, agent):
        self.path, self.scope, self.agent = Path(path), scope, agent
        # Require deliberate initialization; a typo must not create an empty store
        # that looks like a successful search of the project's historical memory.
        if not self.path.is_file():
            raise MemoryError("Local memory is missing; explicitly initialize the intended store")

    @staticmethod
    def initialize(path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE IF NOT EXISTS memories (owner TEXT NOT NULL, namespace TEXT NOT NULL, "
                           "id TEXT NOT NULL, record TEXT NOT NULL, PRIMARY KEY (owner, namespace, id))")
        except sqlite3.Error:
            raise MemoryError("Local memory initialization failed") from None

    def connect(self):
        # Read/write an existing DB only, even if it is removed after construction.
        return sqlite3.connect(self.path.resolve().as_uri() + "?mode=rw", uri=True, timeout=30)

    def record(self, record):
        record = normalize_record(record, self.agent)
        try:
            with closing(self.connect()) as db, db:
                db.execute("INSERT INTO memories VALUES (?, ?, ?, ?)",
                           (self.scope.owner, self.scope.namespace, record["id"], json.dumps(record, sort_keys=True)))
        except sqlite3.IntegrityError:
            raise MemoryError("Memory ID already exists; evidence was not overwritten") from None
        except sqlite3.Error:
            raise MemoryError("Local memory write failed") from None
        return record

    def search(self, query, limit=10):
        search_request(query, limit)
        terms = set(re.findall(r"[\w-]+", query.casefold()))
        if not terms:
            raise MemoryError("Lexical search needs at least one word")
        try:
            with closing(self.connect()) as db:
                rows = db.execute("SELECT record FROM memories WHERE owner = ? AND namespace = ?",
                                  (self.scope.owner, self.scope.namespace)).fetchall()
            ranked = []
            for (raw,) in rows:
                record = normalize_record(json.loads(raw))
                text = (record["experiment_id"] + " " + record["text"]).casefold()
                score = sum(term in text for term in terms)
                if score:
                    ranked.append((score, record["id"], record))
            ranked.sort(key=lambda hit: (-hit[0], hit[1]))
        except (sqlite3.Error, ValueError):
            raise MemoryError("Local memory search failed") from None
        return search_result("sqlite", self.scope, query, limit,
                             [hit[2] for hit in ranked[:limit]], "lexical")


class IrisBackend:
    """Translate the neutral record and search envelope to/from Iris MCP."""

    def __init__(self, client, scope, agent):
        self.client, self.scope, self.agent = client, scope, agent
        if client.settings["owner"] != scope.owner or client.settings["namespace"] != scope.namespace:
            raise MemoryError("Adapter scope differs from transport scope")

    def record(self, record):
        record = normalize_record(record, self.agent)
        self.client.record(record, storage_id=self.storage_id(record["id"]))
        return record

    def storage_id(self, record_id):
        # Iris IDs are store-wide; the application contract scopes IDs by owner
        # and namespace. This mapping never becomes part of portable evidence.
        key = json.dumps([self.scope.owner, self.scope.namespace, record_id], ensure_ascii=True)
        return "lab-" + hashlib.sha256(key.encode()).hexdigest()

    def search(self, query, limit=10):
        search_request(query, limit)
        result = self.client.search(query, limit)
        memories = result.get("memories")
        if not isinstance(memories, list):
            raise MemoryError("Unexpected Iris search schema; no empty result is implied")
        records = []
        for item in memories:
            if not isinstance(item, dict) or not isinstance(item.get("attributes"), dict):
                raise MemoryError("Iris hit lacks portable evidence; explicit migration required")
            record = normalize_record(item["attributes"].get("lab_record"))
            if item.get("id") != self.storage_id(record["id"]) or item.get("text") != record["text"]:
                raise MemoryError("Iris hit and portable record disagree")
            records.append(record)
        if len(records) > limit:
            raise MemoryError("Iris returned more records than requested")
        return search_result("iris", self.scope, query, limit, records, "semantic")


def from_environment(environ) -> MemoryBackend:
    provider = environ.get("LAB_MEMORY_BACKEND", "iris")
    scope = Scope(environ.get("LAB_MEMORY_OWNER", ""), environ.get("LAB_MEMORY_NAMESPACE", ""))
    agent = environ.get("LAB_AGENT_ID", "").strip()
    if not agent:
        raise MemoryError("LAB_AGENT_ID is required; any agent runtime may supply an identity")
    if provider == "git":
        from scripts.git_memory import GitMemory
        return GitMemory(scope, agent)
    if provider == "sqlite":
        path = environ.get("LAB_MEMORY_SQLITE_PATH", "")
        if not path.strip():
            raise MemoryError("LAB_MEMORY_SQLITE_PATH required for explicit local backend")
        return SQLiteBackend(path, scope, agent)
    if provider == "iris":
        from scripts.iris import Client, config
        settings = config({**environ, "IRIS_OWNER_ID": scope.owner,
                           "IRIS_NAMESPACE_ID": scope.namespace, "IRIS_AGENT_ID": agent})
        client = Client(settings)
        client.initialize()
        return IrisBackend(client, scope, agent)
    raise MemoryError("Unknown memory backend; no fallback selected")
