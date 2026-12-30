"""Provider- and agent-independent operational memory contract, version 1."""

import copy
from dataclasses import dataclass
import json
from typing import Protocol
import urllib.parse

from scripts.validate_manifest import SHA, SHA256, nonempty


class MemoryError(RuntimeError):
    """A failed operation; never equivalent to a successful empty search."""


@dataclass(frozen=True)
class Scope:
    owner: str
    namespace: str

    def __post_init__(self):
        if not nonempty(self.owner) or not nonempty(self.namespace):
            raise MemoryError("Memory owner and namespace are required")


def evidence(record):
    """Validate evidence independently of storage, embeddings and agent runtime."""
    if not isinstance(record, dict):
        raise MemoryError("Evidence must be an object")
    for field in ("id", "text", "experiment_id", "git_url"):
        if not nonempty(record.get(field)):
            raise MemoryError(f"Evidence requires {field}")
    commit = record.get("git_commit")
    if not isinstance(commit, str) or not SHA.fullmatch(commit):
        raise MemoryError("Evidence requires full git_commit")
    parsed = urllib.parse.urlsplit(record["git_url"])
    # Commit permalink conventions vary across Git hosts. Require HTTPS and the
    # exact SHA as a complete path segment; existence remains an evidence review.
    if (parsed.scheme != "https" or not parsed.hostname or parsed.query or parsed.fragment
            or parsed.username or parsed.password or commit not in parsed.path.split("/")):
        raise MemoryError("Evidence git_url must identify the exact immutable commit")
    artifacts = record.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise MemoryError("Evidence requires checksummed artifacts")
    for item in artifacts:
        if (not isinstance(item, dict) or not nonempty(item.get("uri"))
                or not isinstance(item.get("sha256"), str) or not SHA256.fullmatch(item["sha256"])):
            raise MemoryError("Invalid artifact evidence")
    return record


def normalize_record(record, author=None):
    """Return a portable JSON record; preserve supplied attribution during replay."""
    evidence(record)
    result = copy.deepcopy(record)
    result.setdefault("schema_version", 1)
    if type(result["schema_version"]) is not int or result["schema_version"] != 1:
        raise MemoryError("Unsupported memory schema version")
    result.setdefault("author", author)
    if not nonempty(result["author"]):
        raise MemoryError("Memory author required")
    try:
        # Reject objects and nonfinite numbers that cannot round-trip in JSON.
        return json.loads(json.dumps(result, allow_nan=False))
    except (TypeError, ValueError):
        raise MemoryError("Memory must contain portable JSON values") from None


def search_request(query, limit):
    if not nonempty(query) or type(limit) is not int or not 1 <= limit <= 100:
        raise MemoryError("Search requires nonempty text and a limit of 1..100")


def search_result(provider, scope, query, limit, records, mode):
    """Common top-k envelope. Ranking scores are intentionally not portable."""
    search_request(query, limit)
    return {
        "schema_version": 1, "provider": provider,
        "scope": {"owner": scope.owner, "namespace": scope.namespace},
        "query": query, "limit": limit, "retrieval_mode": mode,
        "coverage": "top_k_not_exhaustive",
        "records": [normalize_record(record) for record in records],
    }


class MemoryBackend(Protocol):
    """Minimal shared contract; no framework, model, SDK or provider types."""

    def search(self, query: str, limit: int = 10) -> dict: ...

    def record(self, record: dict) -> dict:
        """Create an immutable ID; duplicates fail without overwriting evidence."""
        ...
