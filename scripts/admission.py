"""BLK-015. Compile the pinned scheduler admission and paged allocator on CPU."""

import argparse
import gzip
from itertools import permutations
import json
from pathlib import Path
from random import Random
import shutil
from statistics import median
import subprocess
from tempfile import TemporaryDirectory

from scripts.blk015 import ROOT, history, sha, write_json
from scripts.check_owner_probe import REVISION
from scripts.owner_index import TARGET
from scripts.validate_manifest import validate
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU scheduler admission rank selection guarded hash reuse mixed prefix owner hits slots",
    "BLK-015 multi-rank admission KV rebalancing batch affinity misses writer p95 calibration failures",
)
OWNER = ROOT / "benchmarks/cpu-owners"
SRC = ROOT / "benchmarks/cpu-admission"
VARIANTS = {"E": (), "H": ("after-probe.patch",), "B": ("bound.patch",),
            "G": ("bound.patch", "after-probe.patch")}
CASES = ("balanced", "n64", "n128", "n129", "n192", "n193", "n513", "n8192", "n8193", "n32769",
         "competing", "partial", "unavailable", "overload", "lowkv", "last", "cold", "warm", "images", "single")
BATCH = 32


def build(repo, crate, *, extension=None):
    src = crate / "src"
    src.mkdir(parents=True)
    for name in ("Cargo.toml", "Cargo.lock", "bound_tests.rs"):
        shutil.copyfile(OWNER / name, crate / name)
    sources = {}

    def fetch(name):
        data = subprocess.check_output(["git", "-C", repo, "show",
                                        f"{REVISION}:crates/ds-engine/src/{name}.rs"])
        sources[name] = sha(data)
        return data.decode()

    def part(text, start, end):
        return "".join(text.splitlines(keepends=True)[start - 1:end])

    # Exact line ranges are tied to REVISION. The checkout is never modified.
    scheduler = fetch("scheduler")
    upstream = fetch("model/prefix_cache")
    path = crate / TARGET
    path.parent.mkdir(parents=True)
    for label, patches in VARIANTS.items():
        path.write_text(upstream)
        for patch in patches:
            subprocess.run(["git", "apply", "--whitespace=error", OWNER / patch], cwd=crate, check=True)
        text = path.read_text()
        index = text[text.index("const L1_HASH_BLK:"):text.index("impl PrefixSnapshot {")]
        (src / f"{label.lower()}.rs").write_text(
            index + '#[cfg(test)] mod tests { include!("../bound_tests.rs"); }\n')
    for name in ("nums", "kv_cache", "kv_block"):
        (src / (name + ".rs")).write_text(fetch(name).split("#[cfg(test)]\nmod tests {")[0])
    image = fetch("image_prefix")
    (src / "image_prefix.rs").write_text(part(image, 10, 14) + part(image, 72, 78)
                                       + "pub fn fixture(id:u64)->ImageSpan { ImageSpan{start:1,id} }\n")
    (src / "prefix_policy.rs").write_text("use crate::image_prefix::ImageSpan;\n"
                                        + part(fetch("prefix_policy"), 117, 125))
    dependencies = [(237, 247), (273, 298), (322, 336), (5192, 5314), (5351, 5370)]
    (src / "helpers.rs").write_text("".join(part(scheduler, *interval) for interval in dependencies))
    # Const CHECK is false for timing. Branch annotations are used only by the oracle.
    annotations = {
        5569: "observed = l1_owners;",
        5604: "branch = PIN;",
        5610: "branch = if !kv_ok { LOW_KV } else { LOAD };",
        5632: "branch = AFFINITY;",
        5636: "branch = COLD;",
        5648: "chosen = chosen_rank;",
    }
    selection = "".join((f"if CHECK {{ {annotations[n]} }}\n" if n in annotations else "")
                        + part(scheduler, n, n) for n in range(5557, 5674))
    setup = part(scheduler, 5441, 5494).replace("super::model::Gb300ModelRunner::", "I::")
    fragments = {"CLASSIFY": part(scheduler, 5389, 5436).replace("return;", "return 0;"), "SETUP": setup,
                 "LOOP": part(scheduler, 5495, 5505), "KV": part(scheduler, 5506, 5556),
                 "SELECT": selection, "FINISH": part(scheduler, 5749, 5755)}
    template = (SRC / "main.rs").read_text()
    for name, fragment in fragments.items():
        marker = f"// INSERT {name}"
        require(template.count(marker) == 1, "bad scheduler insertion")
        template = template.replace(marker, fragment)
    (src / "main.rs").write_text(template)
    for name in ("fixtures.rs", "oracle.rs"):
        shutil.copyfile(SRC / name, src / name)
    extra = extension(crate) if extension else ()
    cargo = shutil.which("cargo") or Path.home() / ".cargo/bin/cargo"
    for cmd in ("test", "build"):
        subprocess.run([cargo, cmd, "--release", "--offline", "--locked"], cwd=crate, check=True)
    exe = crate / "target/release/inference-lab-owners"
    return exe, dict(upstream=REVISION, sources=sources, binary=sha(exe.read_bytes()),
                     modules={p.name: sha(p.read_bytes()) for p in src.glob("*.rs")},
                     inputs={str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in
                             [*extra, *SRC.glob("*.rs"), *(OWNER / f for f in (*VARIANTS["G"],
                               "bound_tests.rs", "Cargo.toml", "Cargo.lock"))]})


