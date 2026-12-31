// SPDX-License-Identifier: Apache-2.0
//! BLK-015. Compare the exact L1 scan with three early-out rules.
use super::*;
use crate::prefix_policy::longest_common_prefix;

include!("../restore_helper.rs");

impl Cache {
    fn scan(&self, prompt: PrefixView<'_>) -> Decision {
        let prompt_tokens = prompt.tokens;
        include!("../restore_scan.rs")
    }

    fn bounds(&self, prompt: PrefixView<'_>) -> Decision {
        let prompt_tokens = prompt.tokens;
        include!("../restore_bounds.rs")
    }

    fn perfect(&self, prompt: PrefixView<'_>) -> Decision {
        let prompt_tokens = prompt.tokens;
        include!("../restore_perfect.rs")
    }

    fn winner(&self, prompt: PrefixView<'_>) -> Decision {
        let prompt_tokens = prompt.tokens;
        include!("../restore_winner.rs")
    }

    fn check(&self, prompt: PrefixView<'_>) -> Decision {
        let expected = self.scan(prompt);
        assert_eq!(self.bounds(prompt), expected);
        assert_eq!(self.perfect(prompt), expected);
        assert_eq!(self.winner(prompt), expected);
        expected
    }
}

const TENANT: &str = "tenant/cache/test/partition/0001";

fn workload(name: &str) -> (Cache, Vec<u32>, usize) {
    let (mut cache, tokens) = match name {
        "ascending" | "shuffle" | "nested" | "middle" | "last" | "firstmax" | "near" => {
            fixture("lengths")
        }
        "tie" | "odd" => fixture("late"),
        "tenant" | "tenants" | "turns" => fixture("lengths"),
        "tenantmiss" => fixture("first"),
        "rounds" | "staggered" | "small" => fixture("lengths"),
        "branches" | "sparse" | "repeat" => fixture("lengths"),
        _ => fixture(name),
    };
    let slots = &mut cache.prefix_cache;
    match name {
        "ascending" | "shuffle" | "nested" => {
            for s in slots.iter_mut() {
                s.prefix_tokens.truncate(s.prefix_tokens.len() - 127);
            }
            if name == "ascending" {
                slots.reverse();
            }
            if name == "shuffle" {
                for i in (1..slots.len()).rev() {
                    slots.swap(i, (17 * i + 113) % (i + 1));
                }
            }
        }
        "branches" | "sparse" | "repeat" => {
            // Different lengths with one matching branch in four. Repeated
            // prompts also have a full strict tail, others have none.
            for (i, snap) in slots.iter_mut().enumerate() {
                let k = (37 * i + 19) % 64;
                let n = 32768 - 128 * (1 + k);
                snap.prefix_tokens = tokens[..n].to_vec();
                if (name == "sparse" && i != 59) || (name != "sparse" && i % 4 != 0) {
                    snap.prefix_tokens[16384] = 33000 + i as u32;
                }
            }
            if name == "repeat" {
                slots[17].prefix_tokens = tokens[..32767].to_vec();
            }
        }
        "tenant" | "tenants" | "turns" | "tenantmiss" => {
            for (i, snap) in slots.iter_mut().enumerate() {
                if name != "tenantmiss" {
                    let k = (17 * i + 7) % 64;
                    snap.prefix_tokens = tokens[..(2048 + 448 * k)].to_vec();
                    if i % 5 != 0 {
                        snap.prefix_tokens[1024] = 33000 + i as u32;
                    }
                }
                if name != "turns" {
                    snap.salt = Some(if name == "tenants" && i % 3 != 0 {
                        "tenant/cache/test/partition/0002"
                    } else {
                        TENANT
                    });
                }
            }
        }
        "rounds" | "staggered" | "small" => {
            if name == "small" {
                slots.truncate(8);
            }
            for (i, snap) in slots.iter_mut().enumerate() {
                let k = if name == "staggered" {
                    (i * 29 + 23) % 64
                } else {
                    (i * 11 + 57) % 64
                };
                snap.prefix_tokens = tokens[..(4096 + 384 * k)].to_vec();
                if (i % 3 == 0) == (name == "staggered") {
                    snap.prefix_tokens[2048] = 33000 + i as u32;
                }
            }
        }
        "middle" => slots.swap(0, 32),
        "last" => slots.swap(0, 63),
        "near" => {
            for s in slots.iter_mut() {
                s.prefix_tokens.pop();
            }
        }
        "tie" | "odd" => {
            // A partial best must admit a later exact match of equal length.
            let n = tokens.len() - if name == "tie" { 8 } else { 7 };
            slots[32].prefix_tokens = tokens[..n].to_vec();
        }
        _ => (),
    }
    let batch = match name {
        "early" | "first" | "salts" => 4096,
        "tenantmiss" => 512,
        "short" => 128,
        _ => 1,
    };
    (cache, tokens, batch)
}

