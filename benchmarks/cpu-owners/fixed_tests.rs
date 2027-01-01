// SPDX-License-Identifier: Apache-2.0
#[test]
fn short_or_divergent_entries_preserve_rank_maximum() {
    let q = [7; 513];
    for reverse in [false, true] {
        let idx = Index::new();
        let mut branch = q;
        branch[127] = 9;
        let mut entries = [(0, &q[..63]), (1, &q[..127]), (2, &q[..128]),
                           (3, &branch[..]), (4, &q[..]), (4, &branch[..])];
        if reverse {
            entries.reverse();
        }
        let mut slots = [0; 16];
        for (rank, tokens) in entries {
            idx.register(rank, slots[rank], tokens, None);
            slots[rank] += 1;
        }
        for end in [65, 128, 129, 192, 193, 513] {
            GAPS.set(0);
            let strict = (end - 1) / 64 * 64;
            let mut expected = [0; 16];
            expected[1..5].copy_from_slice(&[64, strict.min(128), 64, strict]);
            assert_eq!(idx.query_owners(&q[..end], None), expected);
            assert_eq!(GAPS.get(), usize::from(end > 192));
        }
    }
}

#[test]
fn replacement_can_have_only_one_complete_block() {
    let idx = Index::new();
    let q = [7; 513];
    idx.register(0, 0, &q, None);
    NEXT.set(Some(Box::new(|idx| {
        idx.unregister(0, 0, 0);
        idx.register(5, 0, &[7; 127], None);
    })));
    GAPS.set(0);
    let mut expected = [0; 16];
    expected[5] = 64;
    assert_eq!(idx.query_owners(&q, None), expected);
    assert_eq!(GAPS.get(), 1);
}
