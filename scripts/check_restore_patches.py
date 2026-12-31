"""Apply the three BLK-015 patches separately and check the CPU code against the harness."""

from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from scripts.cpu_checks import ROOT, prepare
from scripts.restore_policy import ENGINE, POLICIES, POLICY, TARGET, once, patch


def prepare_current(repo, crate):
    prepare(repo, crate)
    src = crate / "src"
    # The selection loop is unchanged, but upstream reduced the tail ring.
    # Test that version separately without rewriting the original timing fixtures.
    types = src / "types.rs"
    ring = "pub const WINDOW_RING_CAP: usize = 192;"
    model = subprocess.check_output(
        ["git", "-C", repo, "show", f"{ENGINE}:crates/ds-engine/src/model/mod.rs"], text=True)
    if ring not in model.splitlines() or "const PREFIX_WIN_BLOCK: usize = 128;" not in model:
        raise ValueError("Recheck upstream window geometry")
    types.write_text(once(types.read_text(), "pub const WINDOW_RING_CAP: usize = 256;", ring))
    # Verify the exact restore loop and both selector dependencies at this revision.
    patch(repo, "winner")
    for module in ("image_prefix.rs", "prefix_policy.rs"):
        original = subprocess.check_output(
            ["git", "-C", repo, "show", f"{ENGINE}:crates/ds-engine/src/{module}"])
        if original != (src / module).read_bytes():
            raise ValueError(f"Recheck {module}")
    return ENGINE


def check_patches(repo):
    runs = ROOT / "experiments/BLK-015/runs"
    with TemporaryDirectory(prefix="restore-") as work:
        root = Path(work)
        crate = root / "cpu"
        prepare_current(repo, crate)
        src = crate / "src"
        for policy in (*POLICIES, "winner"):
            folder = runs / ("m6-08" if policy == "winner" else "m6-07")
            diff = (folder / f"{policy}.patch").read_text()
            if patch(repo, policy) != diff:
                raise ValueError(f"{policy} patch changed")
            tree = root / policy
            for path in (TARGET, POLICY):
                target = tree / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(subprocess.check_output(
                    ["git", "-C", repo, "show", f"{ENGINE}:{path}"]))
            subprocess.run(["git", "apply", "--whitespace=error", "-"], cwd=tree,
                           input=diff, text=True, check=True)
            generated = (src / f"restore_{policy}.rs").read_text()
            body = generated.removeprefix("{\n").removesuffix(
                "(best_idx, best_len, best_exact, best_enc_replay)\n}\n")
            if (tree / TARGET).read_text().count(body) != 1:
                raise ValueError(f"{policy} selector differs from the measured code")
            if policy == "bounds":
                # Compile the upstream helper, wrapper and regression test in place
                # of the isolated helper used to keep timing arms independent.
                shutil.copyfile(tree / POLICY, src / "prefix_policy.rs")
                (src / "restore_helper.rs").write_text("")
            print(f"Verified {policy} against {ENGINE}", flush=True)
        cargo = shutil.which("cargo") or Path.home() / ".cargo/bin/cargo"
        subprocess.run([cargo, "test", "--lib", "--release", "--offline", "--locked",
                        "--", "lookup::prune", "prefix_policy::tests"], cwd=crate, check=True)


if __name__ == "__main__":
    check_patches(ROOT / ".cache/upstream")
