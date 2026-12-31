// SPDX-License-Identifier: Apache-2.0
//! BLK-015. One mask per descendant, with bits in the engine's current slot order.
mod common {
    use super::PrefixView;
    use crate::prefix_policy::longest_common_prefix;
    include!("eviction/common.rs");

    pub(super) fn unguarded(views: &[PrefixView<'_>]) -> Vec<usize> {
        varied_length_ancestors(views)
    }
}
pub mod trace;
pub mod turnover;
use crate::image_prefix::ImageSpan;
#[cfg(test)]
use crate::image_prefix::{ImageInterner, sample};
use crate::prefix_policy::{
    PrefixSnapshotKind::{TurnTail, UserBranch},
    PrefixView, SnapshotMeta, compute_shorter_ancestors, select_prefix_eviction_victim,
};
use crate::{MAX_PREFIX_SNAPSHOT_BYTES, MAX_PREFIX_SNAPSHOTS};

const _: () = assert!(MAX_PREFIX_SNAPSHOTS <= u64::BITS as usize);

struct Entry {
    tokens: Vec<u32>,
    salt: Option<&'static str>,
    images: Vec<ImageSpan>,
    meta: SnapshotMeta,
}

impl Entry {
    fn new(len: usize) -> Self {
        // prefix_cache.rs:1598-1620. Text, 40 layers, no MTP or extra WindowBlocks,
        // full compression pools. This is a logical charge, not physical allocation.
        let bytes = 40 * 256 * 528 + 6 * 32 * 512 * 4 + (3 * (len / 2) + len) * (288 + 68);
        Self {
            tokens: vec![17; len],
            salt: None,
            images: vec![],
            meta: SnapshotMeta {
                len,
                approx_bytes: bytes,
                hit_count: 0,
                last_used: 0,
                kind: TurnTail,
                shorter_ancestor_len: 0,
            },
        }
    }

    fn view(&self) -> PrefixView<'_> {
        PrefixView {
            tokens: &self.tokens,
            salt: self.salt,
            images: &self.images,
        }
    }
}

#[derive(Default)]
struct Index {
    entries: Vec<Entry>,
    masks: Vec<u64>,
}

impl Index {
    fn insert(&mut self, entry: Entry) {
        let index = self.entries.len();
        assert!(index < MAX_PREFIX_SNAPSHOTS);
        let mut mask = 0u64;
        for (i, old) in self.entries.iter().enumerate() {
            if old.meta.len < entry.meta.len {
                if entry.view().through(old.meta.len) == old.view() {
                    mask |= 1 << i;
                }
            } else if old.meta.len > entry.meta.len
                && old.view().through(entry.meta.len) == entry.view()
            {
                self.masks[i] |= 1 << index;
            }
        }
        self.entries.push(entry);
        self.masks.push(mask);
    }

    fn remove(&mut self, victim: usize) {
        self.entries.swap_remove(victim);
        self.masks.swap_remove(victim);
        let last = self.entries.len();
        for row in &mut self.masks {
            let moved = (*row >> last) & 1;
            *row &= !((1 << victim) | (1 << last));
            if victim != last {
                *row |= moved << victim;
            }
        }
    }

    fn ancestors(&self) -> Vec<usize> {
        self.masks
            .iter()
            .map(|&mask| {
                let mut bits = mask;
                let mut best = 0;
                while bits != 0 {
                    let i = bits.trailing_zeros() as usize;
                    best = best.max(self.entries[i].meta.len);
                    bits &= bits - 1;
                }
                best
            })
            .collect()
    }

    fn victim(&self, ancestors: &[usize]) -> Option<usize> {
        let metas: Vec<_> = self
            .entries
            .iter()
            .zip(ancestors)
            .map(|(entry, &len)| SnapshotMeta {
                shorter_ancestor_len: len,
                ..entry.meta
            })
            .collect();
        select_prefix_eviction_victim(&metas)
    }

    fn check(&self) -> Option<usize> {
        let views: Vec<_> = self.entries.iter().map(Entry::view).collect();
        let expected = compute_shorter_ancestors(&views);
        assert_eq!(turnover::longest_first(&views), expected);
        assert_eq!(common::compute_shorter_ancestors(&views), expected);
        let actual = self.ancestors();
        assert_eq!(self.masks.len(), views.len());
        // Check even the ancestors hidden by a longer match. A stale shorter
        // bit can otherwise remain invisible until a later eviction.
        for (i, view) in views.iter().enumerate() {
            let mut expected_mask = 0u64;
            for (j, other) in views.iter().enumerate() {
                if other.tokens.len() < view.tokens.len()
                    && view.through(other.tokens.len()) == *other
                {
                    expected_mask |= 1 << j;
                }
            }
            assert_eq!(self.masks[i], expected_mask);
        }
        assert_eq!(actual, expected);
        let victim = self.victim(&actual);
        assert_eq!(victim, self.victim(&expected));
        victim
    }
}

