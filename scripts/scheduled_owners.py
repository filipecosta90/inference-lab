"""BLK-015. Replay absolute write deadlines during mixed-depth owner lookups."""

import argparse
import gzip
import json
from pathlib import Path
from random import Random
from statistics import median
import subprocess
from tempfile import TemporaryDirectory

from scripts.blk015 import ARMS, ROOT, history, schedule, sha, write_json
from scripts.lazy_owners import BASE, build, verified_samples
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU owner lazy hashing independently scheduled writes mixed prefix depths open-loop contention",
    "BLK-015 writer regressions fixed periods variable sleeps deep reader p95 scheduling",
)
MIXES = {"equal": (20, 20, 20, 20, 20), "short": (70, 10, 10, 5, 5),
         "long": (5, 5, 10, 10, 70), "deep": (0, 0, 0, 0, 100)}
PACES = ("50", "100", "150", "jitter", "burst")
WRITES = 512


def design():
    cases = [(pace, mix, n) for pace in PACES
             for mix, n in [("idle", 0)] + [(m, r) for m in MIXES for r in (1, 4)]]
    rng = Random(17)
    for pair, order in enumerate(schedule(10)):
        rng.shuffle(cases)
        for pace, mix, readers in cases:
            yield f"{pace}-{mix}-{readers}", pair, int(order != ARMS)


def inputs(shape, pair):
    pace, mix, readers = shape.split("-")
    if pace == "jitter":
        rng = Random(1700 + pair)
        gaps = [g for _ in range(WRITES // 2) for x in [rng.randint(25, 175)] for g in (x, 200-x)]
        rng.shuffle(gaps)
    elif pace == "burst":
        gaps = [730] + [10] * 7
        gaps *= WRITES // 8
    else:
        gaps = [int(pace)] * WRITES
    patterns = []
    for i in range(int(readers)):
        pattern = [str(d) for d, n in enumerate(MIXES[mix]) for _ in range(n)]
        Random(17000 + pair * 10 + i).shuffle(pattern)
        patterns.append("".join(pattern))
    return dict(gaps_us=gaps, patterns=patterns)


def metrics(work, run, *, previous_ns=0):
    due = queued = 0
    end = previous_ns
    n = len(work["gaps_us"])
    require(n > 0, "missing deadlines")
    samples = dict(response=[], service=[], lag=[], dispatch=[])
    for gap, (lag, service) in zip(work["gaps_us"], run["writes_ns"], strict=True):
        due += gap * 1000
        backlog = max(0, end - due)
        require(type(lag) is int and lag >= backlog and type(service) is int and service > 0,
                "invalid FIFO timing")
        queued += int(backlog > 0)
        end = due + lag + service
        samples["response"].append(lag + service)
        samples["service"].append(service)
        samples["lag"].append(lag)
        samples["dispatch"].append(lag - backlog)
    result = dict(queued_pct=100 * queued / n, drain_us=(end - due) / 1000)
    for key, values in samples.items():
        values.sort()
        for q in (50, 95, 99):
            result[f"{key}_p{q}_us"] = values[(q * n - 1) // 100] / 1000
    rate = reader_rate(work["patterns"], run["reads"])
    if rate:
        result["reads_per_s"] = rate
    return result


def reader_rate(patterns, reads):
    rate = 0
    for pattern, counts in zip(patterns, reads, strict=True):
        require(len(counts) == 6 and all(type(v) is int and v >= 0 for v in counts)
                and counts[-1] > 0 and sum(counts[:5]) > 0, "missing reader data")
        cycles, tail = divmod(sum(counts[:5]), len(pattern))
        expected = [cycles * pattern.count(i) + pattern[:tail].count(i) for i in "01234"]
        require(counts[:5] == expected, "reader sequence mismatch")
        rate += sum(counts[:5]) * 1e9 / counts[-1]
    return rate


def stats(raw):
    groups = {}
    for row, (shape, pair, first) in zip(raw, design(), strict=True):
        work = inputs(shape, pair)
        require(row["shape"] == shape and row["pair"] == pair and row["inputs"] == work,
                "wrong workload or order")
        require([r["arm"] for r in row["runs"]] == [first, 1-first], "wrong crossover")
        runs = [metrics(work, run) for run in row["runs"]]
        groups.setdefault(shape, []).append(runs[::-1] if first else runs)
    summary = {}
    for shape, pairs in groups.items():
        summary[shape] = {}
        for key in pairs[0][0]:
            entry = dict(eager=median(a[key] for a, _ in pairs), lazy=median(b[key] for _, b in pairs))
            if key.startswith(("response_", "service_")) or key == "reads_per_s":
                ratios = sorted(b[key]/a[key] if key == "reads_per_s" else a[key]/b[key]
                                for a, b in pairs)
                entry.update(ratio=median(ratios), interval=[ratios[1], ratios[-2]])
            summary[shape][key] = entry
    return summary


def verify_run(folder):
    raw, mode, summary = verified_samples(folder)
    require(mode == "scheduled" and stats(raw) == summary, "scheduled summary mismatch")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=ROOT / ".cache/upstream")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path)
    action.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.verify:
        print("Verified", len(verify_run(args.verify)), "cases")
        return
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT):
        parser.error("clean lab checkout required")
    prior = history(QUERIES)
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    for i, receipt in enumerate(prior):
        (out / f"memory-{i}.json").write_bytes(receipt)
    with TemporaryDirectory() as work:
        crate = Path(work) / "owners"
        exe = build(args.upstream, crate)
        observations = [json.loads(row) for row in subprocess.check_output([exe], cwd=crate).splitlines()]
        require(observations == json.loads((ROOT / "experiments/BLK-015/runs/m6-14/observations.json").read_text()),
                "owner trace changed")
        write_json(out / "observations.json", observations)
        write_json(out / "source.json", dict(
            baseline=BASE, lab=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            dirty=False, binary=sha(exe.read_bytes()),
            modules={p.name: sha(p.read_bytes()) for p in sorted((crate / "src").glob("*.rs"))}))
        rows = []
        for shape, pair, first in design():
            trace = inputs(shape, pair)
            args = [exe, "scheduled:" + shape, "baab" if first else "abba",
                    ",".join(map(str, trace["gaps_us"])), *trace["patterns"]]
            row = json.loads(subprocess.check_output(args, cwd=crate, timeout=30))
            rows.append(dict(row, pair=pair, inputs=trace))
            if len(rows) % 45 == 0:
                print(len(rows), "paired processes complete", flush=True)
        (out / "samples.json.gz").write_bytes(gzip.compress(json.dumps(rows).encode(), mtime=0))
        write_json(out / "summary.json", stats(rows))


if __name__ == "__main__":
    main()
