"""BLK-015. Compare one chained KV key cursor with the pinned two-pass scheduler."""

import argparse
import gzip
import json
from pathlib import Path
from statistics import median
import subprocess
from tempfile import TemporaryDirectory

from scripts import warm_admission as warm
from scripts.admission import REVISION, build, distribution
from scripts.blk015 import ROOT, history, sha, write_json
from scripts.validate_manifest import validate
from scripts.verify_blk015 import require
from scripts.warm_admission import replace

SRC = ROOT / "benchmarks/cpu-single"
CASES = {**warm.CASES, "roomy-long": (8192, 8, 4)}
QUERIES = (
    "BLK-015 single-pass key iterator warm admission CPU Apple M6 KV allocator churn",
    "BLK-015 scheduler prefix failure regression deferral rollback images",
)


def extend(crate, repo):
    """Apply the distributed patch to exact upstream files, then extract both paths."""
    inputs = warm.extend(crate)
    src = crate / "src"
    engine = crate / "crates/ds-engine/src"
    patch = SRC / "single-pass.patch"
    checks = SRC / "checks.rs"
    for name in ("kv_cache.rs", "scheduler.rs"):
        rel = (engine / name).relative_to(crate)
        (engine / name).write_bytes(subprocess.check_output(
            ["git", "-C", repo, "show", f"{REVISION}:{rel}"]))
    subprocess.run(["git", "apply", "--whitespace=error", patch], cwd=crate, check=True)

    # Keep baseline match_prompt unchanged. Include the candidate cursor and its regression test.
    candidate = (engine / "kv_cache.rs").read_text()
    cursor = candidate[candidate.index("    /// Pin reusable pages"):candidate.index("    /// Allocate one")]
    test = candidate[candidate.index("    fn remaining_keys_start"):candidate.index("    fn image_blocks")]
    path = src / "kv_cache.rs"
    text = replace(path.read_text(), "    /// Allocate one", cursor + "    /// Allocate one")
    text = replace(text, "        // Fast FNV", "        #[cfg(test)] CALLS.with(|n| n.set(n.get()+1));\n        // Fast FNV")
    text += checks.read_text() + "\n#[cfg(test)] mod regression { use super::*; #[test]\n" + test.rsplit("#[test]", 1)[0] + "}\n"
    path.write_text(text)

    # Compile-time dispatch keeps the timed loop free of runtime variant selection.
    path = src / "main.rs"
    text = path.read_text()
    scheduler = (engine / "scheduler.rs").read_text()
    start = "        let total_prompt_blocks = job.req.prompt_tokens.len().div_ceil(KV_BLOCK_TOKENS);"
    end = "        let seq_slot = if dp_world"
    segment = scheduler[scheduler.index(start, scheduler.index("fn admit_waiting_sequences_with_affinity(")):]
    segment = segment[:segment.index(end)]
    original = text[text.index(start):text.index("        (blocks, decode_blocks_needed)")]
    require("kv.match_prompt(prompt)" in original and "kv.match_prompt_with_remaining" in segment,
            "wrong scheduler fragments")
    text = replace(text, original, "if SINGLE {\n" + segment +
                   " (blocks, decode_blocks_needed) } else {\n" + original)
    text = replace(text, "        (blocks, decode_blocks_needed)\n", "        (blocks, decode_blocks_needed) }\n")
    text = replace(text, "fn with_pool<I:Runner,", "fn with_pool<I:Runner,const SINGLE:bool,")
    text = replace(text, "with_pool::<I,KV,CHECK>", "with_pool::<I,true,KV,CHECK>")
    text = text.replace("Arc, Barrier,", "Arc,").replace("AtomicBool, AtomicU64, Ordering", "AtomicU64")
    path.write_text(text.replace("{Duration, Instant}", "Instant"))
    path = src / "churn.rs"
    text = path.read_text()
    text = text[:text.index("fn concurrent<")] + text[text.index("pub fn run()"):]
    text = text[:text.index("                ('E' | 'X', _)")] + text[text.index("                _ => panic!"):]
    for old, new in [
        ("fn next<I: Runner,", "fn next<I: Runner, const SINGLE: bool,"),
        ("with_pool::<I, true, CHECK>", "with_pool::<I, SINGLE, true, CHECK>"),
        ("install::<G>", "install::<E>"),
        ("next::<E, true>", "next::<E, false, true>"),
        ("next::<G, true>", "next::<E, true, true>"),
        ("assert_eq!(ep.lru(), gp.lru());", "ep.compare_state(&gp);"),
        ("fn fixed<I: Runner>", "fn fixed<const SINGLE: bool>"),
        ("install::<I>", "install::<E>"),
        ("next::<I, false>", "next::<E, SINGLE, false>"),
        ("'G' | 'A'", "'S' | 'A'"), ("'D', 0", "'T', 0"),
    ]:
        text = replace(text, old, new)
    path.write_text(text.replace("fixed::<E>", "fixed::<false>").replace("fixed::<G>", "fixed::<true>"))
    diagnostic = SRC / "diagnostic.rs"
    with path.open("a") as out:
        out.write(diagnostic.read_text())
    return [*inputs, patch, checks, diagnostic]


