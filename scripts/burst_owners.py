"""BLK-015. Diagnose burst regressions with matched replay and macOS lock probes."""

import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
import gzip
import json
import os
from pathlib import Path
import plistlib
from random import Random
import shutil
from statistics import median
import subprocess
from tempfile import TemporaryDirectory

from scripts.blk015 import ROOT, history, sha, write_json
from scripts.lazy_owners import BASE, build, verified_samples
from scripts.scheduled_owners import WRITES, inputs, metrics
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU query_owners lazy hashing burst regressions lock wait hold time core placement",
    "BLK-015 single reader equal depths outliers service jitter writer p95 scheduling",
)
SHAPE = "burst-equal-1"
PREVIOUS = ROOT / "experiments/BLK-015/runs/m6-17"


def instrument(crate):
    """Fail closed if a hook no longer matches the extracted benchmark."""
    src = crate / "src"
    shutil.copyfile(crate / "probes.rs", src / "probes.rs")

    def hook(file, old, new, expected=1):
        p = src / (file + ".rs")
        s = p.read_text()
        require(s.count(old) == expected, f"probe site changed in {file}: {old}")
        p.write_text(s.replace(old, new))

    hook("main", "mod scheduled;", "mod scheduled;\nmod probes;")
    for module in ("slots", "lazy"):
        for method, count in (("read", 1), ("write", 2)):
            call = f"self.entries.{method}()"
            hook(module, call, f"crate::probes::lock(|| {call})", count)
    hook("scheduled", "thread::scope(|scope| {", """
        use crate::probes;
        let origin = Instant::now();
        thread::scope(|scope| {""")
    hook("scheduled", "scope.spawn(move || {", 'scope.spawn(move || { probes::configure("reader");')
    hook("scheduled", "ready.wait();", "probes::begin(origin); ready.wait();", 2)
    hook("scheduled", "counts\n                })", "(counts, probes::finish())\n                })")
    hook("scheduled", "let counts = handles.into_iter().map(|h| h.join().unwrap()).collect();", """
        let writer = probes::finish();
        let (reader_counts, reader) = handles.into_iter().next().unwrap().join().unwrap();
        eprintln!(r#"{{"writer":{writer:?},"reader":{reader:?}}}"#);
        let counts = vec![reader_counts];""")
    hook("scheduled", "let mut runs = Vec::new();", """
        assert_eq!(patterns.len(), 1);
        crate::probes::configure("writer");
        let mut runs = Vec::new();""")


def topology():
    raw = subprocess.check_output("ioreg -a -l -p IODeviceTree -n cpus -r -d 2".split())
    children = plistlib.loads(raw)[0]["IORegistryEntryChildren"]
    return {str(c["logical-cpu-id"]): c["cluster-type"].rstrip(b"\0").decode("ascii")
            for c in children if "logical-cpu-id" in c}


def design():
    rng = Random(17)
    for rep in range(3):
        modes = ["plain", "trace"] + (["reader", "writer"] if rep == 0 else [])
        cases = [(mode, seed, first) for mode in modes for seed in range(10) for first in (0, 1)]
        rng.shuffle(cases)
        yield from cases


def prepare(repo, root, out, probe=instrument):
    binaries = {}
    sources = {}
    expected = json.loads((PREVIOUS / "observations.json").read_text())
    for name, transform in (("plain", None), ("trace", probe)):
        crate = root / name
        exe = build(repo, crate, transform=transform)
        observed = [json.loads(row) for row in subprocess.check_output([exe], cwd=crate).splitlines()]
        require(observed == expected, "owner oracle changed")
        sources[name] = dict(binary=sha(exe.read_bytes()),
                             modules={p.name: sha(p.read_bytes()) for p in (crate / "src").glob("*.rs")})
        binaries[name] = exe
    require(sources["plain"]["modules"] == json.loads((PREVIOUS / "source.json").read_text())["modules"],
            "plain Rust source differs from m6-17")
    write_json(out / "observations.json", expected)
    write_json(out / "source.json", dict(
        baseline=BASE, lab=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        dirty=False, binary=sources["trace"]["binary"], builds=sources, topology=topology()))
    return binaries


def overlap(start, end, readers, ends):
    """Time during the writer wait with a known held reader guard."""
    i = bisect_right(ends, start)
    total = 0
    while i < len(readers) and readers[i][1] < end:
        _, acquired, releasing, *_ = readers[i]
        total += min(end, releasing) - max(start, acquired)
        i += 1
    return total


