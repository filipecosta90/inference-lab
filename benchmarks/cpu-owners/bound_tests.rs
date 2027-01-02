// SPDX-License-Identifier: Apache-2.0
#[test]
fn full_match_is_per_rank_per_salt_and_excludes_the_final_token() {
    let q = [7; 1025];
    for hot in [0, 4, 8] {
        let idx = super::DpL1PrefixIndex::new();
        for slot in 0..9 {
            for rank in [0, 1, 15, 16] {
                let mut entry = q;
                if rank == 1 || slot != hot {
                    entry[128] = 9;
                }
                idx.register(rank, slot, &entry, None);
            }
        }
        idx.register(1, 9, &q, Some("other"));
        for end in 0..=q.len() {
            let full = end.saturating_sub(1) / 64 * 64;
            let mut expected = [0; 16];
            expected[0] = full;
            expected[1] = full.min(128);
            expected[15] = full;
            assert_eq!(idx.query_owners(&q[..end], None), expected);
            let mut salted = [0; 16];
            salted[1] = full;
            assert_eq!(idx.query_owners(&q[..end], Some("other")), salted);
        }
        idx.unregister(0, hot, 8);
        let mut expected = [0; 16];
        expected[0] = 128;
        expected[1] = 128;
        expected[15] = 1024;
        assert_eq!(idx.query_owners(&q, None), expected);
    }
}
