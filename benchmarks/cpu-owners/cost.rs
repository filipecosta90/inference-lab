// SPDX-License-Identifier: Apache-2.0
// Included in the extracted chain module only. This fixture has a permanent
// first matching chain. Never use a preselected guide for arbitrary live data.
pub(crate) mod costs {
    use super::{DpL1PrefixIndex, L1_FNV_OFFSET, l1_hash_block};
    use crate::{Owners, branch, lazy};
    use std::hint::{black_box, spin_loop};
    use std::sync::atomic::{AtomicUsize, Ordering};
    use std::sync::{Arc, Barrier};
    use std::thread;
    use std::time::{Duration, Instant};

    const DEPTHS: [usize; 5] = [64, 512, 4096, 16384, 32704];

    // Modes 0..11 share a single function. Bits 0 and 1 toggle Arc and
    // repeated search. Higher bits select held, adjacent or split guards.
    #[inline(never)]
    fn probe(index: &DpL1PrefixIndex, pinned: &Arc<[u64]>, q: &[u32], mode: u8) -> Owners {
        let first = l1_hash_block(L1_FNV_OFFSET, &q[..64]);
        let mut entries = index.entries.read();
        let eligible =
            |e: &&super::DpL1Entry| e.salt.is_none() && e.block_hashes.first() == Some(&first);
        let Some(initial) = entries.iter().find(eligible) else {
            return [0; 16];
        };
        let mut hashes = Vec::with_capacity((q.len() - 1) / 64);
        hashes.push(first);
        let table = black_box(entries.as_slice());
        let selected = if mode & 2 != 0 {
            // Force a second traversal even though no mutation can occur yet.
            table.iter().find(eligible).unwrap()
        } else {
            initial
        };
        let source = black_box(&selected.block_hashes);
        #[cfg(test)]
        assert!(Arc::ptr_eq(source, pinned));
        let owned = (mode & 1 != 0).then(|| Arc::clone(source));
        let guide = black_box(owned.as_ref().unwrap_or(pinned));
        let lock = mode >> 2;
        let mut held = Some(entries);
        if lock == 2 {
            drop(held.take());
        }
        #[cfg(test)]
        {
            assert_eq!(Arc::strong_count(pinned), 2 + usize::from(mode & 1 != 0));
            assert_eq!(index.entries.try_write().is_some(), lock == 2);
        }
        let mut hash = first;
        for (block, &expected) in q[64..q.len() - 1].chunks_exact(64).zip(&guide[1..]) {
            hash = l1_hash_block(hash, block);
            hashes.push(hash);
            if hash != expected {
                break;
            }
        }
        drop(owned);
        if lock == 1 {
            drop(held.take());
        }
        entries = held.unwrap_or_else(|| index.entries.read());
        let mut owners = [0; 16];
        for e in entries.iter() {
            if e.salt.is_some() || e.block_hashes.first() != Some(&first) {
                continue;
            }
            let common = hashes.len().min(e.block_hashes.len());
            let mut m = 1;
            while m < common && hashes[m] == e.block_hashes[m] {
                m += 1;
            }
            owners[e.rank] = owners[e.rank].max(m * 64);
        }
        owners
    }

    fn expected(position: usize, depth: usize, present: bool) -> Owners {
        let mut v = [0; 16];
        if position == 0 {
            v[..4].fill(depth);
        } else {
            v[(position - 1) / 23] = depth;
        }
        if present {
            v[4] = depth.min(128);
        }
        v
    }

    #[test]
    fn factors_keep_one_correct_view() {
        for position in [0, 1, 92] {
            let idx = DpL1PrefixIndex::new();
            for n in 0..92 {
                let pos = if position != 0 && n + 1 != position {
                    0
                } else {
                    32767
                };
                idx.register(n / 23, n % 23, &branch(32768, pos, 100 + n as u32), None);
            }
            let pinned = idx.entries.read()[position.saturating_sub(1)]
                .block_hashes
                .clone();
            for present in [false, true] {
                if present {
                    idx.register(4, 0, &[7; 128], None);
                }
                for d in DEPTHS {
                    let q = branch(32769, d, 11);
                    for mode in 0..12 {
                        assert_eq!(
                            probe(&idx, &pinned, &q, mode),
                            expected(position, d, present)
                        );
                        assert_eq!(Arc::strong_count(&pinned), 2);
                        assert!(idx.entries.try_write().is_some());
                    }
                }
            }
        }
    }

    type Reads = [[u64; 6]; 2];

