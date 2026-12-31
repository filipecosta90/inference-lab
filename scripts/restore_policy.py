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
WRAPPER = """    #[inline]
    pub(crate) fn shared(self, other: Self) -> usize {
        self.shared_if_long_enough(other, 0)
    }"""


TEST = """    #[test]
    fn restore_length_cutoff_keeps_exact_ties_eligible() {
        let prompt = PrefixView {
            tokens: &[1; 257],
            images: &[],
            salt: Some("a"),
        };
        let candidate = prompt.through(128);
        // An exact tie beats a partial match. After an exact hit it cannot win.
        assert_eq!(candidate.shared_if_long_enough(prompt, 128), 128);
        assert_eq!(candidate.shared_if_long_enough(prompt, 129), 0);
        let other = PrefixView {
            salt: Some("b"),
            ..prompt
        };
        assert_eq!(candidate.shared_if_long_enough(other, 128), 0);
        assert_eq!(candidate.shared(prompt), 128);
    }

"""


def once(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise ValueError("Unexpected restore source")
    return text.replace(anchor, replacement)


def modify(loop, policy):
    win = "                best_enc_replay = enc_replay;\n"
    if policy == "winner":
        loop = once(loop, "        for (i, snap) in self.prefix_cache.iter().enumerate() {",
                    """        let mut remaining = self.prefix_cache.iter();
        while let Some(snap) = remaining.next() {""")
        loop = once(loop, "best_idx = Some(i);",
                    "best_idx = Some(self.prefix_cache.len() - remaining.len() - 1);")
        return once(loop, win, win + """
                // Only an exact match can displace an equal-length partial match.
                // Skip consecutive snapshots that cannot improve the selection.
                let min_len = cand_len + usize::from(is_exact);
                while remaining
                    .as_slice()
                    .first()
                    .is_some_and(|s| s.prefix_tokens.len() < min_len)
                {
                    let _ = remaining.next();
                }
""")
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
    for policy in ("scan", "winner", *POLICIES):
        code = body if policy == "scan" else modify(body, policy)
        (src / f"restore_{policy}.rs").write_text(code)
    # Keep the original shared() method intact for comparison in the same binary.
    policy = src / "prefix_policy.rs"
    if policy.read_text().count(SHARED) != 1:
        raise ValueError("Unexpected shared prefix implementation")
    (src / "restore_helper.rs").write_text("impl PrefixView<'_> {\n" + FILTERED + "\n}\n")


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
        updated = once(original, SHARED, WRAPPER + "\n\n" + FILTERED)
        anchor = "    #[test]\n    fn compute_shorter_ancestors_isolates_salts()"
        result += diff(POLICY, original, once(updated, anchor, TEST + anchor))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("policy", choices=(*POLICIES, "winner"))
    parser.add_argument("--upstream", type=Path, default=Path(".cache/upstream"))
    args = parser.parse_args()
    print(patch(args.upstream, args.policy), end="")
