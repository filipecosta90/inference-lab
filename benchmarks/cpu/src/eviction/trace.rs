// SPDX-License-Identifier: Apache-2.0
//! BLK-015. Run one entire deterministic trace in a fresh process.
use super::*;
use std::hint::black_box;
use std::time::Instant;

const MUTATIONS: usize = 1000;

fn inputs(case: &str, capacity: usize) -> Vec<Entry> {
    (0..(MUTATIONS + capacity) / 2)
        .map(|id| {
            let mut item = Entry::new(32768 + 2 * ((id * 17) % 541));
            item.meta.last_used = id as u64;
            item.meta.hit_count = (id % 5) as u64;
            if case == "disjoint64" {
                item.tokens[0] = id as u32;
            }
            if case == "protected64" && id % 4 == 0 {
                item.meta.kind = UserBranch;
            }
            item
        })
        .collect()
}

#[derive(Debug, PartialEq)]
struct Outcome {
    victims: Vec<u64>,
    survivors: Vec<u64>,
    peak_charge: usize,
}

// Keep the differential oracle and accounting checks out of the timed specialization.
// The baseline only computes ancestry at actual eviction, as the engine does.
fn run<const INDEXED: bool, const AUDIT: bool>(
    case: &str,
    capacity: usize,
    timed: bool,
) -> (Outcome, Option<u128>) {
    let trace = inputs(case, capacity);
    let mut incoming = trace.into_iter();
    let mut victims = Vec::with_capacity((MUTATIONS - capacity) / 2);
    let mut peak_charge = 0;
    let start = timed.then(Instant::now);
    let mut index = Index {
        entries: Vec::with_capacity(capacity),
        masks: Vec::with_capacity(if INDEXED { capacity } else { 0 }),
    };
    for _ in 0..MUTATIONS {
        if index.entries.len() == capacity {
            let ancestors = if INDEXED {
                index.ancestors()
            } else {
                let views: Vec<_> = index.entries.iter().map(Entry::view).collect();
                compute_shorter_ancestors(&views)
            };
            let victim = index.victim(&ancestors).expect("nonempty cache");
            victims.push(index.entries[victim].meta.last_used);
            if INDEXED {
                index.remove(victim);
            } else {
                index.entries.swap_remove(victim);
            }
        } else {
            let item = incoming.next().unwrap();
            if INDEXED {
                index.insert(item);
            } else {
                index.entries.push(item);
            }
        }
        if AUDIT {
            if INDEXED {
                index.check();
            }
            let charge = index
                .entries
                .iter()
                .map(|e| e.meta.approx_bytes)
                .sum::<usize>();
            peak_charge = peak_charge.max(charge);
            assert!(charge <= MAX_PREFIX_SNAPSHOT_BYTES);
        }
    }
    black_box((&index, &victims));
    let ns = start.map(|t| t.elapsed().as_nanos());
    assert_eq!(incoming.len(), 0);
    assert_eq!(victims.len(), (MUTATIONS - capacity) / 2);
    let survivors = index.entries.iter().map(|e| e.meta.last_used).collect();
    (
        Outcome {
            victims,
            survivors,
            peak_charge,
        },
        ns,
    )
}

pub fn replay(case: &str, arm: &str) {
    let capacity = match case {
        "nested8" => 8,
        "nested32" => 32,
        "nested64" | "disjoint64" | "protected64" => 64,
        _ => panic!("unknown BLK-015 fixture"),
    };
    let (result, elapsed) = match arm {
        "check" => {
            let (baseline, _) = run::<false, true>(case, capacity, false);
            let (candidate, _) = run::<true, true>(case, capacity, false);
            assert_eq!(baseline, candidate);
            // Also cover the exact two loops used in timing, without reading the clock.
            for actual in [
                run::<false, false>(case, capacity, false).0,
                run::<true, false>(case, capacity, false).0,
            ] {
                assert_eq!(actual.victims, baseline.victims);
                assert_eq!(actual.survivors, baseline.survivors);
            }
            (baseline, None)
        }
        "baseline" => run::<false, false>(case, capacity, true),
        "candidate" => run::<true, false>(case, capacity, true),
        _ => panic!("unknown BLK-015 arm"),
    };
    // Requested vector payload sizes, excluding allocator overhead and input/output buffers.
    // The full scan drops views before building metadata. Both arms hold ancestors and metas.
    let persistent = capacity * size_of::<Entry>();
    let masks = capacity * size_of::<u64>();
    let views = capacity * size_of::<PrefixView>();
    let ancestors = capacity * size_of::<usize>();
    let metas = capacity * size_of::<SnapshotMeta>();
    let peak_a = persistent + ancestors + views.max(metas);
    let peak_b = persistent + masks + ancestors + metas;
    let allocations_a = 1 + 3 * result.victims.len();
    let allocations_b = 2 + 2 * result.victims.len();
    let extra = match elapsed {
        Some(ns) => format!(r#""elapsed_ns":{ns}"#),
        None => format!(
            r#""peak_logical_bytes":{},"baseline_peak_vec_bytes":{peak_a},"candidate_peak_vec_bytes":{peak_b},"baseline_vec_allocations":{allocations_a},"candidate_vec_allocations":{allocations_b}"#,
            result.peak_charge
        ),
    };
    println!(
        r#"{{"case":"{case}","arm":"{arm}","mutations":{MUTATIONS},"victims":{:?},"survivors":{:?},{extra}}}"#,
        result.victims, result.survivors
    );
}