def design():
    from itertools import permutations
    from random import Random

    rng = Random(44)
    orders = list(permutations("ECST"))
    rng.shuffle(orders)
    for i, arms in enumerate(orders):
        order = "".join(arms)
        names = list(CASES)
        rng.shuffle(names)
        trials = [order, order.translate(str.maketrans("CT", "XA"))]
        rng.shuffle(trials)
        for actual in trials:
            yield 4300 + i, actual, names


def penalties(trials):
    def stats(xs):
        ordered = sorted(xs)
        return dict(median=median(xs), bounds=[ordered[1], ordered[-2]])

    old = [t["E"] - t["C"] for t in trials]
    new = [t["S"] - t["T"] for t in trials]
    gap = stats(old)
    # A zero denominator has no ratio. Do not silently drop such a pair.
    fraction = None
    if gap["bounds"][0] > 0 and all(old):
        fraction = stats([a/b for a, b in zip(new, old, strict=True)])
    return dict(baseline=gap, remaining=stats(new), fraction=fraction)


def analyze(data):
    groups, counters, histories = {}, {}, {}
    for trial, (seed, order, names) in zip(data, design(), strict=True):
        for row, name in zip(trial, names, strict=True):
            require((row["case"], row["seed"], row["period"], "".join(row["runs"]))
                    == (name, seed, 0, order), "changed workload")
            warm.check_context(row, CASES)
            require(histories.setdefault((name, seed), row["warm"]) == row["warm"],
                    "allocator history mismatch")
            if "C" in order:
                skip = warm.window(name, CASES)[0]
                counters.setdefault(name, []).extend(row["warm"][skip:])
            mode = "fixed" if "C" in order else "control"
            groups.setdefault(mode+"/"+name, []).append({
                k: warm.measure(row, v, CASES) for k, v in row["runs"].items()})
    summary = {}
    for name, group in groups.items():
        fixed = name.startswith("fixed/")
        pairs = ("SE", "TC", "EC", "ST") if fixed else ("SE", "AX", "XE", "AS")
        summary[name] = {}
        for metric in ("ns", "cycle_ns", "release_ns"):
            trials = [{arm: row[metric] for arm, row in t.items()} for t in group]
            values = dict(arms={a: median(t[a] for t in trials) for a in sorted(trials[0])},
                          ratios={x+y: distribution([t[x]/t[y] for t in trials]) for x, y in pairs})
            if fixed:
                values["penalty"] = penalties(trials)
            summary[name][metric] = values
    return dict(results=summary, counters={
        k: dict(batches=len(v), totals=[sum(col) for col in zip(*v, strict=True)]) for k, v in counters.items()
    })


def verify(folder):
    def read(name):
        return json.loads((folder / name).read_bytes())
    doc = read("manifest.json")
    require(not validate(doc, folder), "manifest or checksum error")
    receipt = read("source.json")
    require(receipt["lab"] == doc["lab_commit"] == doc["candidate_commit"]
            and receipt["upstream"] == doc["upstream_commit"] == doc["baseline_commit"] == REVISION
            and receipt["binary"] == doc["design"]["binary"], "source mismatch")
    for path, digest in receipt["inputs"].items():
        require(sha((ROOT / path).read_bytes()) == digest, "changed benchmark input")
    for i, query in enumerate(QUERIES):
        prior = read(f"memory-{i}.json")
        require(prior["query"] == query and prior["history_commit"] == receipt["lab"]
                and [item["id"] for item in prior["records"]] ==
                doc["memory_search"]["related_evidence_ids" if i else "evidence_ids"], "history mismatch")
    result = analyze(json.loads(gzip.decompress((folder / "samples.json.gz").read_bytes())))
    require(result == read("summary.json") and result["counters"] == read("counters.json"),
            "summary differs from raw data")
    print("Verified", len(result["results"]), "groups and", len(result["counters"]), "allocator histories")


def run(repo, out):
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT):
        raise ValueError("clean lab checkout required")
    prior = history(QUERIES)
    out.mkdir(parents=True, exist_ok=False)
    for i, data in enumerate(prior):
        (out / f"memory-{i}.json").write_bytes(data)
    with TemporaryDirectory() as work:
        exe, receipt = build(repo, Path(work) / "owners", extension=lambda crate: extend(crate, repo))
        receipt["lab"] = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        write_json(out / "source.json", receipt)
        rows = []
        for i, (seed, order, names) in enumerate(design(), 1):
            args = [",".join(map(str, (name, *CASES[name]))) for name in names]
            raw = subprocess.check_output([exe, str(seed), order, "0", *args], timeout=180)
            trial = [json.loads(line) for line in raw.splitlines()]
            for row in trial:
                warm.check_context(row, CASES)
            rows.append(trial)
            if i % 4 == 0:
                print(i, "/ 48", flush=True)
    (out / "samples.json.gz").write_bytes(gzip.compress(
        json.dumps(rows, separators=(",", ":")).encode(), mtime=0))
    summary = analyze(rows)
    write_json(out / "summary.json", summary)
    write_json(out / "counters.json", summary["counters"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=ROOT / ".cache/upstream")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path)
    action.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.verify:
        verify(args.verify)
    else:
        run(args.upstream, args.output)
