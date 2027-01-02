// SPDX-License-Identifier: Apache-2.0
// Uses the same thread-local allocation counter as the inline studies.
use crate::deferred::DpL1PrefixIndex as Index;

#[test]
fn allocation_starts_on_the_third_complete_strict_block() {
    let fixed = crate::fixed::DpL1PrefixIndex::new();
    let deferred = Index::new();
    let q = [7; 1025];
    fixed.register(2, 0, &q, None);
    deferred.register(2, 0, &q, None);
    for end in 1..=1025 {
        let prompt = black_box(&q[..end]);
        let mut expected = [0; 16];
        expected[2] = (end - 1) / 64 * 64;
        measured(|| fixed.query_owners(prompt, None), expected, usize::from(end > 64));
        measured(|| deferred.query_owners(prompt, None), expected, usize::from(end > 192));
    }
}

#[test]
fn long_prompts_allocate_only_if_an_entry_can_extend() {
    let idx = Index::new();
    let q = [7; 32769];
    let mut branch = q;
    branch[127] = 9;
    idx.register(0, 0, &branch, None);
    idx.register(1, 0, &q[..191], None);
    idx.register(2, 0, &q, Some("other"));
    let mut expected = [0; 16];
    expected[0] = 64;
    expected[1] = 128;
    measured(|| idx.query_owners(&q, None), expected, 0);
    measured(|| idx.query_owners(&q, Some("empty")), [0; 16], 0);
    measured(|| idx.query_owners(&[9; 513], None), [0; 16], 0);
    // A third-block mismatch requires a comparison even though only two match.
    branch = q;
    branch[128] = 9;
    idx.register(3, 0, &branch, None);
    expected[3] = 128;
    measured(|| idx.query_owners(&q, None), expected, 1);
    // A later matching branch can force multiple handoffs. Reuse the same Vec.
    branch = q;
    branch[256] = 9;
    idx.register(4, 0, &branch, None);
    idx.register(5, 0, &q, None);
    expected[4] = 256;
    expected[5] = 32768;
    measured(|| idx.query_owners(&q, None), expected, 1);
}
