"""Check the plan inventory and render its source-linked review table."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from scripts.validate_manifest import EXPERIMENT_IDS, nonempty, validate

ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "experiments"
INDEX = PLANS / "README.md"
KINDS = {"calibration", "replication", "comparison", "correctness"}
EVIDENCE = {"artifact", "reported", "related", "code", "unlocated"}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def verify_ref(ref, upstream):
    match = re.fullmatch(r"([a-zA-Z0-9_./-]+)#L([1-9][0-9]*)", ref)
    check(match and not ref.startswith("/") and ".." not in Path(ref).parts, f"Bad reference {ref}")
    if upstream:
        path = upstream / match[1]
        check(int(match[2]) <= len(path.read_bytes().splitlines()), f"Missing line {ref}")


def verify_checkout(upstream, revision):
    def git(*args):
        return subprocess.check_output(["git", "-C", upstream, *args], text=True).strip()

    check(git("rev-parse", "HEAD") == revision, "Upstream revision differs from lock")
    check(not git("status", "--porcelain"), "Use a clean upstream checkout")
    for line in (PLANS / "upstream.sha256").read_text().splitlines():
        expected, name = line.split("  ", 1)
        check(hashlib.sha256((upstream / name).read_bytes()).hexdigest() == expected,
              f"Upstream evidence differs for {name}")


def render(upstream=None):
    lock = json.loads((ROOT / "sources.lock.json").read_text())
    rev = lock["upstream"]["revision"]
    base = lock["upstream"]["url"].removesuffix(".git") + "/blob/" + rev + "/"
    if upstream:
        verify_checkout(upstream, rev)
    paths = sorted(PLANS.glob("*/plan.json"))
    check({p.parent.name for p in paths} == EXPERIMENT_IDS, "Plan inventory differs from registry")
    lines = [
        "# Experiment map", "",
        "Each ID opens a planned manifest. The source links point to the pinned engine.",
        "Read the [prior trials and decision rules](../docs/experiment-protocol.md) before comparing results.",
        "All proposed workloads and thresholds are provisional. No lab measurements are reported here.", "",
        "Evidence describes the closest public precedent. **Artifact** means archived benchmark data,",
        "**reported** means an author account of a trial, **code** identifies an implementation,",
        "**related** points to a different workload or device, and **unlocated** means the review",
        "found no matching trial at this revision. A precedent can cover only part of the design.", "",
    ]
    titles = set()
    for path in paths:
        key = path.parent.name
        doc = json.loads(path.read_text())
        errors = validate(doc)
        check(not errors, f"{key} {errors}")
        check(doc["experiment_id"] == key and doc["status"] == "planned", f"Wrong plan for {key}")
        check(doc["upstream_commit"] == rev and doc["model_revision"] == lock["model"]["revision"],
              f"{key} differs from source lock")
        trial = doc["design"]["trial"]
        check(trial["kind"] in KINDS and trial["evidence"] in EVIDENCE, f"{key} unknown category")
        for field in ("title", "baseline", "candidate", "workload", "metric", "gate", "reject",
                      "prior", "boundary", "statistics", "source", "protocol"):
            check(nonempty(trial.get(field)), f"{key} missing {field}")
        check((ROOT / trial["protocol"]).is_file(), f"{key} missing protocol")
        check(trial["title"] not in titles and trial["baseline"] != trial["candidate"],
              f"{key} duplicate title or arms")
        titles.add(trial["title"])
        check(isinstance(trial["refs"], list) and trial["refs"], f"{key} missing prior sources")
        refs = dict.fromkeys([*trial["refs"], trial["source"]])
        for ref in refs:
            verify_ref(ref, upstream)
        if key.endswith("001"):
            family = "Original Blackwell SM120" if key.startswith("BLK") else "Hopper SM90"
            lines += [f"## {family}", "", "| Plan | Closest author evidence | Proposed comparison |",
                      "| --- | --- | --- |"]
        links = " ".join(f"[{i}]({base}{ref})" for i, ref in enumerate(refs, 1))
        lines.append(f"| [{key}]({key}/plan.json) **{trial['title']}** ({trial['kind']}) "
                     f"| **{trial['evidence'].capitalize()}** · {trial['prior']} {links} "
                     f"| {trial['baseline']} → {trial['candidate']} |")
        if key == "BLK-016":
            lines.append("")
    return "\n".join(lines) + "\n"


def review_digest():
    """Identify the exact plans, generated map and protocol reviewed together."""
    digest = hashlib.sha256()
    for path in [*sorted(PLANS.glob("*/plan.json")), INDEX, ROOT / "docs/experiment-protocol.md"]:
        digest.update(path.read_bytes())
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="regenerate experiments/README.md")
    parser.add_argument("--upstream", type=Path, help="verify source locations and evidence hashes")
    args = parser.parse_args()
    try:
        index = render(args.upstream)
        if args.write:
            INDEX.write_text(index)
        else:
            check(index == INDEX.read_text(), "Stale experiment map. Run with --write")
        digest = review_digest()
    except (OSError, KeyError, TypeError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Cannot verify experiment map. {error}\n")
    print(f"Checked {len(EXPERIMENT_IDS)} planned experiments" +
          (" and pinned upstream evidence" if args.upstream else " (metadata only)"))
    print(f"Review packet SHA-256 {digest}")


if __name__ == "__main__":
    main()
