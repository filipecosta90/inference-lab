// SPDX-License-Identifier: Apache-2.0
//! BLK-015. Compare DP routing hints to a live, token-based cache model.
#![allow(dead_code)]
mod baseline;
#[cfg(feature = "lookup")]
mod lazy;
#[cfg(feature = "lookup")]
mod lookup;
#[cfg(feature = "lookup")]
mod scheduled;
mod slots;
mod timing;

use baseline::DpL1PrefixIndex as Before;
use slots::DpL1PrefixIndex as After;

type Owners = [usize; 16];
type Salt = Option<&'static str>;

fn branch(len: usize, pos: usize, id: u32) -> Vec<u32> {
    let mut tokens = vec![7; len];
    tokens[pos] = id;
    tokens
}

fn reproduce(len: usize, pos: usize) {
    let before = Before::new();
    let after = After::new();
    let a = vec![7; len];
    let b = branch(len, pos, 9);
    for (i, s) in [&a, &b].into_iter().enumerate() {
        before.register(1, s, None);
        after.register(1, i, s, None);
    }
    let probe = |tokens: &[u32]| {
        let q = [tokens, &[11]].concat();
        [
            before.query_owners(&q, None)[1],
            after.query_owners(&q, None)[1],
        ]
    };
    assert_eq!(probe(&a), [512; 2]);
    assert_eq!(probe(&b), [512; 2]);
    before.unregister(1, &b, None);
    after.unregister(1, 1, 1);
    let [old_a, new_a] = probe(&a);
    let [old_b, new_b] = probe(&b);
    assert_eq!([new_a, new_b], [512, pos]);
    println!(r#"{{"len":{len},"upstream":[{old_a},{old_b}],"candidate":[{new_a},{new_b}]}}"#);
}

fn oracle(live: &[Vec<(Vec<u32>, Salt)>], tokens: &[u32], salt: Salt) -> Owners {
    let mut out = [0; 16];
    for (best, cache) in out.iter_mut().zip(live) {
        for (s, key) in cache {
            if *key == salt {
                let common = s.iter().zip(tokens).take_while(|(a, b)| a == b).count();
                *best = (*best).max(common.min(tokens.len().saturating_sub(1)) / 64 * 64);
            }
        }
    }
    out
}

fn trace(ranks: usize, cap: usize) {
    let before = Before::new();
    let after = After::new();
    #[cfg(feature = "lookup")]
    let candidate = lazy::DpL1PrefixIndex::new();
    let mut live = vec![Vec::<(Vec<u32>, Salt)>::new(); ranks];
    let mut x = 17u64;
    let mut draw = |n: usize| {
        x = x.wrapping_mul(6364136223846793005).wrapping_add(1);
        (x >> 32) as usize % n
    };
    let mut wrong = [0; 2];
    let mut queries = 0;
    let mut removals = 0;
    let mut check = |live: &[Vec<(Vec<u32>, Salt)>], q: &[u32], salt: Salt| {
        let expected = oracle(live, q, salt);
        for (bad, seen) in wrong
            .iter_mut()
            .zip([before.query_owners(q, salt), after.query_owners(q, salt)])
        {
            *bad += usize::from(seen != expected);
        }
        #[cfg(feature = "lookup")]
        assert_eq!(candidate.query_owners(q, salt), expected);
        queries += 1;
    };
    for id in 1..=4096 {
        let r = draw(ranks);
        if live[r].len() == cap || (!live[r].is_empty() && draw(5) == 0) {
            let slot = draw(live[r].len());
            let (mut removed, key) = live[r].swap_remove(slot);
            before.unregister(r, &removed, key);
            after.unregister(r, slot, live[r].len());
            #[cfg(feature = "lookup")]
            candidate.unregister(r, slot, live[r].len());
            removals += 1;
            removed.push(11);
            check(&live, &removed, key);
            if slot < live[r].len() {
                let (s, key) = &live[r][slot];
                check(&live, &[&s[..], &[11]].concat(), *key);
            }
        }
        let lengths = [64, 65, 127, 128, 129, 192, 257, 512, 513, 1024, 4096];
        let n = lengths[draw(lengths.len())];
        let at = [0, 63, 64, n / 2, n - 1][draw(5)].min(n - 1);
        let mut tokens = branch(n, at, 10000 + id);
        let key = [None, Some("a"), Some("b")][draw(3)];
        before.register(r, &tokens, key);
        after.register(r, live[r].len(), &tokens, key);
        #[cfg(feature = "lookup")]
        candidate.register(r, live[r].len(), &tokens, key);
        live[r].push((tokens.clone(), key));
        check(&live, &tokens, key);
        tokens.push(11);
        check(&live, &tokens, key);
        check(&live, &tokens, Some("unrelated"));
    }
    for (r, cache) in live.iter_mut().enumerate() {
        while !cache.is_empty() {
            let (s, key) = cache.swap_remove(0);
            before.unregister(r, &s, key);
            after.unregister(r, 0, cache.len());
            #[cfg(feature = "lookup")]
            candidate.unregister(r, 0, cache.len());
        }
    }
    for salt in [None, Some("a"), Some("b")] {
        check(&live, &[7; 513], salt);
    }
    assert_eq!(wrong[1], 0);
    println!(
        r#"{{"ranks":{ranks},"capacity":{cap},"inserts":4096,"evictions":{removals},"queries":{queries},"wrong_vectors":{wrong:?}}}"#
    );
}

fn main() {
    let mut args = std::env::args().skip(1);
    if let Some(case) = args.next() {
        let reverse = args.next().as_deref() == Some("baab");
        #[cfg(feature = "lookup")]
        if let Some(shape) = case.strip_prefix("scheduled:") {
            scheduled::compare(shape, reverse, args);
            return;
        }
        #[cfg(feature = "lookup")]
        lookup::compare(&case, reverse);
        #[cfg(not(feature = "lookup"))]
        timing::compare(&case, reverse);
        return;
    }
    reproduce(512, 64);
    reproduce(513, 512);
    for (ranks, cap) in [(2, 8), (3, 23), (4, 64), (16, 8)] {
        trace(ranks, cap);
    }
}
