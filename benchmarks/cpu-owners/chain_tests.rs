// SPDX-License-Identifier: Apache-2.0
#[test]
fn bounded_rescans_follow_divergent_entries() {
    GAPS.set(0);
    let idx = Index::new();
    let q = [7; 4097];
    let mut expected = [0; 16];
    for rank in 0..5 {
        let mut branch = q;
        let depth = 64 * (rank + 3);
        branch[depth] = 9;
        idx.register(rank, 0, &branch, None);
        expected[rank] = depth;
    }
    idx.register(9, 0, &q, None);
    expected[9] = 4096;
    assert_eq!(idx.query_owners(&q, None), expected);
    assert_eq!(GAPS.get(), 3);
}
