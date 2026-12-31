// SPDX-License-Identifier: Apache-2.0
//! BLK-015 follow-up. Time L1 decisions separately from transfers and eviction.
use crate::image_prefix::{ImageSpan, divergence};
use crate::prefix_policy::PrefixView;
use crate::{PREFIX_WIN_BLOCK, WINDOW_RING_CAP, ds41};
use std::hint::black_box;
use std::time::Instant;

#[inline]
fn block_lcp(a: &[u32], b: &[u32]) -> usize {
    // Keep an early miss cheap. Skip only blocks proven equal, then resolve
    // the first unequal block (or the trailing partial block) exactly.
    let n = a.len().min(b.len());
    if n < 264 {
        return crate::prefix_policy::longest_common_prefix(a, b);
    }
    let mut i = 0;
    while i < 8 {
        if a[i] != b[i] {
            return i;
        }
        i += 1;
    }
    block_tail(a, b)
}

// Keep the long scan out of the hot paths for short prompts, different
// tenants and unrelated requests. The caller has checked the first 8 tokens.
#[inline(never)]
fn block_tail(a: &[u32], b: &[u32]) -> usize {
    let n = a.len().min(b.len());
    let mut i = 8;
    const BLOCK: usize = 256;
    while n - i >= BLOCK && a[i..i + BLOCK] == b[i..i + BLOCK] {
        i += BLOCK;
    }
    while i < n && a[i] == b[i] {
        i += 1;
    }
    i
}

#[inline(always)]
fn shared<const FAST: bool>(a: PrefixView<'_>, b: PrefixView<'_>) -> usize {
    if !FAST {
        return a.shared(b);
    }
    if a.salt != b.salt {
        return 0;
    }
    block_lcp(a.tokens, b.tokens).min(divergence(a.images, b.images))
}

#[inline]
fn duplicate<const FAST: bool>(a: PrefixView<'_>, b: PrefixView<'_>) -> bool {
    if FAST {
        let n = a.tokens.len();
        if n != b.tokens.len() {
            return false;
        }
        if n >= 256
            && (a.salt != b.salt
                || a.tokens[..4] != b.tokens[..4]
                || a.tokens[n - 16..] != b.tokens[n - 16..])
        {
            return false;
        }
    }
    // A matching suffix cannot establish identity.
    a == b
}

mod prune;
pub use prune::{occupancy, probe};

struct Snapshot {
    prefix_tokens: Vec<u32>,
    salt: Option<&'static str>,
    images: Vec<ImageSpan>,
    window_blocks: Vec<()>,
}

impl Snapshot {
    fn view(&self) -> PrefixView<'_> {
        PrefixView {
            tokens: &self.prefix_tokens,
            images: &self.images,
            salt: self.salt,
        }
    }
}

struct Cache {
    prefix_cache: Vec<Snapshot>,
}

type Decision = (Option<usize>, usize, bool, bool);

impl Cache {
    fn lookup<const FAST: bool>(&self, prompt: PrefixView<'_>) -> Decision {
        let prompt_tokens = prompt.tokens;
        include!("lookup_loop.rs")
    }

    fn decide<const FAST: bool, const SAVE: bool>(&self, prompt: PrefixView<'_>) -> Decision {
        if SAVE {
            let slot = self
                .prefix_cache
                .iter()
                .position(|s| duplicate::<FAST>(s.view(), prompt));
            (slot, 0, slot.is_some(), false)
        } else {
            self.lookup::<FAST>(prompt)
        }
    }
}

fn fixture(family: &str) -> (Cache, Vec<u32>) {
    let n = if family == "short" { 128 } else { 32768 };
    let prompt: Vec<u32> = (0..n as u32).map(|i| (17 * i + 13) % 32000).collect();
    let prefix_cache = (0..64)
        .map(|id| {
            let mut tokens = prompt.clone();
            let mut salt = None;
            let pos = match family {
                "late" => n - 8,
                "early" => 1,
                "first" => 0,
                "headhit" if id == 0 => n,
                "headhit" => 513,
                "offsets" => 19 + (id * 2371 + 151) % 32637,
                "template" => n - 128,
                "short" => 97,
                "hit" if id == 63 => n,
                "hit" => n - 5,
                "mixed" => [0, 7, 65, 512, n / 2, n - 13, n - 43, 8192][id % 8],
                "lengths" => {
                    tokens.truncate(n - 1 - id * 17);
                    n
                }
                "salts" => {
                    salt = Some("other");
                    n - 1
                }
                _ => panic!("unknown lookup family"),
            };
            if pos < n {
                tokens[pos] = 33000 + id as u32;
            }
            Snapshot {
                prefix_tokens: tokens,
                salt,
                images: vec![],
                window_blocks: vec![],
            }
        })
        .collect();
    (Cache { prefix_cache }, prompt)
}