#[test]
fn nested_long_prefixes_match_full_recomputation_after_every_mutation() {
    for capacity in [8, 32, MAX_PREFIX_SNAPSHOTS] {
        let mut index = Index::default();
        for i in 0..capacity {
            index.insert(Entry::new(32768 + 2 * i));
        }
        let mut victim = index.check().unwrap();
        for step in 0..1000 {
            if step % 2 == 0 {
                index.remove(victim);
            } else {
                let mut entry = Entry::new(32768 + 2 * ((step * 17) % 79));
                entry.meta.last_used = step as u64;
                entry.meta.hit_count = (step % 5) as u64;
                index.insert(entry);
            }
            let charge: usize = index.entries.iter().map(|e| e.meta.approx_bytes).sum();
            assert!(charge <= MAX_PREFIX_SNAPSHOT_BYTES);
            victim = index.check().unwrap();
        }
    }
}

#[test]
fn protected_branches_empty_cache_and_swap_ties() {
    let mut index = Index::default();
    assert_eq!(index.check(), None);
    for _ in 0..MAX_PREFIX_SNAPSHOTS {
        let mut item = Entry::new(128);
        item.meta.kind = UserBranch;
        index.insert(item);
    }
    assert_eq!(index.check(), Some(0));
    index.entries[31].meta.kind = TurnTail;
    assert_eq!(index.check(), Some(31));
    index.remove(31);
    assert_eq!(index.check(), Some(0));
    while !index.entries.is_empty() {
        index.remove(index.entries.len() - 1);
        index.check();
    }
}

#[test]
fn disjoint_salted_and_image_prefixes_survive_arbitrary_swap_removals() {
    let mut index = Index::default();
    let mut images = ImageInterner::default();
    let mut state = 17u64;
    for _ in 0..2000 {
        state = state.wrapping_mul(6364136223846793005).wrapping_add(1);
        let n = index.entries.len();
        if n == MAX_PREFIX_SNAPSHOTS || (n > 0 && state >> 62 == 0) {
            index.remove((state >> 16) as usize % n);
        } else {
            let mut entry = Entry::new(64 + ((state >> 20) % 8) as usize * 32);
            entry.tokens[0] = ((state >> 12) % 3) as u32;
            entry.salt = [None, Some("A"), Some("B")][(state as usize >> 6) % 3];
            if state & 1 != 0 && entry.meta.len > 96 {
                entry.images = images
                    .identify(&[sample(96, ((state >> 4) % 2) as u16)])
                    .unwrap();
            }
            index.insert(entry);
        }
        index.check();
    }
}

#[test]
fn shared_tokens_do_not_skip_partial_blocks_or_image_checks() {
    let mut images = ImageInterner::default();
    let mut data = Vec::new();
    for (len, id) in [(256, 1), (257, 2), (513, 1), (514, 1), (1024, 2)] {
        let mut entry = Entry::new(len);
        entry.images = images.identify(&[sample(96, id)]).unwrap();
        data.push(entry);
    }
    for _ in 0..3 {
        let mut extra = Entry::new(1024);
        extra.salt = None;
        extra.images = data[4].images.clone();
        data.push(extra);
    }
    let views: Vec<_> = data.iter().map(Entry::view).collect();
    assert_eq!(
        common::compute_shorter_ancestors(&views),
        [0, 0, 256, 513, 257, 257, 257, 257]
    );
    for len in [0, 1, 255, 256, 257, 511, 512, 513, 1024] {
        let mut data: Vec<_> = (0..66).map(|id| Entry::new(len + (17 * id) % 73)).collect();
        for pos in [0, 1, 254, 255, 256, 257, 510, 511, 512, 513, 1023] {
            for (id, item) in data.iter_mut().enumerate() {
                if let Some(t) = item.tokens.get_mut(pos) {
                    *t = (id % 4) as u32;
                }
            }
            for n in [0, 1, 2, 7, 8, 32, 63, 64, 65, 66] {
                let views: Vec<_> = data[..n].iter().map(Entry::view).collect();
                assert_eq!(
                    common::compute_shorter_ancestors(&views),
                    compute_shorter_ancestors(&views)
                );
            }
            for item in &mut data {
                item.tokens.fill(17);
            }
        }
    }
}
