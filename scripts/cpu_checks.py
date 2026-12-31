"""Build isolated CPU tests from pinned engine blobs, without modifying the checkout."""

import argparse
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory

from scripts import restore_policy
from scripts.mxfp4_reference import decode_pair, to_fp32

ROOT = Path(__file__).resolve().parents[1]
# The line ranges below are inclusive and specific to this audited revision.
AUDITED = "d6837b65612825eb0b8615a3a13c9281be8810d4"
ENGINE = "ds-engine/src/"
MODULES = ("image_prefix", "prefix_policy", "kv_block", "kv_cache", "nums",
           "dspark_control", "suffix_draft", "model/cacheslide")
# These two upstream tests include time/scale targets outside the correctness suite.
SKIP = ("suffix_draft::tests::repeated_code_json_edit_lookup_is_under_ten_microseconds",
        "kv_block::tests::intrusive_free_list_scales_o1_at_1m_blocks")


def prepare(checkout, dest):
    pin = json.loads((ROOT / "sources.lock.json").read_text())["upstream"]["revision"]
    if pin != AUDITED:
        raise ValueError("Upstream changed. Re-audit CPU extraction ranges before compiling.")

    def blob(path):
        return subprocess.check_output(
            ["git", "--no-replace-objects", "-C", checkout, "cat-file", "blob", f"{pin}:crates/{path}"],
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
        ).decode()

    def lines(source, first, last):
        return "".join(source.splitlines(keepends=True)[first - 1:last])

    shutil.copytree(ROOT / "benchmarks/cpu", dest, ignore=shutil.ignore_patterns("target"))
    src = dest / "src"
    for module in MODULES:
        (src / Path(module + ".rs").name).write_text(blob(ENGINE + module + ".rs"))
    config = blob("ds-config/src/lib.rs")
    model = blob(ENGINE + "model/mod.rs")
    (src / "types.rs").write_text(
        lines(blob("ds-frontend/src/vision.rs"), 21, 48)
        + "pub mod ds41 {\n" + lines(config, 76, 76) + "}\n"
        + lines(model, 596, 596) + lines(model, 2887, 2887) + lines(model, 3209, 3210)
    )
    paged = blob(ENGINE + "model/paged_kv.rs")
    (src / "pages.rs").write_text(
        lines(blob("ds-cuda/src/lib.rs"), 15, 17)
        + lines(paged, 27, 315)
        + "impl HostPages {\n" + lines(paged, 436, 500) + "}\n"
        + lines(paged, 763, 908) + "}\n"
    )
    prefix = blob(ENGINE + "model/prefix_cache.rs")
    lookup = lines(prefix, 2075, 2121)
    restore_policy.emit(src, lookup)
    if lookup.count("snap.view().shared(prompt)") != 1:
        raise ValueError("Unexpected L1 lookup loop")
    (src / "lookup_loop.rs").write_text(
        "{\n" + lookup.replace("snap.view().shared(prompt)", "shared::<FAST>(snap.view(), prompt)")
        + "(best_idx, best_len, best_exact, best_enc_replay)\n}\n"
    )
    # Portable CPU functions only. Compare the pinned Rust implementation to
    # the lab's independent binary64 decoder rounded to IEEE binary32.
    (src / "scalar.rs").write_text(lines(blob(ENGINE + "model/cpu_mxfp4.rs"), 20, 252))
    with (src / "expected.bin").open("wb") as stream:
        for scale in range(256):
            for nibble in range(16):
                value, _ = decode_pair(nibble, scale, invalid="upstream-zero")
                stream.write(struct.pack("<f", to_fp32(value)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=ROOT / ".cache/upstream")
    parser.add_argument("--offline", action="store_true", help="Require cached Cargo dependencies")
    parser.add_argument("--release", action="store_true", help="Test the optimized build")
    args = parser.parse_args()
    cargo = shutil.which("cargo") or str(Path.home() / ".cargo/bin/cargo")
    if not Path(cargo).is_file():
        parser.error("Cargo is required. Install a stable Rust toolchain supporting edition 2024.")
    with TemporaryDirectory(prefix="inference-lab-") as work:
        crate = Path(work) / "cpu"
        try:
            prepare(args.upstream, crate)
        except subprocess.CalledProcessError:
            parser.error(f"Cannot read pinned engine blobs at {args.upstream}. See benchmarks/cpu/README.md")
        print(f"Engine {AUDITED} | CPU tests with simulated transfers", flush=True)
        cmd = [cargo, "test", "--lib", "--locked"]
        if args.offline:
            cmd.append("--offline")
        if args.release:
            cmd.append("--release")
        result = subprocess.run(cmd + ["--", "--skip", SKIP[0], "--skip", SKIP[1]], cwd=crate)
        raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
