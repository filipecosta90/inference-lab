// SPDX-License-Identifier: Apache-2.0
//! BLK-015. Build the resident set outside the timed L1 selector.
use super::*;
use crate::prefix_policy::{
    PrefixSnapshotKind::{TurnTail, UserBranch},
    SnapshotMeta, compute_shorter_ancestors, select_prefix_eviction_victim,
};
use crate::{MAX_PREFIX_SNAPSHOT_BYTES, MAX_PREFIX_SNAPSHOTS};

fn charge(n: usize, blocks: usize) -> usize {
    // All 40 layers, text, no MTP, compression pools large enough for n.
    assert!(blocks <= n / PREFIX_WIN_BLOCK);
    40 * (WINDOW_RING_CAP + blocks * PREFIX_WIN_BLOCK) * 528
        + 6 * 32 * 512 * 4
        + (3 * (n / 2) + n) * (288 + 68)
}

#[derive(Default)]
struct Resident {
    meta: Vec<SnapshotMeta>,
    slots: Vec<Snapshot>,
    victims: Vec<u64>,
    peak: usize,
}

impl Resident {
    fn used(&self) -> usize {
        self.meta.iter().map(|m| m.approx_bytes).sum()
    }

    fn insert(&mut self, snap: Snapshot, id: usize) {
        assert!(!self.slots.iter().any(|s| s.view() == snap.view()));
        let len = snap.prefix_tokens.len();
        let approx_bytes = charge(len, snap.window_blocks.len());
        while self.slots.len() >= MAX_PREFIX_SNAPSHOTS
            || self.used() + approx_bytes > MAX_PREFIX_SNAPSHOT_BYTES
        {
            let views: Vec<_> = self.slots.iter().map(Snapshot::view).collect();
            for (m, anc) in self.meta.iter_mut().zip(compute_shorter_ancestors(&views)) {
                m.shorter_ancestor_len = anc;
            }
            let victim = select_prefix_eviction_victim(&self.meta).unwrap();
            self.slots.swap_remove(victim);
            self.victims.push(self.meta.swap_remove(victim).last_used);
        }
        self.slots.push(snap);
        self.meta.push(SnapshotMeta {
            len,
            approx_bytes,
            hit_count: 0,
            last_used: id as u64,
            kind: if id % 4 == 0 { UserBranch } else { TurnTail },
            shorter_ancestor_len: 0,
        });
        self.peak = self.peak.max(self.used());
        assert!(self.peak <= MAX_PREFIX_SNAPSHOT_BYTES && self.slots.len() <= MAX_PREFIX_SNAPSHOTS);
    }
}

fn populate(family: &str, count: usize, tokens: &[u32]) -> Resident {
    let mut state = Resident::default();
    for i in 0..count {
        // Swap just two exact-match lengths to vary the winning slot.
        let other = match family {
            "middle" => 12,
            "tail" => 20,
            _ => 0,
        };
        let idx = if i == 0 {
            other
        } else if i == other {
            0
        } else {
            i
        };
        let n = match family {
            "ascending" => 32256 + i * 16,
            "descending" => 32752 - i * 16,
            "branches" | "middle" | "tail" | "repeat" | "turnover" => {
                32768 - 16 * (1 + (13 * idx + 7) % 31)
            }
            "mixed" | "sparse" => 4096 + 448 * ((17 * i + 7) % 64),
            "first" | "early" | "tenant" | "late" | "replay" => 32768,
            _ => panic!("unknown workload"),
        };
        let mut prefix_tokens = tokens[..n].to_vec();
        let offset = match family {
            "first" | "tenant" => Some(0),
            "early" => Some(1),
            "late" => Some(n - 8),
            "replay" => Some(n - 96),
            "branches" | "middle" | "tail" | "repeat" | "turnover" | "mixed" | "sparse"
                if i % 4 != 0 =>
            {
                Some(n / 2)
            }
            _ => None,
        };
        if let Some(pos) = offset {
            prefix_tokens[pos] = 33000 + i as u32;
        }
        if family == "repeat" && i == count / 2 {
            prefix_tokens = tokens[..32767].to_vec();
        }
        let blocks = if matches!(family, "sparse" | "replay")
            || (count == 64 && matches!(family, "tenant" | "first" | "early"))
        {
            (prefix_tokens.len() / PREFIX_WIN_BLOCK).min(32)
        } else {
            prefix_tokens.len() / PREFIX_WIN_BLOCK
        };
        state.insert(
            Snapshot {
                prefix_tokens,
                images: vec![],
                salt: (family == "tenant").then_some(TENANT),
                window_blocks: vec![(); blocks],
            },
            i,
        );
    }
    state
}

