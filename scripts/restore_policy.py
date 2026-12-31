"""Generate L1 selection loops and matching patches for the current upstream."""

import argparse
import difflib
from pathlib import Path
import subprocess

ENGINE = "5bbc02b665ede77d5773009c64afaeedd4565dff"
TARGET = "crates/ds-engine/src/model/prefix_cache.rs"
POLICY = "crates/ds-engine/src/prefix_policy.rs"
POLICIES = ("bounds", "perfect")
SHARED = """    pub(crate) fn shared(self, other: Self) -> usize {
        if self.salt != other.salt {
            return 0;
        }
        longest_common_prefix(self.tokens, other.tokens).min(divergence(self.images, other.images))
    }"""
FILTERED = """    /// Skip snapshots shorter than the minimum useful length before reading tokens.
    pub(crate) fn shared_if_long_enough(self, other: Self, min_len: usize) -> usize {
        if self.salt != other.salt || self.tokens.len() < min_len {
            return 0;
        }
        longest_common_prefix(self.tokens, other.tokens).min(divergence(self.images, other.images))
    }"""
WRAPPER = """    pub(crate) fn shared(self, other: Self) -> usize {
        self.shared_if_long_enough(other, 0)
    }"""


def once(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise ValueError("Unexpected restore source")
    return text.replace(anchor, replacement)


def modify(loop, policy):
    win = "                best_enc_replay = enc_replay;\n"
    if policy == "perfect":
        return once(loop, win, win + """                // Only a longer prefix or an exact tie could improve the selection.
                if is_exact && cand_len == max_strict {
                    break;
                }
""")
    if policy != "bounds":
        raise ValueError("Unknown policy")
    start = "        let mut best_enc_replay = false;\n"
    loop = once(loop, start, start + "        let mut min_candidate_len = 64;\n")
    loop = once(loop, "            let lcp = snap.view().shared(prompt).min(max_strict);",
                """            let lcp = snap
                .view()
                .shared_if_long_enough(prompt, min_candidate_len)
                .min(max_strict);""")
    return once(loop, win, win + """                // Only an exact match can displace an equal-length partial match.
                min_candidate_len = cand_len + usize::from(is_exact);
""")


def emit(src, loop):
    body = "{\n" + loop + "(best_idx, best_len, best_exact, best_enc_replay)\n}\n"
    for policy in ("scan", *POLICIES):
        code = body if policy == "scan" else modify(body, policy)
        (src / f"restore_{policy}.rs").write_text(code)
    # Keep the original shared() method intact for comparison in the same binary.
    policy = src / "prefix_policy.rs"
    policy.write_text(once(policy.read_text(), SHARED, SHARED + "\n\n" + FILTERED))


def patch(repo, policy):
    from scripts.cpu_checks import AUDITED

    def source(rev, path):
        return subprocess.check_output(["git", "-C", repo, "show", f"{rev}:{path}"], text=True)

    def diff(path, before, after):
        return "".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                       fromfile="a/" + path, tofile="b/" + path)).replace("\n \n", "\n\n")

    observed = source(ENGINE, TARGET)
    loop = "".join(source(AUDITED, TARGET).splitlines(True)[2074:2121])
    result = diff(TARGET, observed, once(observed, loop, modify(loop, policy)))
    if policy == "bounds":
        original = source(ENGINE, POLICY)
        if original != source(AUDITED, POLICY):
            raise ValueError("Prefix policy changed")
        result += diff(POLICY, original, once(original, SHARED, WRAPPER + "\n\n" + FILTERED))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("policy", choices=POLICIES)
    parser.add_argument("--upstream", type=Path, default=Path(".cache/upstream"))
    args = parser.parse_args()
    print(patch(args.upstream, args.policy), end="")
