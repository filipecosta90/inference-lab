"""Validate research metadata; optionally verify locally available artifacts."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import re


SHA = re.compile(r"[0-9a-f]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")
EXPERIMENT_IDS = {f"HOP-{i:03d}" for i in range(1, 11)} | {f"BLK-{i:03d}" for i in range(1, 17)}
REQUIRED = {
    "schema_version", "experiment_id", "status", "hypothesis", "lab_commit",
    "upstream_commit", "baseline_commit", "candidate_commit", "model_revision",
    "hardware", "software", "reproduction_commands", "memory_search",
    "correctness", "performance", "artifacts", "cost", "conclusion", "next_steps",
}


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def validate(doc, artifact_root=None):
    errors = []

    def require(condition, message):
        if not condition:
            errors.append(message)

    if not isinstance(doc, dict):
        return ["manifest must be an object"]
    require(not REQUIRED - doc.keys(), f"missing fields: {sorted(REQUIRED - doc.keys())}")
    require(type(doc.get("schema_version")) is int and doc["schema_version"] == 1,
            "schema_version must be 1")
    experiment_id = doc.get("experiment_id")
    require(isinstance(experiment_id, str) and experiment_id in EXPERIMENT_IDS,
            "experiment_id must be HOP-001..HOP-010 or BLK-001..BLK-016")
    require(doc.get("status") in ("planned", "completed"), "invalid status")
    require(nonempty(doc.get("hypothesis")), "hypothesis required")
    completed = doc.get("status") == "completed"
    for field in ("lab_commit", "upstream_commit", "baseline_commit", "candidate_commit", "model_revision"):
        value = doc.get(field)
        require((value is None and not completed) or (isinstance(value, str) and SHA.fullmatch(value)),
                f"{field} must be a full lowercase Git SHA (or null in a plan)")
    for field in ("hardware", "software", "memory_search", "correctness", "performance", "cost"):
        require(isinstance(doc.get(field), dict), f"{field} must be an object")
    commands = doc.get("reproduction_commands")
    require(isinstance(commands, list) and bool(commands) and all(nonempty(x) for x in commands),
            "reproduction_commands must be a nonempty string list")
    artifacts = doc.get("artifacts")
    require(isinstance(artifacts, list), "artifacts must be a list")
    roles = set()
    for index, item in enumerate(artifacts if isinstance(artifacts, list) else []):
        if not isinstance(item, dict):
            errors.append(f"artifact {index} must be an object")
            continue
        role = item.get("role")
        require(nonempty(role), f"artifact {index} role required")
        if isinstance(role, str):
            roles.add(role)
        require(nonempty(item.get("uri")), f"artifact {index} uri required")
        digest = item.get("sha256")
        require(isinstance(digest, str) and SHA256.fullmatch(digest), f"artifact {index} invalid sha256")
        if artifact_root is not None:
            root = Path(artifact_root).resolve()
            path = item.get("path")
            if not nonempty(path) or Path(path).is_absolute():
                errors.append(f"artifact {index} requires a relative path")
                continue
            target = (root / path).resolve()
            if not target.is_relative_to(root):
                errors.append(f"artifact {index} escapes artifact root")
                continue
            try:
                with target.open("rb") as stream:
                    observed = hashlib.file_digest(stream, "sha256").hexdigest()
                require(observed == digest, f"artifact {index} checksum mismatch")
            except OSError:
                errors.append(f"artifact {index} cannot be read")
    if not completed:
        return errors

    for field in ("hardware", "software"):
        record = doc.get(field, {})
        require(isinstance(record, dict) and bool(record) and all(nonempty(v) for v in record.values()),
                f"completed {field} requires explicit values")
    for field, names in {
        "hardware": ("gpu", "cpu", "ram", "topology"),
        "software": ("os", "driver", "cuda", "compiler", "libraries"),
    }.items():
        record = doc.get(field)
        if isinstance(record, dict):
            for name in names:
                require(nonempty(record.get(name)), f"{field}.{name} required")
    memory = doc.get("memory_search")
    if isinstance(memory, dict):
        require(memory.get("status") == "completed" and nonempty(memory.get("query")),
                "successful prior memory search required")
        require("memory_search" in roles, "checksummed memory_search artifact required")
    correctness = doc.get("correctness")
    if isinstance(correctness, dict):
        require(correctness.get("status") in ("passed", "failed"), "correctness must be passed or failed")
        for field in ("reference", "tolerances", "observed"):
            require(nonempty(correctness.get(field)), f"correctness.{field} required")
    performance = doc.get("performance")
    if isinstance(performance, dict):
        require(performance.get("outcome") in ("improvement", "regression", "inconclusive", "characterization"),
                "invalid performance outcome")
        require(nonempty(performance.get("summary")), "performance summary required")
        require(nonempty(performance.get("profiling")), "profiling result or explicit omission reason required")
        if performance.get("outcome") == "improvement":
            require(isinstance(correctness, dict) and correctness.get("status") == "passed",
                    "cannot claim improvement with failed correctness")
    cost = doc.get("cost")
    if isinstance(cost, dict):
        for field in ("gpu_hours", "actual_total"):
            require(finite_number(cost.get(field)) and cost[field] >= 0, f"cost.{field} must be finite and nonnegative")
        require(cost.get("currency") == "EUR", "cost currency must be EUR; record conversion evidence for other billing currencies")
        require(nonempty(cost.get("approval_reference")), "approval_reference required (or explicit no-paid-resource reason)")
    for field in ("conclusion", "next_steps"):
        require(nonempty(doc.get(field)), f"completed {field} required")
    require({"measurements", "correctness", "environment", "billing"} <= roles,
            "completed run requires measurements, correctness, environment and billing artifacts")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--artifact-root", type=Path)
    args = parser.parse_args()
    try:
        doc = json.loads(args.manifest.read_text())
        errors = validate(doc, args.artifact_root)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Cannot read manifest: {exc}\n")
    if errors:
        parser.exit(1, "\n".join(errors) + "\n")
    print("Valid manifest" + (" and local artifact checksums" if args.artifact_root else " (metadata only)"))


if __name__ == "__main__":
    main()
