// SPDX-License-Identifier: Apache-2.0
#[test]
fn second_block_mismatch_finishes_under_guard() {
    GAPS.set(0);
    let idx = Index::new();
    let q = [7; 32769];
    let mut branch = q;
    branch[64] = 9;
    let mut expected = [0; 16];
    for rank in [0, 3, 15] {
        idx.register(rank, 0, &branch, None);
        expected[rank] = 64;
    }
    idx.register(9, 0, &q, Some("other"));
    assert_eq!(idx.query_owners(&q, None), expected);
    assert_eq!(GAPS.get(), if LOCAL_SECOND { 0 } else { 1 });

    // The earlier divergence must not rule out a later, longer match.
    GAPS.set(0);
    idx.register(11, 0, &q, None);
    expected[11] = 32768;
    assert_eq!(idx.query_owners(&q, None), expected);
    assert_eq!(GAPS.get(), if LOCAL_SECOND { 1 } else { 2 });
}

#[test]
fn release_only_to_extend_beyond_local_blocks() {
    let idx = Index::new();
    let q = [7; 193];
    idx.register(2, 0, &q, None);
    for end in 64..=193 {
        GAPS.set(0);
        let mut expected = [0; 16];
        expected[2] = (end - 1) / 64 * 64;
        assert_eq!(idx.query_owners(&q[..end], None), expected);
        let limit = if LOCAL_SECOND { 192 } else { 128 };
        assert_eq!(GAPS.get(), usize::from(end > limit), "end={end}");
    }
}