pub fn probe(case: &str, arm: &str) {
    let (kind, family) = case.split_once('-').unwrap();
    let (cache, tokens, batch) = workload(family);
    let tenant = String::from(TENANT);
    let prompt = PrefixView {
        tokens: &tokens,
        salt: matches!(family, "tenant" | "tenants" | "tenantmiss").then_some(tenant.as_str()),
        images: &[],
    };
    let expected = cache.check(prompt);
    let mut samples = Vec::with_capacity(30);
    if arm != "check" {
        // Use the same indirect call boundary for all arms, including the baseline.
        let run = match (arm, kind) {
            ("baseline", _) => Cache::scan,
            ("candidate", "winner") => Cache::winner,
            ("candidate", "bounds") => Cache::bounds,
            ("candidate", "perfect") => Cache::perfect,
            _ => panic!("invalid path"),
        };
        let run = black_box(run);
        for i in 0..50 {
            let start = Instant::now();
            let mut last = None;
            for _ in 0..batch {
                last = Some(black_box(run(black_box(&cache), black_box(prompt))));
            }
            let ns = start.elapsed().as_nanos();
            assert_eq!(last, Some(expected));
            if i >= 20 {
                samples.push(ns);
            }
        }
    }
    let (idx, len, exact, replay) = expected;
    let slot = idx.map_or(-1, |i| i as i32);
    println!(
        r#"{{"case":"{case}","arm":"{arm}","decision":[{slot},{len},{exact},{replay}],"batch":{batch},"samples_ns":{samples:?}}}"#
    );
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::image_prefix::{ImageInterner, sample};

    #[test]
    fn exact_tie_and_strict_cap() {
        for (case, expected) in [
            ("tie", (Some(32), 32760, true, false)),
            ("odd", (Some(32), 32761, true, false)),
            ("last", (Some(63), 32767, true, false)),
            ("headhit", (Some(0), 32766, false, false)),
            ("early", (None, 0, false, false)),
        ] {
            let (mut cache, tokens, _) = workload(case);
            let prompt = PrefixView {
                tokens: &tokens,
                images: &[],
                salt: None,
            };
            assert_eq!(cache.check(prompt), expected);
            if case == "tie" {
                cache.prefix_cache[0].prefix_tokens = tokens[..32760].to_vec();
                assert_eq!(cache.check(prompt), (Some(0), 32760, true, false));
            }
        }
    }

    #[test]
    fn replay_depends_on_ring_capacity() {
        let tokens = vec![17; 512];
        let prompt = PrefixView {
            tokens: &tokens,
            images: &[],
            salt: None,
        };
        let mut snap = Snapshot {
            prefix_tokens: tokens.clone(),
            images: vec![],
            salt: None,
            window_blocks: vec![],
        };
        snap.prefix_tokens[416] = 19;
        let mut cache = Cache {
            prefix_cache: vec![snap],
        };
        // At position 416 a full 128-token window starts at 288.
        // The 256-ring starts at 256, the 192-ring at 320.
        let expected = match WINDOW_RING_CAP {
            256 => (Some(0), 416, false, false),
            192 => (Some(0), 288, false, true),
            _ => panic!("unreviewed window length"),
        };
        assert_eq!(cache.check(prompt), expected);
        cache.prefix_cache[0].window_blocks = vec![(); 4];
        assert_eq!(cache.check(prompt), (Some(0), 416, false, false));
    }

    #[test]
    fn differential_lengths_salts_images_and_replay() {
        let mut seed = 17u64;
        let mut draw = |n: usize| {
            seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1);
            (seed >> 32) as usize % n
        };
        let mut ids = ImageInterner::default();
        let image = ids.identify(&[sample(65, 1)]).unwrap();
        let other = ids.identify(&[sample(65, 2)]).unwrap();
        let lengths = [
            1, 63, 64, 65, 66, 127, 128, 129, 255, 256, 257, 512, 513, 1024,
        ];
        for _ in 0..4096 {
            let n = lengths[draw(lengths.len())];
            let tokens = vec![17; n];
            let prompt = PrefixView {
                tokens: &tokens,
                images: if n > 128 { &image } else { &[] },
                salt: None,
            };
            let mut cache = Cache {
                prefix_cache: vec![],
            };
            for _ in 0..draw(65) {
                let k = lengths[draw(lengths.len())];
                let mut prefix_tokens = vec![17; k];
                if draw(2) == 1 {
                    prefix_tokens[draw(k)] = 19;
                }
                let images = if k <= 128 {
                    vec![]
                } else if draw(4) == 0 {
                    other.clone()
                } else {
                    image.clone()
                };
                cache.prefix_cache.push(Snapshot {
                    prefix_tokens,
                    images,
                    salt: if draw(5) == 0 { Some("B") } else { None },
                    window_blocks: vec![(); draw(k / PREFIX_WIN_BLOCK + 1)],
                });
            }
            cache.check(prompt);
            cache.prefix_cache.reverse();
            cache.check(prompt);
        }
    }
}

mod occupancy;
pub use occupancy::occupancy;
