"""Generate the same L1 selection loop for CPU tests and an upstream patch."""

import argparse
import difflib
from pathlib import Path
import subprocess

ENGINE = "5bbc02b665ede77d5773009c64afaeedd4565dff"
TARGET = "crates/ds-engine/src/model/prefix_cache.rs"
BOUNDS = """            let view = snap.view();
            if view.salt != prompt.salt || slen < min_candidate_len {
                continue;
            }
"""
PERFECT = """                // No longer strict prefix is possible. An exact tie keeps the first slot.
                if is_exact && cand_len == max_strict {
                    break;
                }
"""
POLICIES = {"bounds": ("            let slen = snap.prefix_tokens.len();\n", BOUNDS),
            "perfect": ("                best_enc_replay = enc_replay;\n", PERFECT)}


def modify(loop, policy):
    if policy == "bounds":
        start = "        let mut best_enc_replay = false;\n"
        win = "                best_enc_replay = enc_replay;\n"
        if loop.count(start) != 1 or loop.count(win) != 1:
            raise ValueError("Unexpected restore state")
        loop = loop.replace("snap.view().shared(prompt)", "view.shared(prompt)")
        loop = loop.replace(start, start + "        let mut min_candidate_len = 64;\n")
        loop = loop.replace(win, win + """                // Only an exact match can displace an equal-length partial match.
                min_candidate_len = cand_len + usize::from(is_exact);
""")
    anchor, addition = POLICIES[policy]
    if loop.count(anchor) != 1:
        raise ValueError("Unexpected restore loop")
    return loop.replace(anchor, anchor + addition)


def emit(src, loop):
    body = "{\n" + loop + "(best_idx, best_len, best_exact, best_enc_replay)\n}\n"
    for policy in ("scan", *POLICIES):
        code = body if policy == "scan" else modify(body, policy)
        (src / f"restore_{policy}.rs").write_text(code)


def patch(repo, policy):
    def source(rev):
        return subprocess.check_output(["git", "-C", repo, "show", f"{rev}:{TARGET}"], text=True)

    from scripts.cpu_checks import AUDITED
    observed = source(ENGINE)
    loop = "".join(source(AUDITED).splitlines(True)[2074:2121])
    if observed.count(loop) != 1:
        raise ValueError("Current engine selection differs from the measured loop")
    candidate = observed.replace(loop, modify(loop, policy))
    return "".join(difflib.unified_diff(observed.splitlines(True), candidate.splitlines(True),
                                       fromfile="a/" + TARGET, tofile="b/" + TARGET)).replace("\n \n", "\n\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("policy", choices=POLICIES)
    parser.add_argument("--upstream", type=Path, default=Path(".cache/upstream"))
    args = parser.parse_args()
    print(patch(args.upstream, args.policy), end="")
