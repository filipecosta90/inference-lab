"""Apply the BLK-015 guarded patch to a second upstream pin and check the CPU index."""

import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from scripts.blk015 import ROOT, sha
from scripts.lazy_owners import build
from scripts.owner_index import TARGET
from scripts.owner_probe import probe
from scripts.verify_blk015 import require

REVISION = "c405fdab9cf131c1b3ef79232086cc304656bf55"
EVIDENCE = ROOT / "experiments/BLK-015/runs/m6-40"


def check(repo):
    original = subprocess.check_output(["git", "-C", repo, "show", f"{REVISION}:{TARGET}"])
    receipt = json.loads((EVIDENCE / "source.json").read_bytes())

    def transform(crate):
        probe(crate)
        path = crate / TARGET
        path.write_bytes(original)
        for name in ("bound.patch", "after-probe.patch"):
            require(sha((crate / name).read_bytes()) == receipt["patches"][name], "patch drift")
            subprocess.run(["git", "apply", "--whitespace=error", name], cwd=crate, check=True)
        changed = path.read_bytes()
        for module, data in (("slots.rs", original), ("guarded.rs", changed)):
            index = data[data.index(b"const L1_HASH_BLK:"):data.index(b"impl PrefixSnapshot {")]
            target = crate / "src" / module
            old = target.read_bytes()
            require(sha(old) == receipt["modules"][module], "unexpected reference index")
            tests = old[old.index(b"#[cfg(test)]"):]
            # Allow the earlier free-page bookkeeping to be reformatted.
            query = b"pub(crate) fn query_owners"
            require(old[old.index(query):-len(tests)] == index[index.index(query):],
                    "upstream query differs from the measured code")
            target.write_bytes(index + tests)
            print(module, sha(index), flush=True)

    with TemporaryDirectory() as work:
        crate = Path(work) / "owners"
        exe = build(repo.resolve(), crate, transform=transform)
        observed = [json.loads(row) for row in subprocess.check_output([exe], cwd=crate).splitlines()]
        require(observed == json.loads((EVIDENCE / "observations.json").read_bytes()),
                "upstream compatibility oracle mismatch")
    print("Verified original and patched CPU indices at", REVISION)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=ROOT / ".cache/upstream")
    check(parser.parse_args().upstream)
