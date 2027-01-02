// SPDX-License-Identifier: Apache-2.0
#[test]
fn no_allocation_for_three_blocks_even_on_last_token_mismatch() {
    let idx = crate::triple::DpL1PrefixIndex::new();
    let mut entry = [7; 1025];
    let q = entry;
    entry[191] = 9;
    idx.register(2, 0, &entry, None);
    for end in 193..=256 {
        let mut expected = [0; 16];
        expected[2] = 128;
        measured(|| idx.query_owners(&q[..end], None), expected, 0);
    }
    idx.register(4, 0, &q, None);
    for end in 1..=1025 {
        let mut expected = [0; 16];
        expected[4] = (end - 1) / 64 * 64;
        expected[2] = expected[4].min(128);
        measured(|| idx.query_owners(&q[..end], None), expected, usize::from(end > 256));
    }
}
