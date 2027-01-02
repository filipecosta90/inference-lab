// SPDX-License-Identifier: Apache-2.0
use super::*;

pub const CASES: &[&str] = &[
    "balanced",
    "n64",
    "n128",
    "n129",
    "n192",
    "n193",
    "n513",
    "n8192",
    "n8193",
    "competing",
    "n32769",
    "partial",
    "unavailable",
    "overload",
    "lowkv",
    "last",
    "cold",
    "warm",
    "images",
    "single",
];
pub type Salt = Option<&'static str>;
pub struct Input {
    pub tokens: Vec<u32>,
    pub salt: Salt,
    pub images: Vec<ImageSpan>,
}
pub struct Fixture {
    pub constrained: bool,
    pub requests: Vec<Input>,
    pub residents: Vec<(usize, usize, Vec<u32>, Salt)>,
    pub len: usize,
    pub busy: usize,
    pub world: usize,
    pub pages: Ranks,
}
fn salt(key: usize) -> Salt {
    [None, Some("a"), Some(""), Some("b")][key % 4]
}
fn tokens(len: usize, key: usize) -> Vec<u32> {
    (0..len)
        .map(|i| (i as u32).wrapping_mul(123457) ^ (key as u32 + 77))
        .collect()
}
impl Fixture {
    pub fn new(name: &str, mut seed: u64) -> Self {
        assert!(CASES.contains(&name));
        let len = match name {
            "lowkv" | "partial" | "competing" => 513,
            _ => name.strip_prefix('n').map_or(65, |n| n.parse().unwrap()),
        };
        let world = if name == "single" { 1 } else { 4 };
        let busy = match name {
            "unavailable" => 16,
            "overload" => 15,
            _ => 0,
        };
        let mut pages = [2048; 16];
        if name == "lowkv" {
            pages[0] = 1;
        }
        let mut residents = vec![];
        for r in 0..world {
            for s in 0..23 {
                let key = if name == "competing" {
                    0
                } else if name == "last" && s < 22 {
                    100 + r * 23 + s
                } else {
                    r
                };
                let mut t = tokens(len.max(128), key);
                if matches!(name, "lowkv" | "partial") {
                    t[64 + (r * 64)] += 1;
                }
                if name == "competing" {
                    t[[512, 256, 192, 0][r]] += 1;
                }
                // Leave all complete prefix blocks intact in the common 65-token case.
                if len % 64 != 0 {
                    t[len - 1] = 4000 + s as u32;
                }
                residents.push((r, s, t, salt(key)));
            }
        }
        let mut requests = vec![];
        for i in 0..SIZE {
            let key = match name {
                "cold" => 1000 + i,
                "warm" | "images" => 77,
                "unavailable" | "overload" | "lowkv" | "competing" => 0,
                "partial" | "last" | "n8192" | "n8193" | "n32769" => i % world,
                _ => i % 8,
            };
            // Half the misses share a resident token prefix under a different salt.
            let foreign = (4..6).contains(&key);
            let mut t = tokens(len, if foreign { key - 4 } else { key });
            if len % 64 != 0 {
                t[len - 1] = 9000 + i as u32;
            }
            requests.push(Input {
                tokens: t,
                salt: if foreign { Some("foreign") } else { salt(key) },
                images: if name == "images" {
                    vec![image_prefix::fixture(i as u64 + 1)]
                } else {
                    vec![]
                },
            });
        }
        for i in (1..SIZE).rev() {
            seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1);
            requests.swap(i, ((seed >> 32) as usize) % (i + 1));
        }
        Self {
            constrained: false,
            requests,
            residents,
            len,
            busy,
            world,
            pages,
        }
    }
    pub fn install<I: Runner>(&self) -> I {
        let index = I::new(self.world);
        for (r, s, t, k) in &self.residents {
            index.add(*r, *s, t, *k)
        }
        for r in 0..self.world {
            index.pages(r, self.pages[r]);
        }
        index
    }
    pub fn existing(&self) -> Request<'static> {
        Request {
            prompt_tokens: &[123; 32],
            cache_salt: None,
            max_output_tokens: 32,
        }
    }
    pub fn jobs(&self) -> VecDeque<Job<'_>> {
        self.requests
            .iter()
            .map(|q| Job {
                req: Request {
                    prompt_tokens: &q.tokens,
                    cache_salt: q.salt,
                    max_output_tokens: 32,
                },
                images: &q.images,
                tx: Tx,
            })
            .collect()
    }
}