def design(winner=None):
    rng = Random(42 if winner is None else 420)
    orders = list(permutations("EHBG" if winner is None else "EC" + winner + alias(winner)))
    rng.shuffle(orders)
    for i, order in enumerate(orders):
        seed = 4200 + i
        if winner is None:
            names = list(CASES)
            rng.shuffle(names)
            control = "".join("ECDF"["EHBG".index(x)] for x in order)
            trials = [(seed, "".join(order), 0, names), (seed, control, 0, names)]
        else:
            trials = [(seed, "".join(order), period, ["balanced", "n193"]) for period in (1000, 200)]
        rng.shuffle(trials)
        yield from trials


def alias(label):
    return {"H": "I", "B": "J", "G": "A"}[label]


def distribution(xs):
    require(len(xs) == 24 and all(x > 0 for x in xs), "wrong repetition count")
    ordered = sorted(xs)
    return dict(median=median(xs), bounds=[ordered[1], ordered[-2]], wins=sum(x < 1 for x in xs))


def metrics(row, values):
    period = row["period"]
    if period == 0:
        n = 4 if row["case"] in ("n8192", "n8193", "n32769") else 96
        require(len(values) == n and all(type(t) is int and t > 0 for t in values), "bad batch timings")
        return {"ns": median(values) / BATCH}
    count, nanos, elapsed, writes = values
    require(all(type(v) is int and v > 0 for v in (count, nanos, elapsed))
            and nanos <= elapsed and len(writes) == 512, "invalid scheduled trial")
    responses = []
    end = 0
    for i, (lag, service) in enumerate(writes, 1):
        due = i * period * 1000
        require(type(lag) is int and lag >= 0 and due + lag >= end
                and type(service) is int and service > 0, "invalid writer FIFO")
        end = due + lag + service
        responses.append(lag + service)
    # Nearest rank over the last 384 deadlines.
    return dict(ns=nanos / (count * BATCH), writer_us=sorted(responses[128:])[364] / 1000)


def analyze(samples, winner=None):
    groups, paths = {}, {}
    for trial, (seed, order, period, names) in zip(samples, design(winner), strict=True):
        modes = [True] if period else [seed % 2 == 0, seed % 2 == 1]
        cases = [(name, kv) for name in names for kv in modes]
        for row, (name, kv) in zip(trial, cases, strict=True):
            require((row["case"], row["seed"], row["period"], row["kv"], "".join(row["runs"]))
                    == (name, seed, period, kv, order), "changed workload, order or seed")
            c = row["counts"]
            require(len(c) == 6 and all(type(x) is int and x >= 0 for x in c)
                    and sum(c) == BATCH and paths.setdefault((name, seed), c) == c, "bad branch counts")
            mode = (str(1000000 // period) if period else "admit" if kv else "route")
            if not period and "C" in order:
                mode += "-control"
            key = mode + "/" + name
            groups.setdefault(key, []).append({k: metrics(row, v) for k, v in row["runs"].items()})
    results = {}
    for name, trials in groups.items():
        result = {}
        for metric in trials[0]["E"]:
            arms = {k: median(t[k][metric] for t in trials) for k in sorted(trials[0])}
            pairs = [(k, "E") for k in arms if k != "E"]
            if winner:
                pairs.extend([(alias(winner), "C"), (alias(winner), winner)])
            result[metric] = dict(arms=arms, ratios={
                x+y: distribution([t[x][metric]/t[y][metric] for t in trials]) for x, y in pairs
            })
        results[name] = result
    branches = {name: [sum(counts[j] for (case, _), counts in paths.items() if case == name)
                       for j in range(6)] for name in names}
    return dict(results=results, branches=branches)


def select(fixed):
    ratios = fixed["results"]["route/balanced"]["ns"]["ratios"]
    return min("HBG", key=lambda a: ratios[a+"E"]["median"])


def summarize(fixed, scheduled):
    first = analyze(fixed)
    winner = select(first)
    second = analyze(scheduled, winner)
    for name, counts in second["branches"].items():
        require(counts == first["branches"][name], "scheduled oracle mismatch")
    return dict(selected=winner, fixed=first, scheduled=second)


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
    raw = json.loads(gzip.decompress((folder / "samples.json.gz").read_bytes()))
    result = summarize(raw["fixed"], raw["scheduled"])
    require(result == read("summary.json") and result["fixed"]["branches"] == read("branches.json"),
            "summary differs from raw samples")
    print("Verified", len(result["fixed"]["results"]), "fixed and calibration groups,",
          len(result["scheduled"]["results"]), "scheduled groups, selected", result["selected"])


def run(repo, out):
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT):
        raise ValueError("clean lab checkout required")
    prior = history(QUERIES)
    out.mkdir(parents=True, exist_ok=False)
    for i, data in enumerate(prior):
        (out / f"memory-{i}.json").write_bytes(data)
    with TemporaryDirectory() as work:
        exe, receipt = build(repo, Path(work) / "owners")
        receipt["lab"] = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        write_json(out / "source.json", receipt)

        def collect(winner=None):
            rows = []
            for i, (seed, order, period, names) in enumerate(design(winner)):
                data = subprocess.check_output([exe, str(seed), order, str(period), *names], timeout=90)
                rows.append([json.loads(line) for line in data.splitlines()])
                if (i + 1) % 8 == 0:
                    print("scheduled" if winner else "fixed", i+1, "/ 48", flush=True)
            return rows

        fixed = collect()
        winner = select(analyze(fixed))
        print("Selected for scheduled writes", winner, flush=True)
        scheduled = collect(winner)
    raw = json.dumps(dict(fixed=fixed, scheduled=scheduled), separators=(",", ":")).encode()
    (out / "samples.json.gz").write_bytes(gzip.compress(raw, mtime=0))
    summary = summarize(fixed, scheduled)
    write_json(out / "summary.json", summary)
    write_json(out / "branches.json", summary["fixed"]["branches"])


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
