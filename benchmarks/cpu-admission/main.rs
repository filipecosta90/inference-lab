// SPDX-License-Identifier: Apache-2.0
// The Python builder inserts the pinned scheduler source at the marked boundaries.
#![allow(dead_code, unused_variables, private_interfaces)]
use image_prefix::ImageSpan;
use kv_cache::{KV_BLOCK_TOKENS, PagedKvAllocator, block_keys};
use prefix_policy::PrefixView;
use std::collections::{HashMap, VecDeque};
use std::hint::black_box;
use std::sync::{
    Arc, Barrier,
    atomic::{AtomicBool, AtomicU64, Ordering},
};
use std::time::{Duration, Instant};

mod b;
mod e;
mod fixtures;
mod g;
mod h;
mod image_prefix;
mod kv_block;
mod kv_cache;
mod nums;
mod oracle;
mod prefix_policy;
use fixtures::*;
use oracle::*;

type Ranks = [usize; 16];
const SIZE: usize = 32;
const MAX_BATCH: usize = 64;
const GB300_ACTUAL_MAX_CONTEXT_TOKENS: usize = 1_048_576;
#[derive(Clone, Copy, PartialEq)]
enum EngineMode {
    Gb300Full,
    Gb300Probe,
    Mock,
}
struct EngineMetrics {
    dp_pin_hits_total: AtomicU64,
    dp_rebalances_total: AtomicU64,
}
enum StreamEvent {
    Error(String),
    Finished {
        finish_reason: &'static str,
        prompt_tokens: usize,
        cached_tokens: usize,
        output_tokens: usize,
    },
}
#[derive(Clone, Copy)]
struct Tx;
impl Tx {
    fn is_disconnected(self) -> bool {
        false
    }
    fn send(self, _: StreamEvent) {
        panic!("unexpected admission rejection")
    }
}
#[derive(Clone, Copy)]
struct Request<'a> {
    prompt_tokens: &'a [u32],
    cache_salt: Option<&'static str>,
    max_output_tokens: usize,
}
#[derive(Clone, Copy)]
struct Job<'a> {
    req: Request<'a>,
    images: &'a [ImageSpan],
    tx: Tx,
}
struct Active<'a> {
    seq_slot: usize,
    req: Request<'a>,
    images: &'a [ImageSpan],
    blocks: Vec<usize>,
}
fn effective_output_budget(mode: EngineMode, req: &Request) -> usize {
    assert!(mode == EngineMode::Gb300Full);
    req.max_output_tokens
}
include!("helpers.rs");

trait Runner: Sync {
    fn new(world: usize) -> Self;
    fn dp_world_size(&self) -> usize;
    fn dp_attn_enabled(&self) -> bool {
        self.dp_world_size() > 1
    }
    fn dp_rank_free_kv_pages(&self) -> (Ranks, Ranks);
    fn query_dp_l1_owners(&self, tokens: &[u32], salt: Option<&str>) -> Ranks;
    fn add(&self, r: usize, slot: usize, t: &[u32], salt: Option<&str>);
    fn write(&self);
    fn pages(&self, r: usize, n: usize);
}
macro_rules! runner {
    ($module:ident) => {
        impl Runner for ($module::DpL1PrefixIndex, usize) {
            fn new(world: usize) -> Self {
                ($module::DpL1PrefixIndex::new(), world)
            }
            fn dp_world_size(&self) -> usize {
                self.1
            }
            fn dp_rank_free_kv_pages(&self) -> (Ranks, Ranks) {
                self.0.snapshot_free_pages()
            }
            fn query_dp_l1_owners(&self, t: &[u32], s: Option<&str>) -> Ranks {
                self.0.query_owners(t, s)
            }
            fn add(&self, r: usize, i: usize, t: &[u32], s: Option<&str>) {
                self.0.register(r, i, t, s)
            }
            fn write(&self) {
                self.0
                    .register(3, 23, black_box(&[91; 128]), Some("writer"));
                self.0.unregister(3, 23, 23);
            }
            fn pages(&self, r: usize, n: usize) {
                self.0.update_free_pages(r, n, 4096)
            }
        }
    };
}
runner!(e);
runner!(h);
runner!(b);
runner!(g);

