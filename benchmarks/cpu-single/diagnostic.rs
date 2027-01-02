// SPDX-License-Identifier: Apache-2.0
// The counter exists only in cargo test, never in the measured executable.
#[test]
fn chain_visits_match_the_model_in_both_scheduler_paths() {
    for (len, warm, fresh) in [
        (65, 104, 68),
        (193, 296, 164),
        (8192, 12272, 6152),
        (8193, 12296, 6164),
    ] {
        let mut s = Stream::new(len, 8, 1, 4300);
        let index = s.f.install::<E>();
        let mut old = PagedKvAllocator::new(s.capacity);
        let mut new = PagedKvAllocator::new(s.capacity);
        for i in 0..=s.warmup {
            let (mut left, mut right) = (vec![], vec![]);
            kv_cache::take_calls();
            s.next::<E, false, true>(i, &index, &mut old, &mut left);
            let before = kv_cache::take_calls();
            s.next::<E, true, true>(i, &index, &mut new, &mut right);
            let after = kv_cache::take_calls();
            assert_eq!(left, right);
            old.compare_state(&new);
            assert_eq!(after, SIZE * (len / 16));
            assert_eq!(before - after, if i == 0 { fresh } else { warm });
        }
    }
}
