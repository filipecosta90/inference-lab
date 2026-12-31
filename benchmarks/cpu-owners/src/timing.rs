// SPDX-License-Identifier: Apache-2.0
use super::{After, Before, branch};
use std::hint::black_box;
use std::time::Instant;

fn measure<T>(batch: usize, mut op: impl FnMut() -> T) -> u128 {
    let start = Instant::now();
    for _ in 0..batch {
        black_box(op());
    }
    start.elapsed().as_nanos()
}

pub fn compare(case: &str, reverse: bool) {
    let before = Before::new();
    let after = After::new();
    let (ranks, slots, len, batch) = match case {
        "empty" | "drained" | "sparse" => (0, 0, 512, 4096),
        "small-miss" => (2, 8, 512, 4096),
        "miss" | "salt" | "update" | "middle-update" => (4, 64, 512, 512),
        "wide-miss" => (16, 64, 512, 128),
        "short" => (4, 64, 512, 256),
        "shared" | "deep" | "long-update" => (4, 23, 32768, 8),
        _ => panic!("unknown case"),
    };
    if matches!(case, "drained" | "sparse") {
        let single = branch(512, 0, 100);
        before.register(15, &single, None);
        after.register(15, 0, &single, None);
        if case == "drained" {
            before.unregister(15, &single, None);
            after.unregister(15, 0, 0);
        }
    }
    let update = case.ends_with("update");
    let last = (ranks * slots) as u32;
    let shared = matches!(case, "shared" | "short" | "deep");
    let offset = if case == "deep" {
        len - 1
    } else if shared {
        64
    } else {
        0
    };
    for rank in 0..ranks {
        for slot in 0..slots {
            let id = (rank * slots + slot) as u32 + 100;
            let s = branch(len, offset, id);
            before.register(rank, &s, None);
            after.register(rank, slot, &s, None);
        }
    }
    let mut tokens = vec![7; len + 1];
    if update {
        tokens[0] = last + 99;
        tokens.pop();
    }
    let middle = case == "middle-update";
    let victim = if middle {
        slots / 2
    } else {
        slots.saturating_sub(1)
    };
    let alternate = if middle {
        branch(len, 0, last + 100 - (slots / 2) as u32)
    } else {
        Vec::new()
    };
    let salt = (case == "salt").then_some("other");
    let a = || before.query_owners(black_box(&tokens), black_box(salt));
    let b = || after.query_owners(black_box(&tokens), black_box(salt));
    let expected = a();
    assert_eq!(expected, b());
    let mut samples = [Vec::new(), Vec::new()];
    for cycle in 0..50 {
        let first = usize::from(reverse) ^ (cycle % 2);
        for arm in [first, 1 - first] {
            let mut use_middle = middle;
            let ns = match (update, arm) {
                (false, 0) => measure(batch, a),
                (false, _) => measure(batch, b),
                (true, 0) => measure(batch, || {
                    let s = if use_middle { &alternate } else { &tokens };
                    use_middle ^= middle;
                    before.unregister(ranks - 1, black_box(s), None);
                    before.register(ranks - 1, black_box(s), None);
                }),
                (true, _) => measure(batch, || {
                    let s = if use_middle { &alternate } else { &tokens };
                    use_middle ^= middle;
                    after.unregister(ranks - 1, black_box(victim), slots - 1);
                    after.register(ranks - 1, slots - 1, black_box(s), None);
                }),
            };
            if cycle >= 20 {
                samples[arm].push(ns);
            }
        }
    }
    assert_eq!(a(), expected);
    assert_eq!(b(), expected);
    println!(
        r#"{{"case":"{case}","reverse":{reverse},"batch":{batch},"decision":{expected:?},"ns":{samples:?}}}"#
    );
}