fn time<const FAST: bool, const SAVE: bool>(
    cache: &Cache,
    prompt: PrefixView<'_>,
    batch: usize,
    expected: Decision,
) -> Vec<u128> {
    let mut samples = Vec::with_capacity(30);
    for i in 0..50 {
        let start = Instant::now();
        let mut last = None;
        for _ in 0..batch {
            last = Some(black_box(
                black_box(cache).decide::<FAST, SAVE>(black_box(prompt)),
            ));
        }
        let ns = start.elapsed().as_nanos();
        assert_eq!(last, Some(expected));
        if i >= 20 {
            samples.push(ns);
        }
    }
    samples
}

pub fn replay(case: &str, arm: &str) {
    let (path, family) = case.split_once('-').unwrap();
    let (cache, tokens) = fixture(family);
    let prompt = PrefixView {
        tokens: &tokens,
        salt: None,
        images: &[],
    };
    let batch = match (path, family) {
        (_, "early" | "short" | "salts" | "first") | ("save", "lengths") => 512,
        ("save", "late") => 32,
        ("save", "headhit") => 16,
        ("save", "hit" | "mixed") => 4,
        _ => 1,
    };
    for snap in &cache.prefix_cache {
        assert_eq!(
            shared::<false>(snap.view(), prompt),
            shared::<true>(snap.view(), prompt)
        );
        assert_eq!(
            duplicate::<false>(snap.view(), prompt),
            duplicate::<true>(snap.view(), prompt)
        );
    }
    let expected = match path {
        "save" => cache.decide::<false, true>(prompt),
        "restore" => cache.decide::<false, false>(prompt),
        _ => panic!("unknown path"),
    };
    let candidate = if path == "save" {
        cache.decide::<true, true>(prompt)
    } else {
        cache.decide::<true, false>(prompt)
    };
    assert_eq!(expected, candidate);
    let samples = match (path, arm) {
        (_, "check") => vec![],
        ("save", "baseline") => time::<false, true>(&cache, prompt, batch, expected),
        ("save", "candidate") => time::<true, true>(&cache, prompt, batch, expected),
        ("restore", "baseline") => time::<false, false>(&cache, prompt, batch, expected),
        ("restore", "candidate") => time::<true, false>(&cache, prompt, batch, expected),
        _ => panic!("unknown arm"),
    };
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
    use crate::prefix_policy::longest_common_prefix;

    #[test]
    fn mismatch_at_every_offset_and_both_length_orders() {
        for n in [
            0, 1, 7, 8, 9, 63, 64, 255, 256, 263, 264, 265, 513, 520, 1025,
        ] {
            let a = vec![17; n];
            for i in 0..=n {
                let mut b = a.clone();
                b.push(5);
                if i < n {
                    b[i] = 0;
                }
                for (x, y) in [(&a, &b), (&b, &a)] {
                    assert_eq!(block_lcp(x, y), longest_common_prefix(x, y));
                }
                let view = PrefixView {
                    tokens: &a,
                    images: &[],
                    salt: None,
                };
                let other = PrefixView {
                    tokens: &b[..n],
                    ..view
                };
                assert_eq!(duplicate::<true>(view, other), view == other);
            }
        }
    }

    #[test]
    fn token_equality_does_not_override_image_or_salt() {
        let mut ids = ImageInterner::default();
        let a = ids.identify(&[sample(270, 1)]).unwrap();
        let b = ids.identify(&[sample(270, 2)]).unwrap();
        let view = PrefixView {
            tokens: &[17; 512],
            images: &a,
            salt: None,
        };
        for other in [
            PrefixView { images: &b, ..view },
            PrefixView {
                salt: Some("t"),
                ..view
            },
        ] {
            assert_eq!(shared::<true>(view, other), view.shared(other));
            assert!(!duplicate::<true>(view, other));
        }
    }
}
