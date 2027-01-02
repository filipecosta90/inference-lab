// SPDX-License-Identifier: Apache-2.0
// Included inside kv_cache for preflight only.
impl PagedKvAllocator {
    pub fn compare_state(&self, other: &Self) {
        assert_eq!(self.lru(), other.lru());
        assert_eq!(self.prefix_index, other.prefix_index);
        for (a, b) in self.blocks.iter().zip(&other.blocks) {
            assert_eq!(a.image_history, b.image_history);
            assert_eq!(a.state.phase, b.state.phase);
        }
    }
}

#[cfg(test)]
thread_local! { static CALLS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) }; }

#[cfg(test)]
pub fn take_calls() -> usize {
    CALLS.with(|n| n.replace(0))
}

#[cfg(test)]
mod single_pass_checks {
    use super::*;
    use crate::image_prefix::fixture;

    #[test]
    fn exact_boundaries_salt_images_and_interior_miss() {
        for len in [0, 1, 15, 16, 17, 31, 32, 33, 65, 127, 128, 129, 8192, 8193] {
            let input = vec![3; len];
            let base = PrefixView {
                tokens: &input,
                salt: Some("a"),
                images: &[fixture(7)],
            };
            let mut kv = PagedKvAllocator::new(2048);
            let held: Vec<_> = block_keys(base)
                .map(|key| kv.alloc_prompt_block(key).unwrap())
                .collect();
            let mut edited = input.clone();
            if len > 16 {
                edited[16] = 4;
            }
            let eligible = len.saturating_sub(1) / 16;
            for (query, expected) in [
                (base, eligible),
                (
                    PrefixView {
                        salt: Some("b"),
                        ..base
                    },
                    0,
                ),
                (
                    PrefixView {
                        images: &[fixture(9)],
                        ..base
                    },
                    0,
                ),
                (
                    PrefixView {
                        images: &[],
                        ..base
                    },
                    0,
                ),
                (
                    PrefixView {
                        tokens: &edited,
                        ..base
                    },
                    eligible.min(1),
                ),
            ] {
                let (matched, cached, tail) = kv.match_prompt_with_remaining(query);
                assert_eq!(matched, held[..expected]);
                assert_eq!(cached, expected * 16);
                assert!(tail.eq(block_keys(query).skip(expected)));
                for &id in &matched {
                    assert!(matches!(
                        kv.block_phase(id),
                        kv_block::Phase::InUse { refs: 2, .. }
                    ));
                }
                kv.release_blocks(&matched);
                assert!(kv.invariants_hold());
            }
            kv.release_blocks(&held);
            assert_eq!(kv.free_blocks(), kv.num_blocks());
        }
    }

    #[test]
    fn stale_image_serial_never_authorizes_a_hit() {
        let prompt = PrefixView {
            tokens: &[1; 49],
            images: &[fixture(8)],
            salt: None,
        };
        let mut kv = PagedKvAllocator::new(8);
        let held: Vec<_> = block_keys(prompt)
            .map(|key| kv.alloc_prompt_block(key).unwrap())
            .collect();
        kv.release_blocks(&held);
        kv.blocks[held[1]].image_history = 9;
        let (mut ids, count, mut tail) = kv.match_prompt_with_remaining(prompt);
        assert_eq!(count, 16);
        let key = tail.next().unwrap();
        assert_eq!(key.1, 8);
        let private = kv.alloc_prompt_block(key).unwrap();
        assert_ne!(private, held[1]);
        assert_eq!(kv.prefix_index[&key.0.unwrap()], held[1]);
        ids.push(private);
        kv.release_blocks(&ids);
        assert!(kv.invariants_hold());
    }

    #[test]
    fn abort_and_retry_after_reservation_or_partial_allocation() {
        let p = PrefixView {
            tokens: &[42; 49],
            salt: None,
            images: &[],
        };
        let mut kv = PagedKvAllocator::new(4);
        let first = kv
            .alloc_prompt_block(block_keys(p).next().unwrap())
            .unwrap();
        kv.release_blocks(&[first]);
        let (ids, _, rest) = kv.match_prompt_with_remaining(p);
        assert_eq!(ids, [first]);
        assert!(4 - ids.len() + 1 > kv.free_blocks());
        drop(rest);
        kv.release_blocks(&ids);
        assert_eq!(kv.free_blocks(), 4);
        let blocker = kv.alloc_block(None).unwrap();
        let (mut ids, _, mut rest) = kv.match_prompt_with_remaining(p);
        for key in rest.by_ref().take(2) {
            ids.push(kv.alloc_prompt_block(key).unwrap());
        }
        assert_eq!(kv.alloc_prompt_block(rest.next().unwrap()), None);
        kv.release_blocks(&ids);
        kv.release_blocks(&[blocker]);
        assert!(kv.invariants_hold());
        let (mut retry, count, tail) = kv.match_prompt_with_remaining(p);
        assert_eq!(retry, ids);
        assert_eq!(count, 48);
        retry.extend(tail.map(|k| kv.alloc_prompt_block(k).unwrap()));
        assert_eq!(retry.len(), 4);
        kv.release_blocks(&retry);
        assert_eq!(kv.free_blocks(), 4);
        assert!(kv.invariants_hold());
    }
}
