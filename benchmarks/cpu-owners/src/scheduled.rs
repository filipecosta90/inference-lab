// SPDX-License-Identifier: Apache-2.0
//! Immutable writer deadlines and per-reader mixed-prefix traces.
use super::{After, Owners, branch, lazy::DpL1PrefixIndex as Lazy};
use std::hint::{black_box, spin_loop};
use std::sync::{
    Barrier,
    atomic::{AtomicBool, Ordering},
};
use std::thread;
use std::time::{Duration, Instant};

const DEPTHS: [usize; 5] = [64, 512, 4096, 16384, 32704];

fn check(mut observed: Owners, depth: usize) {
    // Rank 4 can be seen before, during or after its insert/remove pair.
    let temporary = observed[4];
    assert!(temporary == 0 || temporary == depth.min(128));
    observed[4] = 0;
    let mut expected = [0; 16];
    expected[..4].fill(depth);
    assert_eq!(observed, expected);
}

fn run(
    deadlines: &[Duration],
    patterns: &[Vec<usize>],
    query: impl Fn(usize) -> Owners + Sync,
    update: impl Fn(),
) -> (Vec<[u64; 2]>, Vec<[u64; 6]>) {
    let ready = Barrier::new(patterns.len() + 1);
    let stopped = AtomicBool::new(false);
    for _ in 0..32 {
        update();
    }
    thread::scope(|scope| {
        let handles: Vec<_> = patterns
            .iter()
            .map(|pattern| {
                let (query, ready, stopped) = (&query, &ready, &stopped);
                scope.spawn(move || {
                    for &i in pattern {
                        check(query(i), DEPTHS[i]);
                    }
                    let mut counts = [0; 6];
                    ready.wait();
                    let begin = Instant::now();
                    for &i in pattern.iter().cycle() {
                        if stopped.load(Ordering::Acquire) {
                            break;
                        }
                        check(query(i), DEPTHS[i]);
                        counts[i] += 1;
                    }
                    counts[5] = begin.elapsed().as_nanos() as u64;
                    counts
                })
            })
            .collect();
        let mut writes = Vec::with_capacity(deadlines.len());
        ready.wait();
        let epoch = Instant::now();
        // One FIFO writer. A late start does not move or discard any future arrival.
        for &due in deadlines {
            let at = epoch + due;
            while Instant::now() < at {
                spin_loop();
            }
            let start = Instant::now();
            update();
            let finish = Instant::now();
            writes.push([
                start.duration_since(at).as_nanos() as u64,
                finish.duration_since(start).as_nanos() as u64,
            ]);
        }
        stopped.store(true, Ordering::Release);
        let counts = handles.into_iter().map(|h| h.join().unwrap()).collect();
        (writes, counts)
    })
}

pub fn compare(shape: &str, reverse: bool, mut args: impl Iterator<Item = String>) {
    let gaps = args.next().unwrap();
    let mut due = Duration::ZERO;
    let deadlines: Vec<_> = gaps
        .split(',')
        .map(|s| {
            let gap = s.parse().unwrap();
            assert!(gap > 0);
            due += Duration::from_micros(gap);
            due
        })
        .collect();
    let patterns: Vec<Vec<_>> = args
        .map(|s| s.bytes().map(|b| usize::from(b - b'0')).collect())
        .collect();
    assert_eq!(deadlines.len(), 512);
    assert!(
        patterns
            .iter()
            .all(|p| p.len() == 100 && p.iter().all(|&i| i < 5))
    );
    let prompts = DEPTHS.map(|depth| branch(32769, depth, 11));
    let transient = [7; 128];
    let mut runs = Vec::new();
    for arm in [usize::from(reverse), 1 - usize::from(reverse)] {
        macro_rules! evaluate {
            ($index:expr) => {{
                let idx = $index;
                for rank in 0..4 {
                    for slot in 0..23 {
                        let s = branch(32768, 32767, 100 + (rank * 23 + slot) as u32);
                        idx.register(rank, slot, &s, None);
                    }
                }
                let query = |i: usize| idx.query_owners(black_box(&prompts[i]), None);
                let update = || {
                    idx.register(4, 0, black_box(&transient), None);
                    idx.unregister(4, 0, 0);
                };
                for (i, &depth) in DEPTHS.iter().enumerate() {
                    let mut expected = [0; 16];
                    expected[..4].fill(depth);
                    assert_eq!(query(i), expected);
                    idx.register(4, 0, &transient, None);
                    expected[4] = depth.min(128);
                    assert_eq!(query(i), expected);
                    idx.unregister(4, 0, 0);
                }
                let result = run(&deadlines, &patterns, query, update);
                for i in 0..5 {
                    assert_eq!(query(i)[4], 0);
                }
                result
            }};
        }
        let (writes, counts) = if arm == 0 {
            evaluate!(After::new())
        } else {
            evaluate!(Lazy::new())
        };
        runs.push(format!(
            r#"{{"arm":{arm},"writes_ns":{writes:?},"reads":{counts:?}}}"#
        ));
    }
    println!(r#"{{"shape":"{shape}","runs":[{},{}]}}"#, runs[0], runs[1]);
}
