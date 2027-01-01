// SPDX-License-Identifier: Apache-2.0
//! BLK-015. Query cost and contention with a live writer on a separate rank.
use super::{After, Owners, branch, lazy::DpL1PrefixIndex as Lazy};
use std::hint::black_box;
use std::sync::{
    Barrier,
    atomic::{AtomicBool, Ordering},
};
use std::thread;
use std::time::{Duration, Instant};

fn timed(batch: usize, mut query: impl FnMut() -> Owners, expected: Owners) -> u128 {
    let mut last = [0; 16];
    let start = Instant::now();
    for _ in 0..batch {
        last = black_box(query());
    }
    let elapsed = start.elapsed().as_nanos();
    assert_eq!(last, expected);
    elapsed
}

pub fn compare(case: &str, reverse: bool) {
    let before = After::new();
    let after = Lazy::new();
    if let Some(name) = case.strip_prefix("lock-") {
        contention(name, reverse, before, after);
        return;
    }
    let (ranks, slots, n, batch) = match case {
        "empty" => (0, 0, 512, 4096),
        "miss" | "salt" => (4, 64, 512, 1024),
        "short" => (4, 64, 512, 512),
        "one" | "one-deep" => (1, 1, 32768, 16),
        "million" | "million-deep" => (2, 1, 1048575, 1),
        "shared" | "deep" | "mixed" | "hit" | "shallow" | "tenants" => (4, 23, 32768, 16),
        _ => panic!("invalid fixture"),
    };
    let mut expected = [0; 16];
    let salt = matches!(case, "salt" | "tenants").then_some("tenant");
    for rank in 0..ranks {
        for slot in 0..slots {
            let at = match case {
                "miss" => 0,
                "deep" | "one-deep" | "million-deep" => n - 1,
                "mixed" => [64, 512, 4096, 16384][rank],
                "tenants" if slot % 3 != 0 => n - 1,
                _ => 64,
            };
            let id = 100 + (rank * slots + slot) as u32;
            let key = if case == "tenants" && slot % 3 == 0 {
                salt
            } else {
                None
            };
            let mut s = branch(n, at, id);
            let mut matched = at / 64 * 64;
            if case == "hit" && rank == 3 && slot == slots - 1 {
                s[at] = 7;
                matched = n;
            }
            if case == "shallow" {
                s.truncate(65 + slot);
            }
            if key == salt {
                expected[rank] = expected[rank].max(matched);
            }
            before.register(rank, slot, &s, key);
            after.register(rank, slot, &s, key);
        }
    }
    let q = vec![7; n + 1];
    let a = || before.query_owners(black_box(&q), black_box(salt));
    let b = || after.query_owners(black_box(&q), black_box(salt));
    assert_eq!(a(), expected);
    assert_eq!(b(), expected);
    let mut ns = [Vec::with_capacity(30), Vec::with_capacity(30)];
    for cycle in 0..50 {
        let first = usize::from(reverse) ^ (cycle % 2);
        for arm in [first, 1 - first] {
            let elapsed = if arm == 0 {
                timed(batch, a, expected)
            } else {
                timed(batch, b, expected)
            };
            if cycle >= 20 {
                ns[arm].push(elapsed);
            }
        }
    }
    println!(
        r#"{{"case":"{case}","reverse":{reverse},"batch":{batch},"decision":{expected:?},"ns":{ns:?}}}"#
    );
}

fn run_threads(
    delays: &[u64],
    readers: usize,
    expected: Owners,
    read: impl Fn() -> Owners + Sync,
    update: impl Fn(),
) -> (u128, Vec<usize>, Vec<u128>, Vec<u128>) {
    let ready = Barrier::new(readers + 1);
    let stopped = AtomicBool::new(false);
    thread::scope(|scope| {
        let handles: Vec<_> = (0..readers)
            .map(|_| {
                scope.spawn(|| {
                    for _ in 0..32 {
                        assert_eq!(read(), expected);
                    }
                    ready.wait();
                    let mut count = 0;
                    while !stopped.load(Ordering::Acquire) {
                        let mut observed = read();
                        // The transient entry on rank four may be present or absent.
                        assert!(matches!(observed[4], 0 | 128));
                        observed[4] = 0;
                        assert_eq!(observed, expected);
                        count += 1;
                    }
                    count
                })
            })
            .collect();
        let mut sleeps = Vec::with_capacity(256);
        let mut writes = Vec::with_capacity(256);
        ready.wait();
        let start = Instant::now();
        for &delay in delays {
            let start_sleep = Instant::now();
            thread::sleep(Duration::from_micros(delay));
            sleeps.push(start_sleep.elapsed().as_nanos());
            let t = Instant::now();
            update();
            writes.push(t.elapsed().as_nanos());
        }
        let elapsed = start.elapsed().as_nanos();
        stopped.store(true, Ordering::Release);
        let counts = handles.into_iter().map(|h| h.join().unwrap()).collect();
        (elapsed, counts, writes, sleeps)
    })
}

