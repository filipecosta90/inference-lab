// SPDX-License-Identifier: Apache-2.0
use super::*;
pub const BYPASS: usize = 0;
pub const PIN: usize = 1;
pub const LOW_KV: usize = 2;
pub const LOAD: usize = 3;
pub const COLD: usize = 4;
pub const AFFINITY: usize = 5;

#[derive(Debug, PartialEq, Eq)]
pub struct Step {
    pub observed: Ranks,
    pub branch: usize,
    pub chosen: usize,
    pub slot: usize,
    pub loads: Ranks,
    pub tokens: Ranks,
    pub free: Ranks,
    pub remaining: Vec<usize>,
    pub affinity: HashMap<u64, usize>,
    pub ids: Vec<usize>,
    pub reserved: usize,
}

// Use tokens for rank ownership and exact (salt, prefix) identities for affinity.
fn owners(f: &Fixture, q: &Input) -> Ranks {
    let mut hints = [0; 16];
    if f.world > 1 {
        for (rank, _, t, key) in &f.residents {
            if *key == q.salt {
                let n = t
                    .iter()
                    .zip(&q.tokens[..q.tokens.len() - 1])
                    .take_while(|(a, b)| a == b)
                    .count();
                hints[*rank] = hints[*rank].max(n / 64 * 64);
            }
        }
    }
    hints
}
fn serialized(key: &(Salt, &[u32])) -> u64 {
    let mut input = Vec::new();
    if let Some(s) = key.0 {
        input.extend(s.bytes().map(u32::from));
        input.push(255);
    }
    input.extend_from_slice(key.1);
    input.iter().fold(14695981039346656037u64, |acc, &v| {
        (acc ^ v as u64).wrapping_mul(1099511628211)
    })
}

pub fn check(f: &Fixture, steps: &[Step], kv: bool) -> [usize; 6] {
    assert_eq!(steps.len(), SIZE);
    let mut counts = [0; 6];
    let mut loads = [0; 16];
    let mut usage = [0; 16];
    let mut free = [0; 16];
    let mut slots: Vec<_> = (0..MAX_BATCH)
        .filter(|s| s % f.world != 0 || s / f.world >= f.busy)
        .collect();
    if f.world > 1 {
        loads[0] = f.busy;
        usage[0] = 64 * f.busy;
        for s in &slots {
            free[s % f.world] += 1;
        }
    }
    let cap = (f.busy + SIZE).div_ceil(f.world);
    let mut map = HashMap::new();
    for (i, (q, step)) in f.requests.iter().zip(steps).enumerate() {
        let hints = owners(f, q);
        assert_eq!(step.observed, hints);
        let mut available: Vec<_> = (0..f.world).filter(|&r| free[r] > 0).collect();
        let mut target = 0;
        let mut kind = BYPASS;
        if f.world > 1 {
            available.sort_by_key(|&r| (loads[r], usage[r], std::cmp::Reverse(f.pages[r]), r));
            target = available[0];
            let best = available.iter().map(|&r| hints[r]).max().unwrap();
            if best > 0 {
                let least = loads[target];
                available.retain(|&r| hints[r] > 0 && best - hints[r] <= 256);
                available.sort_by_key(|&r| (loads[r], usage[r], std::cmp::Reverse(hints[r]), r));
                let r = available[0];
                if 5 * hints[r] < 4 * f.len
                    && f.pages[r] > 0
                    && f.pages[r] < 64 + (f.len + 32).div_ceil(256)
                {
                    kind = LOW_KV;
                } else if loads[r] >= cap && loads[r] > least + 1 {
                    kind = LOAD;
                } else {
                    kind = PIN;
                    target = r;
                }
            } else {
                kind = COLD;
                if q.images.is_empty() && f.len >= 64 {
                    let key = (q.salt, &q.tokens[..64]);
                    if let Some(&r) = map.get(&key) {
                        if free[r] > 0 && loads[r] < cap {
                            kind = AFFINITY;
                            target = r;
                        }
                    }
                    map.insert(key, target);
                }
            }
            free[target] -= 1;
            loads[target] += 1;
            usage[target] += f.len + 32;
        }
        let pos = slots.iter().position(|s| s % f.world == target).unwrap();
        let slot = slots.remove(pos);
        counts[kind] += 1;
        assert_eq!(
            (step.branch, step.chosen, step.slot, step.slot % f.world),
            (kind, target, slot, target)
        );
        assert_eq!((step.loads, step.tokens, step.free), (loads, usage, free));
        let mut pool = slots.clone();
        pool.sort_by_key(|s| s % f.world);
        assert_eq!(step.remaining, pool);
        assert_eq!(
            step.affinity,
            map.iter().map(|(key, &r)| (serialized(key), r)).collect()
        );
        assert_eq!(step.ids.len(), if kv { f.len.div_ceil(16) } else { 0 });
        assert_eq!(step.reserved, if kv { (i + 1) * 2 } else { 0 });
    }
    counts
}
