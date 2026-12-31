// SPDX-License-Identifier: Apache-2.0
//! BLK-015 follow-up. Measure the first fill and a fixed number of replacements.
use super::*;
use std::hint::black_box;
use std::time::Instant;

const SCAN: u8 = 0;
const EAGER: u8 = 1;
const ORDERED: u8 = 2;
const SHARED: u8 = 3;
const GUARDED: u8 = 4;

// Only the longest *length* is consumed by the selector. No need to reorder
// live slots or keep an index in sync across inserts, promotions and removals.
pub(super) fn longest_first(snaps: &[PrefixView<'_>]) -> Vec<usize> {
    if snaps.len() > MAX_PREFIX_SNAPSHOTS {
        return compute_shorter_ancestors(snaps);
    }
    let mut slots = [0usize; MAX_PREFIX_SNAPSHOTS];
    let order = &mut slots[..snaps.len()];
    for (i, slot) in order.iter_mut().enumerate() {
        *slot = i;
    }
    order.sort_unstable_by_key(|&i| snaps[i].tokens.len());
    let mut out = vec![0; snaps.len()];
    for (rank, &i) in order.iter().enumerate() {
        let child = snaps[i];
        for &j in order[..rank].iter().rev() {
            let other = snaps[j];
            let len = other.tokens.len();
            if len < child.tokens.len()
                && child.salt == other.salt
                && child.tokens.first() == other.tokens.first()
                && child.through(len) == other
            {
                out[i] = len;
                break;
            }
        }
    }
    out
}

fn inputs(family: &str, count: usize) -> Vec<Entry> {
    (0..count)
        .map(|id| {
            let len = match family {
                "equal" | "equalearly" => 32768,
                "twolengths" => 32768 + 256 * (id % 2),
                _ => 32768 + 2 * ((id * 211 + 71) % 541),
            };
            let mut item = Entry::new(len);
            item.meta.last_used = id as u64;
            item.meta.hit_count = (id % 5) as u64;
            match family {
                "nested" => (),
                "disjoint" => item.tokens[0] = id as u32,
                "equalearly" => item.tokens[1] = id as u32,
                "equal" | "twolengths" | "late" => item.tokens[32760] = id as u32,
                "branches" => {
                    item.tokens[24576] = (id % 8) as u32;
                    if id % 4 == 0 {
                        item.meta.kind = UserBranch;
                    }
                }
                _ => panic!("unknown family"),
            }
            item
        })
        .collect()
}

#[derive(PartialEq, Debug)]
struct Outcome {
    victims: Vec<u64>,
    survivors: Vec<u64>,
}

fn audit(index: &Index, peak: &mut usize) {
    index.check();
    *peak = (*peak).max(index.entries.iter().map(|e| e.meta.approx_bytes).sum());
    assert!(*peak <= MAX_PREFIX_SNAPSHOT_BYTES);
}

fn lifecycle<const ARM: u8, const AUDIT: bool>(
    family: &str,
    replacements: usize,
    timed: bool,
) -> (Outcome, usize, u128) {
    let n = MAX_PREFIX_SNAPSHOTS;
    let trace = black_box(inputs(family, n + replacements));
    let mut victims = Vec::with_capacity(replacements);
    let mut peak = 0;
    let start = timed.then(Instant::now);
    let mut index = Index {
        entries: Vec::with_capacity(n),
        masks: Vec::with_capacity(if ARM == EAGER { n } else { 0 }),
    };
    for item in trace {
        // Mirror prefix_cache.rs:1589. Every fixture is an exact-cache miss.
        assert!(!index.entries.iter().any(|e| e.view() == item.view()));
        if index.entries.len() == n {
            let ancestors = if ARM == EAGER {
                index.ancestors()
            } else {
                let views: Vec<_> = index.entries.iter().map(Entry::view).collect();
                if ARM == GUARDED {
                    common::compute_shorter_ancestors(&views)
                } else if ARM == SHARED {
                    common::unguarded(&views)
                } else if ARM == ORDERED {
                    longest_first(&views)
                } else {
                    compute_shorter_ancestors(&views)
                }
            };
            let victim = index.victim(&ancestors).expect("nonempty cache");
            victims.push(index.entries[victim].meta.last_used);
            if ARM == EAGER {
                index.remove(victim);
            } else {
                index.entries.swap_remove(victim);
            }
            if AUDIT {
                audit(&index, &mut peak);
            }
        }
        if ARM == EAGER {
            index.insert(item);
        } else {
            index.entries.push(item);
        }
        if AUDIT {
            audit(&index, &mut peak);
        }
    }
    black_box((&index, &victims));
    let ns = start.map_or(0, |t| t.elapsed().as_nanos());
    let survivors = index.entries.iter().map(|e| e.meta.last_used).collect();
    (Outcome { victims, survivors }, peak, ns)
}

pub fn replay(case: &str, arm: &str) {
    let (family, count) = case.split_once('-').unwrap();
    let replacements: usize = count.parse().unwrap();
    let batches = if replacements == 0 || family == "disjoint" {
        16
    } else {
        1
    };
    let (result, extra) = if arm == "check" {
        let (reference, peak, _) = lifecycle::<EAGER, true>(family, replacements, false);
        for actual in [
            lifecycle::<SCAN, false>(family, replacements, false),
            lifecycle::<EAGER, false>(family, replacements, false),
            lifecycle::<ORDERED, false>(family, replacements, false),
            lifecycle::<SHARED, false>(family, replacements, false),
            lifecycle::<GUARDED, false>(family, replacements, false),
        ] {
            assert_eq!(actual.0, reference);
        }
        (reference, format!(r#""peak_logical_bytes":{peak}"#))
    } else {
        let mut durations = Vec::new();
        let mut result = None;
        for _ in 0..batches {
            let (outcome, _, elapsed) = match arm {
                "scan" => lifecycle::<SCAN, false>(family, replacements, true),
                "eager" => lifecycle::<EAGER, false>(family, replacements, true),
                "shared" => lifecycle::<SHARED, false>(family, replacements, true),
                "guarded" => lifecycle::<GUARDED, false>(family, replacements, true),
                "ordered" => lifecycle::<ORDERED, false>(family, replacements, true),
                _ => panic!("unknown arm"),
            };
            if let Some(first) = &result {
                assert_eq!(first, &outcome);
            }
            result = Some(outcome);
            durations.push(elapsed);
        }
        (result.unwrap(), format!(r#""samples_ns":{durations:?}"#))
    };
    println!(
        r#"{{"case":"{case}","arm":"{arm}","victims":{:?},"survivors":{:?},{extra}}}"#,
        result.victims, result.survivors
    );
}

#[test]
fn shortest_and_empty_prefixes_and_overflow_match() {
    let data: Vec<_> = (0..MAX_PREFIX_SNAPSHOTS + 2)
        .map(|i| Entry::new(i / 2))
        .collect();
    let views: Vec<_> = data.iter().rev().map(Entry::view).collect();
    for i in 0..=views.len() {
        assert_eq!(
            longest_first(&views[i..]),
            compute_shorter_ancestors(&views[i..])
        );
    }
}
