"""BLK-015. Vary competing CPU load and sample placement outside index locks."""

import argparse
from bisect import bisect_left
from collections import Counter
from contextlib import contextmanager, ExitStack
import gzip
import json
from pathlib import Path
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory

from scripts.blk015 import ROOT, history, write_json
from scripts.burst_owners import PREVIOUS, SHAPE, prepare
from scripts.lazy_owners import BASE, verified_samples
from scripts.scheduled_owners import WRITES, inputs, metrics
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU burst lazy hashing reader placement lock probe effect controlled competing CPU load",
    "BLK-015 scheduled writes reader M P E outliers mixed depths failures scheduling",
)

# Independent runnable tasks with no shared data. Bound their lives even if the driver dies.
WORKER = """
from time import monotonic
expiry = monotonic() + 5
print("ready", flush=True)
while monotonic() < expiry:
    pass
"""


@contextmanager
def pressure(n):
    with ExitStack() as stack:
        tasks = [stack.enter_context(subprocess.Popen(
            [sys.executable, "-I", "-S", "-c", WORKER], stdout=subprocess.PIPE)) for _ in range(n)]
        try:
            for task in tasks:
                require(task.stdout.readline() == b"ready\n", "CPU worker unavailable")
            yield
            require(all(t.poll() is None for t in tasks), "CPU worker expired during replay")
        finally:
            for task in tasks:
                if task.poll() is None:
                    task.terminate()


def sample(crate):
    """Modify only the outer harness. Leave the engine and lock guards alone."""
    path = crate / "src/scheduled.rs"
    text = path.read_text()

    def hook(old, new):
        nonlocal text
        require(text.count(old) == 1, "placement hook changed")
        text = text.replace(old, new)

    hook("thread::scope(|scope| {", """
        fn cpu() -> usize {
            unsafe extern "C" { fn pthread_cpu_number_np(id: *mut usize) -> i32; }
            let mut id = 0;
            // SAFETY: macOS 11+, valid output pointer to size_t.
            assert_eq!(unsafe { pthread_cpu_number_np(&mut id) }, 0);
            id
        }
        assert_eq!(patterns.len(), 1);
        let origin = Instant::now();
        thread::scope(|scope| {""")
    hook("let mut counts =", "let mut samples = Vec::with_capacity(16384); let mut counts =")
    hook("counts[i] += 1;", "counts[i] += 1; samples.push([origin.elapsed().as_nanos() as usize, cpu()]);")
    hook("counts\n                })", "(counts, samples)\n                })")
    hook("let mut writes =", "let mut writer = Vec::with_capacity(deadlines.len()); let mut writes =")
    hook("let finish = Instant::now();", "let finish = Instant::now(); writer.push(cpu());")
    hook("let counts = handles.into_iter().map(|h| h.join().unwrap()).collect();", """
        let (totals, reader) = handles.into_iter().next().unwrap().join().unwrap();
        let zero = epoch.duration_since(origin).as_nanos();
        eprintln!(r#"{{"zero":{zero},"writer":{writer:?},"reader":{reader:?}}}"#);
        let counts = vec![totals];""")
    path.write_text(text)


def design():
    rng = Random(19)
    for _ in range(2):
        cases = [(build, load, seed, first) for build in ("plain", "trace")
                 for load in range(3) for seed in range(10) for first in (0, 1)]
        rng.shuffle(cases)
        yield from cases


def placement(run, work, cpus):
    log = run["samples"]
    times, reader = zip(*log["reader"], strict=True)
    writer = log["writer"]
    require(len(reader) == sum(run["reads"][0][:5]) and len(writer) == WRITES
            and all(a <= b for a, b in zip(times, times[1:])), "bad placement sample count or time")
    classes = [cpus[str(r)] for r in reader]
    out = {}
    for key, ids in (("reader", reader), ("writer", writer)):
        out[key] = dict(classes=dict(Counter(cpus[str(i)] for i in ids)),
                        cpu_changes=sum(a != b for a, b in zip(ids, ids[1:])))
    # Describe the reader completions immediately bracketing the start of each write.
    due = log["zero"]
    groups = {}
    for gap, (lag, service), w in zip(work["gaps_us"], run["writes_ns"], writer, strict=True):
        due += gap * 1000
        j = bisect_left(times, due + lag)
        if j == 0 or j == len(times):
            key = "edge"
        elif reader[j-1] != reader[j]:
            key = "change"
        else:
            key = classes[j] + cpus[str(w)]
        cell = groups.setdefault(key, [0, 0])
        cell[0] += 1
        cell[1] += int(service > 40000)
    out["by_placement"] = groups
    return out


def stats(rows, source):
    modules = json.loads((PREVIOUS / "source.json").read_text())["modules"]
    require(source["builds"]["plain"]["modules"] == modules
            and source["binary"] == source["builds"]["trace"]["binary"], "build mismatch")
    sampled = source["builds"]["trace"]["modules"]
    require({k for k in modules if modules[k] != sampled[k]} == {"scheduled.rs"}, "index changed")
    details = []
    for row, (build, load, seed, first) in zip(rows, design(), strict=True):
        work = inputs(SHAPE, seed)
        require((row["shape"], row["build"], row["load"], row["seed"], row["inputs"])
                == (SHAPE, build, load, seed, work)
                and [r["arm"] for r in row["runs"]] == [first, 1-first], "incorrect condition")
        pair = dict(build=build, load=load, seed=seed, first=first)
        for run in row["runs"]:
            m = metrics(work, run)
            d = {k: m[k] for k in ("response_p95_us", "service_p95_us", "reads_per_s", "queued_pct")}
            if build == "trace":
                d.update(placement(run, work, source["topology"]))
            pair["lazy" if run["arm"] else "eager"] = d
        pair["slowdown"] = pair["lazy"]["response_p95_us"] / pair["eager"]["response_p95_us"]
        details.append(pair)
    return details


def verify_run(folder):
    raw, mode, summary = verified_samples(folder)
    source = json.loads((folder / "source.json").read_text())
    require(mode == "placement" and stats(raw, source) == summary, "placement summary mismatch")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=ROOT / ".cache/upstream")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path)
    action.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.verify:
        print("Verified", len(verify_run(args.verify)), "placement pairs")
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
        binaries = prepare(args.upstream, Path(work), out, probe=sample)
        for build, load, seed, first in design():
            trace = inputs(SHAPE, seed)
            exe = binaries[build]
            cmd = [exe, "scheduled:" + SHAPE, "baab" if first else "abba",
                   ",".join(map(str, trace["gaps_us"])), *trace["patterns"]]
            with pressure(load):
                result = subprocess.run(cmd, capture_output=True, timeout=4, check=True, cwd=exe.parent)
            row = json.loads(result.stdout)
            if build == "trace":
                for run, line in zip(row["runs"], result.stderr.splitlines(), strict=True):
                    run["samples"] = json.loads(line)
            rows.append(dict(row, inputs=trace, build=build, load=load, seed=seed))
            if len(rows) % 40 == 0:
                print(len(rows), "paired processes complete", flush=True)
    data = json.dumps(rows, separators=(",", ":")).encode()
    (out / "samples.json.gz").write_bytes(gzip.compress(data, compresslevel=5, mtime=0))
    write_json(out / "summary.json", stats(rows, json.loads((out / "source.json").read_text())))


if __name__ == "__main__":
    main()
