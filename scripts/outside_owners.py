"""BLK-015. Hash outside the read lock after the original first-block miss check."""

from itertools import permutations
import json
from random import Random
import subprocess

from scripts.blk015 import ROOT, sha
from scripts.lazy_owners import verified_samples
from scripts.owner_index import TARGET
from scripts.scheduled_owners import inputs
from scripts.stress_owners import CASES
from scripts.sustained_owners import execute, phases, summarize
from scripts.verify_blk015 import require

QUERIES = (
    "BLK-015 Apple M6 CPU query_owners outside lock hashing two pass fast miss lazy regressions",
    "BLK-015 writer cost immutable snapshot short misses reader throughput slot eviction failures",
)
PATCHES = ("two-pass.patch", "batched.patch", "outside-harness.patch", "outside_tests.rs")
EXTRA = ("early", "deep", "loaded")


def outside(crate):
    """Build both patches independently from the lazy baseline."""
    prepare(crate, ("two-pass", "batched"))


def prepare(crate, names, extra_tests=""):
    path = crate / TARGET
    original = path.read_text()
    subprocess.run(["git", "apply", "--whitespace=error", "outside-harness.patch"], cwd=crate, check=True)
    for file in ("main.rs", "scheduled.rs"):
        entry = crate / "src" / file
        text = entry.read_text()
        for old, new in zip(("two-pass", "batched"), names, strict=True):
            text = text.replace(old.replace("-", "_"), new.replace("-", "_"))
            text = text.replace("'" + old[0].upper() + "'", "'" + new[0].upper() + "'")
        entry.write_text(text)
    for name in names:
        path.write_text(original)
        subprocess.run(["git", "apply", "--whitespace=error", name + ".patch"], cwd=crate, check=True)
        s = path.read_text()
        index = s[s.index("const L1_HASH_BLK:"):s.index("impl PrefixSnapshot {")]
        first = "        drop(entries);"
        require(index.count(first) == 1, "missing initial unlock")
        for marker in (first, "            drop(current);"):
            index = index.replace(marker, marker + "\n        #[cfg(test)] tests::unlocked(self);")
        tests = s[s.index("    #[test]\n    fn l1_owners_extend"):
                  s.index("    #[test]\n    fn l1_owners_follow")]
        target = crate / "src" / (name.replace("-", "_") + ".rs")
        target.write_text(index + '#[cfg(test)]\nmod tests {\ninclude!("../outside_tests.rs");\n'
                          + extra_tests + tests + "}\n")
    path.write_text(original)


def cases(codes="LTB"):
    rng = Random(23)
    for rep in range(2):
        batch = []
        for name in (*CASES, *EXTRA):
            readers, *config = CASES.get(name, CASES["long-read"])
            load = 2 if name == "loaded" else 0
            if load:
                readers = 1
            orders = list(permutations(codes))
            rng.shuffle(orders)
            for i, order in enumerate(orders):
                seed = 6 * rep + i
                shape = f"burst-equal-{readers}" if readers else "burst-idle-0"
                work = dict(inputs(shape, seed), config=config)
                if name in ("early", "deep"):
                    work["patterns"] = [("0" if name == "early" else "4") * 100] * readers
                batch.append((name, load, seed, "".join(order), work, [",".join(map(str, config))]))
        rng.shuffle(batch)
        yield from batch


def stats(rows, codes="LTB", comparisons=None, *, design=cases):
    groups = {}
    for row, (name, load, seed, order, work, _) in zip(rows, design(codes), strict=True):
        require((row["shape"], row["load"], row["seed"], row["order"], row["inputs"])
                == (name, load, seed, order, work)
                and [r["arm"] for r in row["runs"]] == list(order), "wrong workload or order")
        arms = {r["arm"]: phases(work, r) for r in row["runs"]}
        groups.setdefault(name, []).append(dict(seed=seed, order=order, **arms))
    return summarize(groups, codes, comparisons or tuple("L" + x for x in codes[1:]))


def verify_run(folder):
    raw, mode, summary = verified_samples(folder)
    source = json.loads((folder / "source.json").read_text())
    for name in PATCHES:
        require(source["patches"][name] == sha((ROOT / "benchmarks/cpu-owners" / name).read_bytes()),
                "incorrect implementation or harness patch")
    require(mode == "outside" and stats(raw) == summary, "outside summary mismatch")
    return summary


if __name__ == "__main__":
    execute(__doc__, QUERIES, PATCHES, outside, cases, verify_run, stats)
