// SPDX-License-Identifier: Apache-2.0
// Test-only, per-thread counts exclude setup and unrelated test workers.
use std::alloc::{GlobalAlloc, Layout, System};
use std::cell::Cell;
use std::hint::black_box;

struct Counter;

thread_local! {
    static ALLOCS: Cell<Option<usize>> = const { Cell::new(None) };
}

fn record() {
    let _ = ALLOCS.try_with(|count| {
        if let Some(n) = count.get() {
            count.set(Some(n + 1));
        }
    });
}

// SAFETY: all operations delegate unchanged to System. The counter uses
// const-initialized, non-allocating thread-local storage.
unsafe impl GlobalAlloc for Counter {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        record();
        unsafe { System.alloc(layout) }
    }
    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        record();
        unsafe { System.alloc_zeroed(layout) }
    }
    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        record();
        unsafe { System.realloc(ptr, layout, size) }
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        unsafe { System.dealloc(ptr, layout) }
    }
}

#[global_allocator]
static COUNTER: Counter = Counter;

fn measured(query: impl FnOnce() -> [usize; 16], expected: [usize; 16], allocations: usize) {
    ALLOCS.set(Some(0));
    let observed = black_box(query());
    let count = ALLOCS.take();
    assert_eq!(observed, expected);
    assert_eq!(count, Some(allocations));
}

#[test]
fn allocation_boundary_and_fast_misses() {
    let fixed = crate::fixed::DpL1PrefixIndex::new();
    let inline = crate::inline::DpL1PrefixIndex::new();
    let q = [7; 1025];
    fixed.register(2, 0, &q, None);
    inline.register(2, 0, &q, None);
    for end in 1..=1025 {
        let prompt = black_box(&q[..end]);
        let mut expected = [0; 16];
        expected[2] = (end - 1) / 64 * 64;
        measured(|| fixed.query_owners(prompt, None), expected, usize::from(end > 64));
        measured(|| inline.query_owners(prompt, None), expected, usize::from(end > 576));
    }
    for end in [513, 576, 577, 1025] {
        measured(|| inline.query_owners(&q[..end], Some("other")), [0; 16], 0);
        measured(|| inline.query_owners(&[9; 1025][..end], None), [0; 16], 0);
    }
}

#[test]
fn eight_hashes_survive_bounded_rescans() {
    let idx = crate::inline::DpL1PrefixIndex::new();
    let q = [7; 577];
    for (rank, depth) in [128, 256, 384].into_iter().enumerate() {
        let mut branch = q;
        branch[depth] = 9;
        idx.register(rank, 0, &branch, None);
    }
    idx.register(3, 0, &q, None);
    for end in [513, 576, 577] {
        let mut expected = [0; 16];
        expected[..4].copy_from_slice(&[128, 256, 384, (end - 1) / 64 * 64]);
        measured(|| idx.query_owners(&q[..end], None), expected, usize::from(end > 576));
    }
}
