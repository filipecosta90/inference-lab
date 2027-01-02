"""Run CPU module tests from the patched engine in isolation."""
import argparse
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from scripts.single_pass import REVISION, ROOT, SRC


def test(repo):
    with TemporaryDirectory() as work:
        crate = Path(work) / "crates/ds-engine"
        src = crate / "src"
        src.mkdir(parents=True)
        for name in ("Cargo.toml", "Cargo.lock"):
            shutil.copyfile(ROOT / "benchmarks/cpu" / name, crate / name)

        def fetch(path):
            return subprocess.check_output(["git", "-C", repo, "show", f"{REVISION}:crates/{path}"])

        modules = ["image_prefix", "kv_block", "kv_cache", "nums", "prefix_policy"]
        for name in [*modules, "scheduler"]:
            (src / f"{name}.rs").write_bytes(fetch(f"ds-engine/src/{name}.rs"))
        subprocess.run(["git", "apply", "--whitespace=error", SRC / "single-pass.patch"],
                       cwd=work, check=True)
        # Reuse the pinned frontend type and num_tokens, without a CUDA dependency.
        image = fetch("ds-frontend/src/vision.rs").decode().splitlines(keepends=True)
        (src / "lib.rs").write_text(
            "#![allow(dead_code)]\nextern crate self as ds_frontend;\n"
            + "".join(image[20:48]) + "".join(f"mod {name};\n" for name in modules))
        cargo = shutil.which("cargo") or Path.home() / ".cargo/bin/cargo"
        for flags in ([], ["--release"]):
            subprocess.run([cargo, "test", "--lib", "--locked", "--offline", *flags],
                           cwd=crate, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=ROOT / ".cache/upstream")
    test(parser.parse_args().upstream)
