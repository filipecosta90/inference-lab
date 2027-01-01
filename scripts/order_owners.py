"""BLK-015. Compare same-code controls and mirrored four-arm bursts under load."""

import argparse
import gzip
import json
from pathlib import Path
from random import Random
from statistics import median
import subprocess
from tempfile import TemporaryDirectory

from scripts.blk015 import ROOT, history, sha, write_json
from scripts.burst_owners import PREVIOUS, SHAPE
from scripts.lazy_owners import BASE, build, verified_samples
from scripts.placement_owners import pressure
from scripts.scheduled_owners import inputs, metrics
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU burst lazy hashing same arm order startup penalty competing tasks",
    "BLK-015 paired ABBA BAAB writer performance regressions placement controls",
)


def four_arms(crate):
    path = crate / "src/scheduled.rs"
    s = path.read_text()
    old = "for arm in [usize::from(reverse), 1 - usize::from(reverse)] {"
    require(old in s and s.count("println!") == 1, "arm loop changed")
    s = s.replace(old, """
        assert!(!reverse && matches!(shape, "EEEE" | "LLLL" | "ELLE" | "LEEL"));
        for code in shape.bytes() {
            let arm = usize::from(code == b'L');""")
    s = s[:s.index("    println!")] + r'''    println!(r#"{{"order":"{shape}","runs":[{}]}}"#, runs.join(","));
}
'''
    path.write_text(s)


def design():
    rng = Random(20)
    for _ in range(2):
        cases = [(load, seed, order) for load in (0, 2) for seed in range(10)
                 for order in ("EEEE", "LLLL", "ELLE", "LEEL")]
        rng.shuffle(cases)
        yield from cases


def summarize(row, load, seed, order):
    work = inputs(SHAPE, seed)
    require((row["load"], row["seed"], row["order"], row["inputs"]) == (load, seed, order, work)
            and [run["arm"] for run in row["runs"]] == [int(x == "L") for x in order],
            "incorrect arm sequence")
    arms = [metrics(work, run) for run in row["runs"]]
    result = dict(load=load, seed=seed, order=order)
    for metric in ("response_p95_us", "service_p95_us", "reads_per_s", "queued_pct"):
        result[metric] = [a[metric] for a in arms]
    p = result["response_p95_us"]
    result["first_over_second"] = p[0] / p[1]
    result["first_over_last"] = p[0] / p[3]
    if order in ("ELLE", "LEEL"):
        outer, inner = median(p[::3]), median(p[1:3])
        result["eager_over_lazy"] = outer / inner if order == "ELLE" else inner / outer
    return result


def stats(rows, source):
    modules = json.loads((PREVIOUS / "source.json").read_text())["modules"]
    require({k for k in modules if modules[k] != source["modules"][k]} == {"scheduled.rs"},
            "index changed")
    return [summarize(row, *case) for row, case in zip(rows, design(), strict=True)]


def verify_run(folder):
    raw, mode, summary = verified_samples(folder)
    source = json.loads((folder / "source.json").read_text())
    require(mode == "order" and stats(raw, source) == summary, "order summary mismatch")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=ROOT / ".cache/upstream")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path)
    action.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.verify:
        print("Verified", len(verify_run(args.verify)), "four-arm processes")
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
        crate = Path(work) / "owners"
        exe = build(args.upstream, crate, transform=four_arms)
        observed = [json.loads(row) for row in subprocess.check_output([exe], cwd=crate).splitlines()]
        require(observed == json.loads((PREVIOUS / "observations.json").read_text()), "oracle mismatch")
        write_json(out / "observations.json", observed)
        source = dict(baseline=BASE, dirty=False, binary=sha(exe.read_bytes()),
                      lab=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                      modules={p.name: sha(p.read_bytes()) for p in (crate / "src").glob("*.rs")})
        write_json(out / "source.json", source)
        for load, seed, order in design():
            trace = inputs(SHAPE, seed)
            cmd = [exe, "scheduled:" + order, "abba", ",".join(map(str, trace["gaps_us"])), *trace["patterns"]]
            with pressure(load):
                row = json.loads(subprocess.check_output(cmd, timeout=4, cwd=crate))
            rows.append(dict(row, inputs=trace, load=load, seed=seed))
            if len(rows) % 40 == 0:
                print(len(rows), "four-arm processes complete", flush=True)
    data = json.dumps(rows, separators=(",", ":")).encode()
    (out / "samples.json.gz").write_bytes(gzip.compress(data, mtime=0))
    write_json(out / "summary.json", stats(rows, source))


if __name__ == "__main__":
    main()
