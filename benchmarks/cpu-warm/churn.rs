// SPDX-License-Identifier: Apache-2.0
use super::*;
use std::collections::BTreeSet;

struct Stream {
    f: Fixture,
    batches: Vec<Vec<Input>>,
    capacity: usize,
    warmup: usize,
}

impl Stream {
    fn new(len: usize, stride: usize, scale: usize, mut seed: u64) -> Self {
        let f = Fixture::new(&format!("n{len}").replace("n65", "balanced"), seed);
        let capacity = SIZE * (len.div_ceil(KV_BLOCK_TOKENS) + 2) * scale;
        let (warmup, n) = if len >= 8192 { (8, 16) } else { (16, 80) };
        let mut batches = vec![];
        for batch in 0..warmup + n {
            let mut jobs = vec![];
            for i in 0..SIZE {
                let (key, salt) = if i < 16 {
                    let r = i % 4;
                    (r, f.residents[23 * r].3)
                } else {
                    // Same token IDs as hot requests for keys 0..3, disjoint salt.
                    ((batch * stride + i - 16) % 64, Some("isolated"))
                };
                let mut t = tokens(len, key);
                if len % 16 != 0 {
                    t[len - 1] = 9000 + (batch * SIZE + i) as u32;
                }
                jobs.push(Input {
                    tokens: t,
                    salt,
                    images: vec![],
                });
            }
            for i in (1..SIZE).rev() {
                seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1);
                jobs.swap(i, ((seed >> 32) as usize) % (i + 1));
            }
            batches.push(jobs);
        }
        Self {
            f,
            batches,
            capacity,
            warmup,
        }
    }
    fn next<I: Runner, const CHECK: bool>(
        &mut self,
        i: usize,
        index: &I,
        pool: &mut PagedKvAllocator,
        trace: &mut Vec<Step>,
    ) -> (u64, u64) {
        let jobs = &mut self.batches[i];
        std::mem::swap(jobs, &mut self.f.requests);
        let result = with_pool::<I, true, CHECK>(index, black_box(&self.f), trace, pool);
        if CHECK {
            check(&self.f, trace, true);
        }
        std::mem::swap(jobs, &mut self.f.requests);
        result
    }
}

// For this generator, token zero identifies the entire run of complete blocks.
// Partial tail tokens are always private. Include salt and depth in the identity.
type Key = (u32, Salt, usize);
struct Model {
    queue: BTreeSet<(usize, usize)>,
    age: Vec<usize>,
    stamp: usize,
    ids: HashMap<Key, usize>,
    keys: Vec<Option<Key>>,
    refs: Vec<usize>,
}
impl Model {
    fn new(n: usize) -> Self {
        Self {
            queue: (0..n).map(|id| (id, id)).collect(),
            age: (0..n).collect(),
            stamp: n,
            ids: HashMap::new(),
            keys: vec![None; n],
            refs: vec![0; n],
        }
    }
    fn compare(
        &mut self,
        jobs: &[Input],
        trace: &[Step],
        pool: &PagedKvAllocator,
        before: (u64, u64),
    ) -> [usize; 5] {
        let (mut resurrected, mut shared, mut evictions, mut misses) = (0, 0, 0, 0);
        for (request, row) in jobs.iter().zip(trace) {
            let mut matching = true;
            let len = request.tokens.len();
            for (depth, &observed) in row.ids.iter().enumerate() {
                let key = (request.tokens[0], request.salt, depth);
                let mut hit = None;
                if matching && (depth + 1) * 16 < len {
                    hit = self.ids.get(&key).copied();
                    if hit.is_none() {
                        matching = false;
                        misses += 1;
                    }
                }
                let id = if let Some(id) = hit {
                    if self.refs[id] == 0 {
                        assert!(self.queue.remove(&(self.age[id], id)));
                        resurrected += 1;
                    } else {
                        shared += 1;
                    }
                    id
                } else {
                    // An indexed orphan after an earlier miss stays private on allocation.
                    let attach = (depth + 1) * 16 <= len && !self.ids.contains_key(&key);
                    let (_, id) = self.queue.pop_first().unwrap();
                    assert_eq!(self.refs[id], 0);
                    if let Some(old) = self.keys[id].take() {
                        assert_eq!(self.ids.remove(&old), Some(id));
                        evictions += 1;
                    }
                    if attach {
                        self.keys[id] = Some(key);
                        assert_eq!(self.ids.insert(key, id), None);
                    }
                    id
                };
                assert_eq!(id, observed);
                self.refs[id] += 1;
            }
        }
        for row in trace {
            for &id in &row.ids {
                self.refs[id] -= 1;
                if self.refs[id] == 0 {
                    self.age[id] = self.stamp;
                    self.queue.insert((self.stamp, id));
                    self.stamp += 1;
                }
            }
        }
        assert_eq!(
            pool.lru(),
            self.queue.iter().map(|&(_, id)| id).collect::<Vec<_>>()
        );
        assert_eq!(pool.indexed(), self.ids.len());
        assert_eq!(pool.cache_hits - before.0, (resurrected + shared) as u64);
        assert_eq!(pool.cache_misses - before.1, misses as u64);
        assert!(pool.invariants_hold());
        [resurrected, shared, evictions, misses, self.ids.len()]
    }
}

