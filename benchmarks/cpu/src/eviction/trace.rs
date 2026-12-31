// SPDX-License-Identifier: Apache-2.0
//! BLK-015. Run one entire deterministic trace in a fresh process.
use super::*;
use std::hint::black_box;
use std::time::Instant;

const MUTATIONS: usize = 1000;
const SCAN: u8 = 0;
const SHARED: u8 = 1;
const GUARDED: u8 = 2;

fn inputs(case: &str, capacity: usize) -> Vec<Entry> {
    (0..(MUTATIONS + capacity) / 2)
        .map(|id| {
            let holdout = matches!(case, "late64" | "mixed64" | "tenants64" | "early64");
            let offset = if holdout {
                (id * 397 + 83) % 541
            } else {
                (id * 17) % 541
            };
            let mut item = if matches!(case, "uniform64" | "uniformearly64") {
                Entry::new(32768)
            } else if case == "two64" {
                Entry::new(32768 + 512 * (id % 2))
            } else if case == "short64" {
                Entry::new(128 + 2 * ((id * 331 + 7) % 541))
            } else if case == "siblings64" {
                Entry::new(4096 + 2 * ((id * 331 + 7) % 541))
            } else {
                Entry::new(32768 + 2 * offset)
            };
            match case {
                "siblings64" => {
                    // Same leading template, then siblings diverge at different offsets.
                    item.tokens[39] = (id % 7) as u32;
                    item.tokens[300 + id % 120] = 100 + id as u32;
                }
                "uniform64" | "two64" => item.tokens[32621] = id as u32,
                "early64" | "uniformearly64" => item.tokens[1] = id as u32,
                "late64" => item.tokens[32179] = id as u32,
                "mixed64" => {
                    // One unrelated family, plus five branches with long shared text.
                    if id % 6 == 0 {
                        item.tokens[0] = 81;
                    }
                    item.tokens[19803] = (id % 6) as u32;
                }
                "tenants64" => item.salt = [None, Some("A"), Some("B")][id % 3],
                _ => (),
            }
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
fn run<const INDEXED: bool, const AUDIT: bool, const POLICY: u8>(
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
                if POLICY == GUARDED {
                    common::compute_shorter_ancestors(&views)
                } else if POLICY == SHARED {
                    common::unguarded(&views)
                } else {
                    compute_shorter_ancestors(&views)
                }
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

pub fn replay(label: &str, arm: &str) {
    let (case, shared) = match label
        .strip_prefix("shared-")
        .or_else(|| label.strip_prefix("guarded-"))
    {
        Some(name) => (name, true),
        None => (label, false),
    };
    let capacity = match case {
        "short64" | "siblings64" | "uniform64" | "uniformearly64" | "two64" => 64,
        "nested8" => 8,
        "nested32" => 32,
        "nested64" | "disjoint64" | "protected64" | "early64" | "late64" | "tenants64"
        | "mixed64" => 64,
        _ => panic!("unknown BLK-015 fixture"),
    };
    let (result, elapsed) = match arm {
        "check" => {
            let (baseline, _) = run::<false, true, SCAN>(case, capacity, false);
            let (candidate, _) = run::<true, true, SCAN>(case, capacity, false);
            assert_eq!(baseline, candidate);
            // Also cover the exact two loops used in timing, without reading the clock.
            for actual in [
                run::<false, false, SCAN>(case, capacity, false).0,
                run::<true, false, SCAN>(case, capacity, false).0,
                if label.starts_with("guarded-") {
                    run::<false, false, GUARDED>(case, capacity, false).0
                } else {
                    run::<false, false, SHARED>(case, capacity, false).0
                },
            ] {
                assert_eq!(actual.victims, baseline.victims);
                assert_eq!(actual.survivors, baseline.survivors);
            }
            (baseline, None)
        }
        "baseline" => run::<false, false, SCAN>(case, capacity, true),
        "candidate" if label.starts_with("guarded-") => {
            run::<false, false, GUARDED>(case, capacity, true)
        }
        "candidate" if shared => run::<false, false, SHARED>(case, capacity, true),
        "candidate" => run::<true, false, SCAN>(case, capacity, true),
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
    let (peak_b, allocations_b) = if shared {
        (peak_a, allocations_a)
    } else {
        (peak_b, allocations_b)
    };
    let extra = match elapsed {
        Some(ns) => format!(r#""elapsed_ns":{ns}"#),
        None => format!(
            r#""peak_logical_bytes":{},"baseline_peak_vec_bytes":{peak_a},"candidate_peak_vec_bytes":{peak_b},"baseline_vec_allocations":{allocations_a},"candidate_vec_allocations":{allocations_b}"#,
            result.peak_charge
        ),
    };
    println!(
        r#"{{"case":"{label}","arm":"{arm}","mutations":{MUTATIONS},"victims":{:?},"survivors":{:?},{extra}}}"#,
        result.victims, result.survivors
    );
}
