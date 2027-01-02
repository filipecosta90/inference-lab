// SPDX-License-Identifier: Apache-2.0
#[test]
fn three_blocks_respect_salt_rank_maxima_and_partial_tails() {
    let q = [7; 257];
    for reverse in [false, true] {
        let idx = Index::new();
        let mut divergent = q;
        divergent[191] = 9;
        let mut entries = [(0, &q[..127]), (1, &q[..191]), (2, &divergent[..]),
                           (3, &q[..]), (3, &divergent[..]), (15, &q[..192])];
        if reverse {
            entries.reverse();
        }
        let mut slots = [0; 16];
        for (rank, tokens) in entries {
            idx.register(rank, slots[rank], tokens, None);
            slots[rank] += 1;
        }
        idx.register(9, 0, &q, Some("other"));
        for end in 192..=257 {
            GAPS.set(0);
            let strict = (end - 1) / 64 * 64;
            let mut expected = [0; 16];
            expected[..4].copy_from_slice(&[64, 128, 128, strict]);
            expected[15] = strict.min(192);
            assert_eq!(idx.query_owners(&q[..end], None), expected);
            if end <= LOCAL_LIMIT {
                assert_eq!(GAPS.get(), 0, "end={end}");
            } else {
                assert!(GAPS.get() > 0);
            }
        }
    }
}