fn verify(stream: &mut Stream, reset: bool) -> Vec<[usize; 5]> {
    let e = stream.f.install::<E>();
    let g = stream.f.install::<G>();
    let n = stream.capacity;
    let mut m = Model::new(n);
    let mut ep = PagedKvAllocator::new(n);
    let mut gp = PagedKvAllocator::new(n);
    let mut stats = vec![];
    for i in 0..stream.batches.len() {
        if reset && i != 0 {
            ep = PagedKvAllocator::new(n);
            gp = PagedKvAllocator::new(n);
            m = Model::new(n);
        }
        let before = (ep.cache_hits, ep.cache_misses);
        let (mut left, mut right) = (vec![], vec![]);
        stream.next::<E, true>(i, &e, &mut ep, &mut left);
        stream.next::<G, true>(i, &g, &mut gp, &mut right);
        assert_eq!(left, right);
        let counters = m.compare(&stream.batches[i], &left, &ep, before);
        assert_eq!(
            (ep.cache_hits, ep.cache_misses, ep.indexed()),
            (gp.cache_hits, gp.cache_misses, gp.indexed())
        );
        assert!(gp.invariants_hold());
        assert_eq!(ep.lru(), gp.lru());
        if reset || i == 0 {
            assert_eq!(counters[0], 0);
        }
        stats.push(counters);
    }
    stats
}

fn fixed<I: Runner>(stream: &mut Stream, reset: bool, stats: &[[usize; 5]]) -> String {
    let index = stream.f.install::<I>();
    let mut pool = PagedKvAllocator::new(stream.capacity);
    let mut rows = Vec::with_capacity(stream.batches.len());
    for (i, c) in stats.iter().enumerate() {
        if reset && i != 0 {
            pool = PagedKvAllocator::new(stream.capacity);
        }
        let before = (pool.cache_hits, pool.cache_misses);
        let (ns, release) = stream.next::<I, false>(i, &index, &mut pool, &mut vec![]);
        assert_eq!(pool.cache_hits - before.0, (c[0] + c[1]) as u64);
        assert_eq!(pool.cache_misses - before.1, c[3] as u64);
        assert_eq!(pool.indexed(), c[4]);
        rows.push([ns, release]);
    }
    format!("{rows:?}")
}

fn concurrent<I: Runner>(stream: &mut Stream, period: u64) -> String {
    let index = stream.f.install::<I>();
    let mut pool = PagedKvAllocator::new(stream.capacity);
    for i in 0..stream.warmup {
        stream.next::<I, false>(i, &index, &mut pool, &mut vec![]);
    }
    for _ in 0..32 {
        index.write();
    }
    let barrier = Barrier::new(2);
    let done = AtomicBool::new(false);
    std::thread::scope(|scope| {
        let reader = scope.spawn(|| {
            let (mut count, mut ns, mut release) = (0, 0, 0);
            let before = (pool.cache_hits, pool.cache_misses);
            barrier.wait();
            let start = Instant::now();
            while !done.load(Ordering::Acquire) {
                let i = stream.warmup + count % (stream.batches.len() - stream.warmup);
                let (a, b) = stream.next::<I, false>(i, &index, &mut pool, &mut vec![]);
                count += 1;
                ns += a;
                release += b;
            }
            (
                count,
                ns,
                start.elapsed().as_nanos(),
                release,
                pool.cache_hits - before.0,
                pool.cache_misses - before.1,
            )
        });
        let mut writes = Vec::with_capacity(512);
        barrier.wait();
        let start = Instant::now();
        for j in 1..=512 {
            let deadline = start + Duration::from_micros(j * period);
            while Instant::now() < deadline {
                std::hint::spin_loop();
            }
            let begin = Instant::now();
            index.write();
            let end = Instant::now();
            writes.push([
                begin.duration_since(deadline).as_nanos(),
                end.duration_since(begin).as_nanos(),
            ]);
        }
        done.store(true, Ordering::Release);
        let (count, ns, elapsed, release, hits, misses) = reader.join().unwrap();
        format!("[{count},{ns},{elapsed},{writes:?},{release},{hits},{misses}]")
    })
}

pub fn run() {
    let a: Vec<_> = std::env::args().collect();
    let seed: u64 = a[1].parse().unwrap();
    let order = &a[2];
    let period: u64 = a[3].parse().unwrap();
    for config in &a[4..] {
        let p: Vec<_> = config.split(',').collect();
        let name = p[0];
        let mut stream = Stream::new(
            p[1].parse().unwrap(),
            p[2].parse().unwrap(),
            p[3].parse().unwrap(),
            seed,
        );
        let warm = verify(&mut stream, false);
        let cold = if period == 0 && order.contains('C') {
            verify(&mut stream, true)
        } else {
            vec![]
        };
        let mut runs = vec![];
        for arm in order.chars() {
            let samples = match (arm, period) {
                ('E' | 'X', 0) => fixed::<E>(&mut stream, false, &warm),
                ('G' | 'A', 0) => fixed::<G>(&mut stream, false, &warm),
                ('C', 0) => fixed::<E>(&mut stream, true, &cold),
                ('D', 0) => fixed::<G>(&mut stream, true, &cold),
                ('E' | 'X', _) => concurrent::<E>(&mut stream, period),
                ('G' | 'A', _) => concurrent::<G>(&mut stream, period),
                _ => panic!(),
            };
            runs.push(format!(r#""{arm}":{samples}"#));
        }
        let capacity = stream.capacity;
        println!(
            r#"{{"case":"{name}","seed":{seed},"period":{period},"capacity":{capacity},"warm":{warm:?},"reset":{cold:?},"runs":{{{}}}}}"#,
            runs.join(",")
        );
    }
}

#[test]
fn retained_index_exposes_pressure_and_reuse() {
    for (stride, scale) in [(0, 1), (8, 1), (16, 1), (16, 4)] {
        let mut s = Stream::new(65, stride, scale, 4300);
        let warm = verify(&mut s, false);
        let cold = verify(&mut s, true);
        assert_eq!(warm[0], cold[0]);
        for row in &warm[s.warmup..] {
            assert_eq!(row[1], 48);
            assert!(row[0] >= 16);
            assert_eq!(row[2] > 0, stride != 0 && scale == 1);
        }
    }
}
