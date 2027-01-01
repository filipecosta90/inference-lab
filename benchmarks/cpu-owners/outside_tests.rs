// SPDX-License-Identifier: Apache-2.0
// Included only in the temporary crate's test build.
use super::DpL1PrefixIndex as Index;
use std::cell::{Cell, RefCell};

type Callback = Box<dyn FnOnce(&Index)>;

thread_local! {
    static NEXT: RefCell<Option<Callback>> = const { RefCell::new(None) };
    static GAPS: Cell<usize> = const { Cell::new(0) };
}

pub(super) fn unlocked(index: &Index) {
    assert!(index.entries.try_write().is_some(), "guard still held");
    GAPS.set(GAPS.get() + 1);
    if let Some(action) = NEXT.take() {
        action(index);
    }
}

#[test]
fn miss_never_enters_unlocked_hash_path() {
    GAPS.set(0);
    let idx = Index::new();
    let q = [7; 4097];
    assert_eq!(idx.query_owners(&q, None), [0; 16]);
    idx.register(0, 0, &[9; 4096], None);
    idx.register(1, 0, &q, Some("other"));
    assert_eq!(idx.query_owners(&q, None), [0; 16]);
    assert_eq!(idx.query_owners(&q[..64], Some("other")), [0; 16]);
    assert_eq!(GAPS.get(), 0);
}

#[test]
fn eviction_between_reads_uses_only_the_new_view() {
    let idx = Index::new();
    let q = [7; 4097];
    idx.register(0, 0, &q, Some("a"));
    idx.register(0, 1, &[9; 256], Some("a"));
    NEXT.set(Some(Box::new(|idx| {
        idx.unregister(0, 0, 1);
        idx.register(0, 1, &[7; 4096], Some("b"));
        idx.register(3, 0, &[7; 2048], Some("a"));
        idx.register(15, 0, &[7; 4096], Some("a"));
    })));
    let mut expected = [0; 16];
    expected[3] = 2048;
    expected[15] = 4096;
    assert_eq!(idx.query_owners(&q, Some("a")), expected);
    assert!(NEXT.take().is_none());
    NEXT.set(Some(Box::new(|idx| {
        idx.unregister(3, 0, 0);
        idx.unregister(15, 0, 0);
    })));
    assert_eq!(idx.query_owners(&q, Some("a")), [0; 16]);
    assert!(NEXT.take().is_none());
}

#[test]
fn strict_boundaries_and_partial_blocks() {
    let idx = Index::new();
    let q = [7; 32769];
    for blocks in [1, 2, 8, 32, 128, 512] {
        let n = 64 * blocks;
        idx.register(1, 0, &q[..n], None);
        for end in [n - 1, n, n + 1, q.len()] {
            let mut expected = [0; 16];
            expected[1] = ((end - 1) / 64 * 64).min(n);
            assert_eq!(idx.query_owners(&q[..end], None), expected);
        }
        idx.unregister(1, 0, 0);
    }
}
