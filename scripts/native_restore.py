"""Compile the upstream L1 selector and its regression tests with real snapshot types."""

from pathlib import Path
import shutil
import subprocess
import tempfile

from scripts.check_restore_patches import prepare_current
from scripts.cpu_checks import ROOT
from scripts.restore_policy import ENGINE, POLICY, TARGET, once

BASE = "4f17b09e5ca332d73021011e1f59ea0d8cdef710"
CANDIDATE = "fc561d1fa29fb71ba507c8927b7a9fdef92efe3d"


def prepare_native(repo, crate):
    def source(rev, path):
        return subprocess.check_output(["git", "-C", repo, "show", f"{rev}:{path}"], text=True)

    prepare_current(repo, crate)
    src = crate / "src"
    model_path = "crates/ds-engine/src/model/mod.rs"
    for path in (model_path, "crates/ds-engine/src/image_prefix.rs", "crates/ds-config/src/lib.rs"):
        if source(BASE, path) != source(ENGINE, path):
            raise ValueError(f"Recheck extraction of {path}")
    if source(BASE, TARGET) != source(ENGINE, TARGET):
        raise ValueError("Recheck baseline selector")
    (src / "prefix_policy.rs").write_text(source(BASE, POLICY))
    model = source(BASE, model_path)
    candidate = source(CANDIDATE, TARGET)
    body = (src / "restore_scan.rs").read_text()
    baseline = """fn scan(snapshots: &[PrefixSnapshot], prompt: PrefixView<'_>) -> Decision {
    let prompt_tokens = prompt.tokens;
""" + body.replace("self.prefix_cache", "snapshots") + "}\n"
    # Both functions receive identical slices. The old inline loop is wrapped
    # only to expose the same indirect call boundary as the new function.
    native = """use super::*;
use std::sync::Arc;
use crate::prefix_policy::PrefixSnapshotKind;
"""
    for name in ("WindowBlock", "PrefixSnapshot"):
        start = model.index(f"struct {name} {{")
        native += model[start:model.index("\n}", start) + 2] + "\n"
    native += candidate[candidate.index("impl PrefixSnapshot {"):
                        candidate.index("/// Owned Grace RAM buffers")]
    native += baseline
    native += candidate[candidate.index("    fn text_snapshot("):
                        candidate.index("    /// Build a deterministic synthetic bounce")]
    native += """
fn materialize(s: Snapshot) -> PrefixSnapshot {
    let block = Arc::new(WindowBlock { window_kv: vec![], mtp_window_kv: None, approx_bytes: 0 });
    PrefixSnapshot {
        prefix_tokens: s.prefix_tokens,
        prefix_images: s.images,
        cache_salt: s.salt.map(str::to_owned),
        window_blocks: vec![block; s.window_blocks.len()],
        ..text_snapshot(0)
    }
}
"""
    fixture = src / "lookup/prune/occupancy.rs"
    code = fixture.read_text()
    start = code.index("    let cache = Cache {")
    stop = code.index("    let tenant =", start)
    code = code[:start] + """    let cache: Vec<_> = state.slots.into_iter().map(materialize).collect();
""" + code[stop:]
    code = once(code, "cache.scan(prompt)", "scan(&cache, prompt)")
    code = once(code, "cache.winner(prompt)", "select_l1_prefix(&cache, prompt)")
    code = once(code, "fn(&Cache,", "fn(&[PrefixSnapshot],")
    code = code.replace("Cache::scan", "scan").replace("Cache::winner", "select_l1_prefix")
    fixture.write_text(once(code, "\nuse super::*;\n", "\n" + native))
    return BASE


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        crate = Path(work) / "cpu"
        prepare_native(ROOT / ".cache/upstream", crate)
        cargo = shutil.which("cargo") or Path.home() / ".cargo/bin/cargo"
        subprocess.run([cargo, "test", "--lib", "--release", "--offline", "--locked", "--",
                        "lookup::prune", "prefix_policy::tests"], cwd=crate, check=True)


def prepare_balanced(repo, crate):
    """Use alternating AB and BA batches without changing either selector."""
    revision = prepare_native(repo, crate)
    path = crate / "src/lookup/prune/occupancy.rs"
    source = once(path.read_text(), '"ab" | "ba" | "ax" | "xa"', '"abba" | "baab" | "axxa" | "xaax"')
    path.write_text(once(source, 'for j in [first, 1 - first] {',
                         'let leading = first ^ (i % 2);\n            for j in [leading, 1 - leading] {'))
    return revision