// Only the CPU state consumed by the admission path is materialized.
fn batch<I: Runner, const KV: bool, const CHECK: bool>(
    index: &I,
    fixture: &Fixture,
    trace: &mut Vec<Step>,
) -> u64 {
    let dp = fixture.world;
    let mut pool = FreeSlotPool::new(MAX_BATCH, dp);
    let mut running = Vec::with_capacity(MAX_BATCH);
    for _ in 0..fixture.busy {
        let slot = pool.pop_for_rank(0, dp).unwrap();
        running.push(Active {
            seq_slot: slot,
            req: fixture.existing(),
            images: &[],
            blocks: Vec::new(),
        });
    }
    let mut pending = fixture.jobs();
    let mut allocator = PagedKvAllocator::new(if fixture.constrained {
        7
    } else if KV {
        SIZE * (fixture.len.div_ceil(16) + 4)
    } else {
        fixture.len.div_ceil(16) + 2
    });
    let mut reserved = 0;
    let reserved_decode_blocks = &mut reserved;
    let (active, waiting, kv, free_slots) = (&mut running, &mut pending, &mut allocator, &mut pool);
    let runner = Some(black_box(index));
    let metrics: Option<&Arc<EngineMetrics>> = None;
    let max_batch = MAX_BATCH;
    let mode = EngineMode::Gb300Full;
    let mut start = None;
    if KV {
        start = Some(Instant::now());
    }
    // INSERT CLASSIFY
    // INSERT SETUP
    if !KV {
        start = Some(Instant::now());
    }
    // INSERT LOOP
    let (blocks, decode_blocks_needed) = if KV {
        // INSERT KV
        (blocks, decode_blocks_needed)
    } else {
        (Vec::new(), 0)
    };
    let mut observed = [0; 16];
    let mut chosen = 0;
    let mut branch = BYPASS;
    // INSERT SELECT
    if CHECK {
        trace.push(Step {
            observed,
            branch,
            chosen,
            slot: seq_slot,
            loads: rank_active_seqs,
            tokens: rank_active_tokens,
            free: rank_free_slots,
            remaining: free_slots.iter().collect(),
            affinity: batch_prefix_owner.clone(),
            ids: blocks.clone(),
            reserved: *reserved_decode_blocks,
        });
    }
    active.push(Active {
        seq_slot,
        req: job.req,
        images: job.images,
        blocks,
    });
    // INSERT FINISH
    black_box((
        &*active,
        &*waiting,
        &*free_slots,
        &*kv,
        *reserved_decode_blocks,
        rank_active_seqs,
        rank_active_tokens,
        rank_free_slots,
        &batch_prefix_owner,
    ));
    let elapsed = start.unwrap().elapsed().as_nanos() as u64;
    if fixture.constrained {
        assert!(CHECK && KV && active.len() == 1 && waiting.len() == SIZE - 1);
        assert_eq!(*reserved_decode_blocks, 2);
        for (job, original) in waiting.iter().zip(&fixture.requests[1..]) {
            assert_eq!(job.req.prompt_tokens, original.tokens);
        }
    } else {
        assert!(waiting.is_empty() && active.len() == fixture.busy + SIZE);
    }
    assert_eq!(free_slots.total + active.len(), MAX_BATCH);
    if CHECK && KV {
        for a in active.iter() {
            kv.release_blocks(&a.blocks);
        }
        assert_eq!(kv.num_blocks(), kv.free_blocks());
        #[cfg(test)]
        assert!(kv.invariants_hold());
    }
    elapsed
}

fn validate<I: Runner>(f: &Fixture) -> (Vec<Step>, Vec<Step>, [usize; 6]) {
    let index = f.install::<I>();
    let (mut narrow, mut wide) = (vec![], vec![]);
    batch::<I, false, true>(&index, f, &mut narrow);
    batch::<I, true, true>(&index, f, &mut wide);
    let counts = check(f, &narrow, false);
    assert_eq!(counts, check(f, &wide, true));
    (narrow, wide, counts)
}

type E = (e::DpL1PrefixIndex, usize);
type H = (h::DpL1PrefixIndex, usize);
type B = (b::DpL1PrefixIndex, usize);
type G = (g::DpL1PrefixIndex, usize);

fn verify(f: &Fixture) -> [usize; 6] {
    let expected = validate::<E>(f);
    assert_eq!(expected, validate::<H>(f));
    assert_eq!(expected, validate::<B>(f));
    assert_eq!(expected, validate::<G>(f));
    expected.2
}

#[test]
fn routes_and_allocator_match() {
    let mut total = [0; 6];
    for name in CASES {
        let f = Fixture::new(name, 42);
        let counts = verify(&f);
        for i in 0..6 {
            total[i] += counts[i];
        }
        match *name {
            "balanced" => assert_eq!(counts[PIN], 16),
            "lowkv" => assert_eq!(counts[LOW_KV], SIZE),
            "overload" => assert_eq!(counts[LOAD], SIZE),
            "unavailable" => assert_eq!(counts[PIN], 0),
            "single" => assert_eq!(counts[BYPASS], SIZE),
            "warm" => assert!(counts[AFFINITY] > 0),
            "images" | "cold" => assert_eq!(counts[COLD], SIZE),
            _ => (),
        }
    }
    assert!(total.iter().all(|&n| n > 0));
}