pub fn occupancy(case: &str, order: &str) {
    assert_eq!(
        (WINDOW_RING_CAP, PREFIX_WIN_BLOCK, ds41::SLIDING_WINDOW),
        (192, 128, 128)
    );
    let (family, size) = case.split_once('-').unwrap();
    let count = size.parse().unwrap();
    let tokens: Vec<u32> = (0..32768).map(|i| (17 * i + 13) % 32000).collect();
    let state = populate(family, count, &tokens);
    let used = state.used();
    let rows: Vec<_> = state
        .meta
        .iter()
        .zip(&state.slots)
        .map(|(m, s)| {
            [
                m.last_used as usize,
                m.len,
                s.window_blocks.len(),
                m.approx_bytes,
            ]
        })
        .collect();
    let cache = Cache {
        prefix_cache: state.slots,
    };
    let tenant = String::from(TENANT);
    let prompt = PrefixView {
        tokens: &tokens,
        images: &[],
        salt: (family == "tenant").then_some(tenant.as_str()),
    };
    let expected = cache.scan(prompt);
    assert_eq!(expected, cache.winner(prompt));
    let batch = match family {
        "first" | "early" | "tenant" if count == 23 => 8192,
        "first" | "early" | "tenant" => 4096,
        _ if count == 8 => 8,
        _ => 2,
    };
    let mut samples = [Vec::with_capacity(30), Vec::with_capacity(30)];
    if order != "check" {
        assert!(matches!(order, "ab" | "ba" | "ax" | "xa"));
        let functions: [fn(&Cache, PrefixView<'_>) -> Decision; 2] = [
            Cache::scan,
            if order.contains('x') {
                Cache::scan
            } else {
                Cache::winner
            },
        ];
        let first = usize::from(!order.starts_with('a'));
        for i in 0..50 {
            for j in [first, 1 - first] {
                let run = black_box(functions[j]);
                let start = Instant::now();
                let mut last = None;
                for _ in 0..batch {
                    last = Some(black_box(run(black_box(&cache), black_box(prompt))));
                }
                let ns = start.elapsed().as_nanos();
                assert_eq!(last, Some(expected));
                if i >= 20 {
                    samples[j].push(ns);
                }
            }
        }
    }
    let (slot, len, exact, replay) = expected;
    let slot = slot.map_or(-1, |i| i as i32);
    let peak = state.peak;
    let victims = state.victims;
    println!(
        r#"{{"case":"{case}","order":"{order}","decision":[{slot},{len},{exact},{replay}],"batch":{batch},"used":{used},"peak":{peak},"rows":{rows:?},"victims":{victims:?},"samples":{samples:?}}}"#
    );
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn full_window_capacity() {
        let expected = match WINDOW_RING_CAP {
            192 => 725_671_936,
            256 => 727_023_616,
            _ => panic!("unreviewed capacity"),
        };
        assert_eq!(charge(32768, 256), expected);
        assert_eq!(MAX_PREFIX_SNAPSHOT_BYTES / expected, 23);
        let residents = populate("late", 24, &vec![17; 32768]);
        assert_eq!(residents.slots.len(), 23);
        assert_eq!(residents.victims.len(), 1);
    }
}