    fn measure(
        patterns: &[Vec<usize>],
        position: usize,
        active: bool,
        gaps: &[u64],
        query: impl Fn(usize) -> Owners + Sync,
        update: impl Fn(),
    ) -> (Vec<Reads>, Vec<[u64; 2]>) {
        let barrier = Barrier::new(patterns.len() + 1);
        let phase = AtomicUsize::new(0);
        let absent = DEPTHS.map(|d| expected(position, d, false));
        let present = DEPTHS.map(|d| expected(position, d, true));
        for _ in 0..32 {
            update();
        }
        thread::scope(|scope| {
            let handles: Vec<_> = patterns
                .iter()
                .map(|pattern| {
                    let (query, phase, barrier) = (&query, &phase, &barrier);
                    scope.spawn(move || {
                        for &i in pattern {
                            assert_eq!(query(i), absent[i]);
                        }
                        let mut counts = [[0u64; 6]; 2];
                        let mut current = 0;
                        barrier.wait();
                        let mut begin = Instant::now();
                        for &i in pattern.iter().cycle() {
                            let next = phase.load(Ordering::Acquire);
                            if next != current {
                                let now = Instant::now();
                                counts[current][5] = now.duration_since(begin).as_nanos() as u64;
                                if next == 2 {
                                    break;
                                }
                                current = next;
                                begin = now;
                            }
                            let v = query(i);
                            assert!(v == absent[i] || (active && v == present[i]));
                            counts[current][i] += 1;
                        }
                        counts
                    })
                })
                .collect();
            let mut events = Vec::with_capacity(gaps.len());
            barrier.wait();
            let mut due = Instant::now();
            for (i, &gap) in gaps.iter().enumerate() {
                due += Duration::from_micros(gap);
                while Instant::now() < due {
                    spin_loop();
                }
                if active {
                    let start = Instant::now();
                    update();
                    events.push([
                        start.duration_since(due).as_nanos() as u64,
                        start.elapsed().as_nanos() as u64,
                    ]);
                }
                if i == 511 {
                    phase.store(1, Ordering::Release);
                }
            }
            phase.store(2, Ordering::Release);
            let reads = handles.into_iter().map(|h| h.join().unwrap()).collect();
            (reads, events)
        })
    }

    pub(crate) fn compare(order: &str, mut args: impl Iterator<Item = String>) {
        let flags = args.next().unwrap();
        let position: usize = match flags.as_bytes()[0] {
            b'l' => 92,
            b'f' => 1,
            _ => 0,
        };
        let active = flags.contains('w');
        let gaps: Vec<u64> = args
            .next()
            .unwrap()
            .split(',')
            .map(|s| s.parse().unwrap())
            .collect();
        let patterns: Vec<Vec<usize>> = args
            .map(|s| s.bytes().map(|b| (b - b'0') as usize).collect())
            .collect();
        assert_eq!(gaps.len(), 1024);
        assert!(
            patterns
                .iter()
                .all(|p| p.len() == 100 && p.iter().all(|&i| i < 5))
        );
        let prompts = DEPTHS.map(|d| branch(32769, d, 11));
        let idx = DpL1PrefixIndex::new();
        let reference = lazy::DpL1PrefixIndex::new();
        for n in 0..92 {
            let pos = if position != 0 && n + 1 != position {
                0
            } else {
                32767
            };
            let tokens = branch(32768, pos, 100 + n as u32);
            idx.register(n / 23, n % 23, &tokens, None);
            reference.register(n / 23, n % 23, &tokens, None);
        }
        let pinned = idx.entries.read()[position.saturating_sub(1)]
            .block_hashes
            .clone();
        let mut runs = Vec::new();
        for arm in order.chars() {
            let mode = arm.to_digit(16).unwrap() as u8;
            let query = |i: usize| {
                let q = black_box(prompts[i].as_slice());
                match mode {
                    12 => reference.query_owners(q, None),
                    13 => idx.query_owners(q, None),
                    _ => probe(&idx, &pinned, q, mode),
                }
            };
            macro_rules! evaluate {
                ($table:expr) => {{
                    let insert = || $table.register(4, 0, black_box(&[7; 128]), None);
                    let remove = || $table.unregister(4, 0, 0);
                    for (i, &d) in DEPTHS.iter().enumerate() {
                        assert_eq!(query(i), expected(position, d, false));
                        insert();
                        assert_eq!(query(i), expected(position, d, true));
                        remove();
                    }
                    measure(&patterns, position, active, &gaps, query, || {
                        insert();
                        remove();
                    })
                }};
            }
            let (reads, writes) = if mode == 12 {
                evaluate!(reference)
            } else {
                evaluate!(idx)
            };
            assert_eq!(Arc::strong_count(&pinned), 2);
            assert_eq!(query(4), expected(position, DEPTHS[4], false));
            runs.push(format!(
                r#"{{"arm":"{arm}","reads":{reads:?},"writes_ns":{writes:?}}}"#
            ));
        }
        println!(r#"{{"order":"{order}","runs":[{}]}}"#, runs.join(","));
    }
}