def p95_us(values):
    return sorted(values)[(95 * len(values)-1)//100] / 1000


def diagnose(run, pattern, cpus):
    log = run["locks"]
    readers, writers = log["reader"], log["writer"]
    require(len(readers) == sum(run["reads"][0][:5]) and len(writers) == 2 * WRITES,
            "missing lock events")
    detail = {}
    for role, events in log.items():
        prev = 0
        counts = Counter()
        changes = 0
        for start, got, unlock, done, first, last in events:
            require(prev <= start <= got <= unlock <= done, "unordered lock events")
            prev = done
            counts[cpus[str(first)]] += 1
            changes += int(first != last)
        detail[role] = dict(classes=dict(counts), changed_cpu=changes,
                            wait_p95_us=p95_us([e[1]-e[0] for e in events]),
                            hold_p95_us=p95_us([e[2]-e[1] for e in events]))
    holds = defaultdict(list)
    for i, (_, got, unlock, *_) in enumerate(readers):
        holds[pattern[i % len(pattern)]].append(unlock-got)
    detail["reader"]["hold_median_us"] = {k: median(v)/1000 for k, v in holds.items()}
    ends = [e[2] for e in readers]
    slow = Counter()
    waits = []
    for i, (_, service) in enumerate(run["writes_ns"]):
        pair = writers[2*i:2*i+2]
        require(pair[1][3] - pair[0][0] <= service + 1, "lock pair exceeds write")
        parts = Counter()
        for name, (start, got, unlock, done, *_) in zip(("insert", "remove"), pair):
            require(not overlap(got, unlock, readers, ends), "incompatible simultaneous holds")
            parts[name] = got - start
            parts["wait"] += got - start
            parts["overlap"] += overlap(start, got, readers, ends)
            parts["hold"] += unlock - got
            parts["release"] += done - unlock
        waits.append(parts["wait"])
        if service > 40000:
            parts["n"] = 1
            parts["service"] = service
            slow.update(parts)
    detail["slow_ns"] = dict(slow)
    detail["combined_wait_p95_us"] = p95_us(waits)
    return detail


def stats(rows, source):
    previous = json.loads((PREVIOUS / "source.json").read_text())
    require(source["builds"]["plain"]["modules"] == previous["modules"]
            and source["binary"] == source["builds"]["trace"]["binary"], "build mismatch")
    details = []
    for row, (mode, seed, first) in zip(rows, design(), strict=True):
        trace = inputs(SHAPE, seed)
        require((row["shape"], row["mode"], row["seed"], row["inputs"]) == (SHAPE, mode, seed, trace)
                and [r["arm"] for r in row["runs"]] == [first, 1-first], "replay mismatch")
        arms = {}
        for run in row["runs"]:
            m = metrics(trace, run)
            d = {k: v for k, v in m.items() if k in ("response_p95_us", "service_p95_us",
                                                      "reads_per_s", "dispatch_p99_us", "queued_pct")}
            if mode != "plain":
                d.update(diagnose(run, trace["patterns"][0], source["topology"]))
            arms["lazy" if run["arm"] else "eager"] = d
        ratio = arms["lazy"]["response_p95_us"] / arms["eager"]["response_p95_us"]
        details.append(dict(mode=mode, seed=seed, first=first, slowdown=ratio, **arms))
    return details


def verify_run(folder):
    raw, mode, summary = verified_samples(folder)
    source = json.loads((folder / "source.json").read_text())
    require(mode == "burst" and stats(raw, source) == summary, "burst summary mismatch")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=ROOT / ".cache/upstream")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path)
    action.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.verify:
        print("Verified", len(verify_run(args.verify)), "paired bursts")
        return
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT):
        parser.error("clean lab checkout required")
    prior = history(QUERIES)
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    for i, receipt in enumerate(prior):
        (out / f"memory-{i}.json").write_bytes(receipt)
    rows = []
    with TemporaryDirectory() as work:
        binaries = prepare(args.upstream, Path(work), out)
        for mode, seed, first in design():
            trace = inputs(SHAPE, seed)
            exe = binaries["plain" if mode == "plain" else "trace"]
            cmd = [exe, "scheduled:" + SHAPE, "baab" if first else "abba",
                   ",".join(map(str, trace["gaps_us"])), *trace["patterns"]]
            result = subprocess.run(cmd, capture_output=True, timeout=30, check=True,
                                    cwd=exe.parent, env=dict(os.environ, BURST_BACKGROUND=mode))
            row = json.loads(result.stdout)
            if mode != "plain":
                for run, line in zip(row["runs"], result.stderr.splitlines(), strict=True):
                    run["locks"] = json.loads(line)
            rows.append(dict(row, inputs=trace, mode=mode, seed=seed))
            if len(rows) % 40 == 0:
                print(len(rows), "paired processes complete", flush=True)
    data = json.dumps(rows, separators=(",", ":")).encode()
    (out / "samples.json.gz").write_bytes(gzip.compress(data, compresslevel=5, mtime=0))
    write_json(out / "summary.json", stats(rows, json.loads((out / "source.json").read_text())))


if __name__ == "__main__":
    main()