fn contention(name: &str, reverse: bool, before: After, after: Lazy) {
    let (pace, fixture) = name.split_once(':').unwrap_or(("100", name));
    let mut delays = if pace == "jitter" {
        // Paired offsets sum to 200 us. Shuffle once, outside measurement.
        (0..128)
            .flat_map(|i| [25 + i * 75 / 127, 175 - i * 75 / 127])
            .collect()
    } else {
        vec![pace.parse::<u64>().unwrap(); 256]
    };
    if pace == "jitter" {
        let mut seed = 17u64;
        for i in (1..delays.len()).rev() {
            seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1);
            delays.swap(i, (seed >> 32) as usize % (i + 1));
        }
    }
    let (shape, n) = fixture.split_once('-').unwrap();
    let readers = n.parse::<usize>().unwrap();
    let q = vec![7; 32769];
    let mut expected = [0; 16];
    let at = match shape {
        "shared" => 64,
        "deep" => 32767,
        _ => panic!("invalid shape"),
    };
    expected[..4].fill(at / 64 * 64);
    for rank in 0..4 {
        for slot in 0..23 {
            let s = branch(32768, at, (rank * 23 + slot + 100) as u32);
            before.register(rank, slot, &s, None);
            after.register(rank, slot, &s, None);
        }
    }
    let mut results = Vec::new();
    for arm in [usize::from(reverse), 1 - usize::from(reverse)] {
        macro_rules! run {
            ($idx:ident) => {{
                let query = || $idx.query_owners(black_box(&q), None);
                let update = || {
                    $idx.register(4, 0, black_box(&q[..128]), None);
                    $idx.unregister(4, 0, 0);
                };
                for _ in 0..32 {
                    update();
                }
                let result = run_threads(&delays, readers, expected, query, update);
                assert_eq!(query(), expected);
                result
            }};
        }
        let (elapsed, counts, writes, sleeps) = if arm == 0 { run!(before) } else { run!(after) };
        results.push(format!(
            r#"{{"arm":{arm},"elapsed_ns":{elapsed},"reads":{counts:?},"writes_ns":{writes:?},"sleeps_ns":{sleeps:?}}}"#
        ));
    }
    println!(
        r#"{{"name":"{name}","runs":[{},{}]}}"#,
        results[0], results[1]
    );
}

#[test]
fn mixed_depths_match_both_insertion_orders() {
    // Mismatches either side of block boundaries and of the prompt's strict cap.
    let q = vec![7; 4097];
    let mut keys = Vec::new();
    for pos in [
        0, 63, 64, 65, 127, 128, 129, 255, 256, 512, 1023, 2048, 3072, 4095, 4096,
    ] {
        keys.push(branch(q.len(), pos, 11));
    }
    for _ in 0..2 {
        let a = After::new();
        let b = Lazy::new();
        let mut live = vec![vec![]; 4];
        for (i, s) in keys.iter().enumerate() {
            let r = i % 4;
            let salt = if i % 3 == 0 { Some("x") } else { None };
            a.register(r, i / 4, s, salt);
            b.register(r, i / 4, s, salt);
            live[r].push((s.clone(), salt));
        }
        for n in (0..=q.len()).filter(|n| n % 64 <= 1 || n % 64 == 63) {
            for salt in [Some("x"), None, Some("absent")] {
                let target = super::oracle(&live, &q[..n], salt);
                assert_eq!(a.query_owners(&q[..n], salt), target);
                assert_eq!(b.query_owners(&q[..n], salt), target);
            }
        }
        keys.reverse();
    }
}
