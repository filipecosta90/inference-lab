"""Generate and validate the stateless BLK-015 patch in a temporary pinned source tree."""

import argparse
import difflib
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from textwrap import indent

from scripts.cpu_checks import AUDITED, ENGINE, ROOT, SKIP, prepare

TARGET = Path("crates") / ENGINE / "prefix_policy.rs"
SOURCE = ROOT / "benchmarks/cpu/src/eviction/common.rs"


def generate(original, function, tests=None):
    start = original.index("/// Compute the longest strictly shorter")
    end = original.index("/// Minimal view of one active sequence", start)
    if original[start:end].count("pub fn ") != 1:
        raise ValueError("Unexpected upstream policy region")
    updated = original[:start] + function.rstrip() + "\n\n" + original[end:]
    if tests:
        anchor = "    #[test]\n    fn compute_shorter_ancestors_isolates_salts()"
        if updated.count(anchor) != 1:
            raise ValueError("Unexpected upstream policy test location")
        updated = updated.replace(anchor, indent(tests.rstrip(), "    ") + "\n\n" + anchor)
    patch = "".join(difflib.unified_diff(
        original.splitlines(True), updated.splitlines(True),
        fromfile=f"a/{TARGET}", tofile=f"b/{TARGET}",
    ))
    # Empty context lines can omit the space prefix. Keep the patch whitespace-clean in Git.
    return patch.replace("\n \n", "\n\n"), updated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=ROOT / ".cache/upstream")
    parser.add_argument("--output", type=Path, help="Optional new patch file")
    parser.add_argument("--test", action="store_true", help="Run release CPU tests with patched policy")
    parser.add_argument("--with-tests", action="store_true", help="Include the upstream regression test")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="prefix-policy-") as work:
        root = Path(work)
        crate = root / "cpu"
        prepare(args.upstream, crate)
        policy = crate / "src/prefix_policy.rs"
        target = root / TARGET
        target.parent.mkdir(parents=True)
        shutil.copyfile(policy, target)
        tests = SOURCE.with_name("policy_tests.rs").read_text() if args.with_tests else None
        diff, updated = generate(policy.read_text(), SOURCE.read_text(), tests)
        for options in (["--check"], []):
            subprocess.run(["git", "apply", *options, "--whitespace=error", "-"],
                           cwd=root, input=diff, text=True, check=True)
        if target.read_text() != updated:
            raise ValueError("Applied patch differs from measured implementation")
        print(f"Verified BLK-015 patch against {AUDITED}", flush=True)
        if args.test:
            # Exercise the actual policy at the extracted model call sites.
            # Run the unmodified harness separately for differential coverage.
            shutil.copyfile(target, policy)
            cargo = shutil.which("cargo") or str(Path.home() / ".cargo/bin/cargo")
            subprocess.run([cargo, "test", "--lib", "--release", "--locked", "--offline",
                            "--", "--skip", SKIP[0], "--skip", SKIP[1]], cwd=crate, check=True)
        if args.output:
            with args.output.open("x") as f:
                f.write(diff)


if __name__ == "__main__":
    main()