#[test]
fn insufficient_blocks_preserve_deferred_queue() {
    let mut f = Fixture::new("cold", 42);
    f.constrained = true;
    fn trial<I: Runner>(fixture: &Fixture) -> Vec<Step> {
        let mut steps = vec![];
        batch::<I, true, true>(&fixture.install::<I>(), fixture, &mut steps);
        assert_eq!(steps.len(), 1);
        steps
    }
    let eager = trial::<E>(&f);
    assert_eq!(eager, trial::<H>(&f));
    assert_eq!(eager, trial::<B>(&f));
    assert_eq!(eager, trial::<G>(&f));
}

#[test]
fn transient_writer_does_not_change_routing() {
    let f = Fixture::new("balanced", 42);
    fn trial<I: Runner>(fixture: &Fixture) {
        let index = fixture.install::<I>();
        index.add(3, 23, &[91; 128], Some("writer"));
        let mut steps = vec![];
        batch::<I, true, true>(&index, fixture, &mut steps);
        check(fixture, &steps, true);
    }
    trial::<E>(&f);
    trial::<H>(&f);
    trial::<B>(&f);
    trial::<G>(&f);
}

fn timed<I: Runner, const KV: bool>(idx: &I, f: &Fixture) -> u64 {
    batch::<I, KV, false>(idx, black_box(f), &mut Vec::new())
}

fn measure<I: Runner, const KV: bool>(f: &Fixture, n: usize, period: u64) -> String {
    let idx = f.install::<I>();
    for _ in 0..4 {
        black_box(timed::<I, KV>(&idx, f));
    }
    if period == 0 {
        let times: Vec<_> = (0..n).map(|_| timed::<I, KV>(&idx, f)).collect();
        return format!("{times:?}");
    }
    for _ in 0..32 {
        idx.write();
    }
    let barrier = Barrier::new(2);
    let done = AtomicBool::new(false);
    std::thread::scope(|scope| {
        let reader = scope.spawn(|| {
            let mut nanos = 0u64;
            let mut batches = 0u64;
            barrier.wait();
            let start = Instant::now();
            while !done.load(Ordering::Acquire) {
                nanos += timed::<I, KV>(&idx, f);
                batches += 1;
            }
            (batches, nanos, start.elapsed().as_nanos())
        });
        let mut writes = Vec::with_capacity(n);
        barrier.wait();
        let start = Instant::now();
        for i in 1..=n {
            let at = start + Duration::from_micros(i as u64 * period);
            while Instant::now() < at {
                std::hint::spin_loop();
            }
            let begin = Instant::now();
            idx.write();
            let end = Instant::now();
            writes.push([
                begin.duration_since(at).as_nanos(),
                end.duration_since(begin).as_nanos(),
            ]);
        }
        done.store(true, Ordering::Release);
        let (count, nanos, elapsed) = reader.join().unwrap();
        format!("[{count},{nanos},{elapsed},{writes:?}]")
    })
}

fn execute<I: Runner>(f: &Fixture, n: usize, period: u64, wide: bool) -> String {
    if wide {
        measure::<I, true>(f, n, period)
    } else {
        measure::<I, false>(f, n, period)
    }
}

fn main() {
    let a: Vec<_> = std::env::args().collect();
    let seed: u64 = a[1].parse().unwrap();
    let order = &a[2];
    let period: u64 = a[3].parse().unwrap();
    for name in &a[4..] {
        let f = Fixture::new(name, seed);
        let counts = verify(&f);
        let n = if period != 0 {
            512
        } else if f.len >= 8192 {
            4
        } else {
            96
        };
        for wide in [seed % 2 == 0, seed % 2 != 0] {
            if period != 0 && !wide {
                continue;
            }
            let mut runs = Vec::new();
            for arm in order.chars() {
                let samples = match arm {
                    'E' | 'C' | 'D' | 'F' => execute::<E>(&f, n, period, wide),
                    'H' | 'I' => execute::<H>(&f, n, period, wide),
                    'B' | 'J' => execute::<B>(&f, n, period, wide),
                    'G' | 'A' => execute::<G>(&f, n, period, wide),
                    _ => panic!(),
                };
                runs.push(format!(r#""{arm}":{samples}"#));
            }
            println!(
                r#"{{"case":"{name}","seed":{seed},"kv":{wide},"period":{period},"counts":{counts:?},"runs":{{{}}}}}"#,
                runs.join(",")
            );
        }
    }
}
