"""Resumable CPU-only runs of the scheduled owner benchmark."""

import argparse
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time

from scripts.blk015 import ROOT, history, sha, write_json
from scripts.lazy_owners import BASE, build
from scripts.verify_blk015 import require


def encode(value):
    return json.dumps(value, separators=(",", ":"), allow_nan=False).encode()


def execute(description, queries, patches, transform, cases, verify, analyze):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--upstream", type=Path, default=ROOT / ".cache/upstream")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path)
    action.add_argument("--verify", type=Path)
    parser.add_argument("--resume", action="store_true", help="reuse completed trials after interruption")
    args = parser.parse_args()
    if args.verify:
        print("Verified", len(verify(args.verify)), "cases")
        return
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT):
        parser.error("clean lab checkout required")
    prior = history(queries)
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=args.resume)
    pending = out / "trials"
    pending.mkdir(exist_ok=args.resume)
    require(not (out / "summary.json").exists(), "run already complete")
    for i, receipt in enumerate(prior):
        path = out / f"memory-{i}.json"
        if path.exists():
            require(json.loads(path.read_bytes()) == json.loads(receipt), "changed history")
        else:
            path.write_bytes(receipt)
    with TemporaryDirectory() as work:
        crate = Path(work) / "owners"
        exe = build(args.upstream, crate, transform=transform)
        observed = [json.loads(row) for row in subprocess.check_output([exe], cwd=crate).splitlines()]
        require(observed == json.loads((ROOT / "experiments/BLK-015/runs/m6-14/observations.json").read_text()),
                "owner oracle changed")
        source = dict(baseline=BASE, dirty=False, binary=sha(exe.read_bytes()),
                      lab=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                      modules={p.name: sha(p.read_bytes()) for p in (crate / "src").glob("*.rs")},
                      patches={name: sha((crate / name).read_bytes()) for name in patches})
        for name, value in (("observations.json", observed), ("source.json", source)):
            path = out / name
            if path.exists():
                require(json.loads(path.read_bytes()) == value, "changed build or oracle")
            else:
                write_json(path, value)
        plan = list(cases())
        paths = []
        for i, (shape, load, seed, order, trace, config) in enumerate(plan):
            require(load == 0, "campaign supports native scheduler only")
            path = pending / f"{i:05}.json.gz"
            paths.append(path)
            if path.exists():
                continue
            gaps = trace["gaps_us"] * 5
            cmd = [exe, "scheduled:" + order, "abba", *config, ",".join(map(str, gaps)), *trace["patterns"]]
            started = datetime.now(timezone.utc).isoformat()
            clock = time.monotonic_ns()
            row = json.loads(subprocess.check_output(cmd, timeout=30 + 2 * len(order) * sum(gaps) / 1e6,
                                                     cwd=crate))
            row.update(inputs=trace, shape=shape, load=load, seed=seed, started=started,
                       elapsed_ns=time.monotonic_ns() - clock)
            require(row["order"] == order and [r["arm"] for r in row["runs"]] == list(order),
                    "wrong arm sequence")
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(gzip.compress(encode(row), compresslevel=2, mtime=0))
            tmp.replace(path)
            if i == 0 or (i + 1) % 12 == 0 or i + 1 == len(plan):
                print(started, i + 1, "/", len(plan), "processes complete", flush=True)

    def records():
        for path in paths:
            yield gzip.decompress(path.read_bytes())

    summary = analyze(json.loads(row) for row in records())
    with gzip.GzipFile(filename=str(out / "samples.json.gz"), mode="wb", mtime=0, compresslevel=5) as data:
        data.write(b"[")
        for i, row in enumerate(records()):
            if i:
                data.write(b",\n")
            data.write(row)
        data.write(b"]")
    write_json(out / "summary.json", summary)
