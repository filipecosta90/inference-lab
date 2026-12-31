// SPDX-License-Identifier: Apache-2.0
//! BLK-007. Exercise the pinned allocator and the actual wrapper with fake enqueue results.
use anyhow::{Result, ensure};
use std::cell::Cell;
use std::sync::atomic::{Ordering, fence};

include!("pages.rs");

struct HostPages {
    core: KvPageTableCore,
    page_table: Vec<i32>,
    compress_kv_pool: Vec<u8>,
    index_k_pool: Vec<u8>,
    published: i32,
    pending: Option<Fork>,
}

struct CudaStream {
    reject: Option<usize>,
    attempts: Cell<usize>,
}

impl CudaStream {
    fn new(reject: Option<usize>) -> Self {
        Self {
            reject,
            attempts: Cell::new(0),
        }
    }
    fn raw(&self) -> &Self {
        self
    }
    fn enqueue(&self) -> i32 {
        let n = self.attempts.get() + 1;
        self.attempts.set(n);
        i32::from(self.reject == Some(n))
    }
}

mod ffi {
    use super::CudaStream;
    use std::ffi::c_void;
    // The baseline probe records status only. Never dereference device pointers.
    pub fn ds_cuda_memcpy_d2d(_: *mut c_void, _: *const c_void, _: usize, s: &CudaStream) -> i32 {
        s.enqueue()
    }
}

fn check_cuda(status: i32, _: &str) -> Result<()> {
    ensure!(status == 0, "injected copy failure");
    Ok(())
}

#[derive(Debug, PartialEq)]
enum Status {
    Exhausted,
    Rejected,
    Pending,
    Ready,
}

struct Fork {
    new_page: u32,
    rows: usize,
    accepted: usize,
}

impl HostPages {
    fn publish_slot_phys0(&mut self, slot: usize) {
        self.published = self.page_table[slot];
    }

    fn shared(capacity: usize) -> Self {
        let mut core = KvPageTableCore::new(2, 1, capacity, capacity).unwrap();
        let mut table = vec![-1; 2];
        core.ensure_writable_page(&mut table, 0, 0);
        let snap = core.save_snapshot_pages(&table, 0, KV_PAGE_SIZE).unwrap();
        core.restore_snapshot_pages(&mut table, 1, &snap, KV_PAGE_SIZE)
            .unwrap();
        core.release_snapshot_pages(&snap);
        let mut main = vec![0; capacity * COMP_KV_PAGE_BYTES];
        let mut index = vec![0; capacity * INDEX_K_PAGE_BYTES];
        main[..COMP_KV_PAGE_BYTES].fill(17);
        index[..INDEX_K_PAGE_BYTES].fill(29);
        Self {
            core,
            page_table: table,
            compress_kv_pool: main,
            index_k_pool: index,
            published: 0,
            pending: None,
        }
    }

    // Candidate for the shared tail only. Keep both mappings intact until completion.
    // The fixture owns the two slots exclusively while a fork is pending.
    fn stage(&mut self, rows: usize, stream: &CudaStream) -> Status {
        assert!(self.pending.is_none());
        assert_eq!(self.page_table, [0, 0]);
        let Some(new_page) = self.core.alloc_page() else {
            return Status::Exhausted;
        };
        let rows = rows.min(KV_PAGE_SIZE);
        let mut accepted = 0;
        if rows > 0 {
            if stream.enqueue() != 0 {
                self.core.release_page(new_page);
                return Status::Rejected;
            }
            accepted = 1;
            if stream.enqueue() == 0 {
                accepted = 2;
            }
        }
        self.pending = Some(Fork {
            new_page,
            rows,
            accepted,
        });
        Status::Pending
    }

    fn drain(&mut self, completion_known: bool, success: bool) -> Status {
        if !completion_known {
            return Status::Pending;
        }
        let fork = self.pending.take().unwrap();
        let p = phys_usize(fork.new_page);
        if fork.accepted >= 1 {
            self.compress_kv_pool
                .copy_within(..fork.rows * COMP_KV_BYTES, p * COMP_KV_PAGE_BYTES);
        }
        if fork.accepted == 2 {
            self.index_k_pool
                .copy_within(..fork.rows * INDEX_K_BYTES, p * INDEX_K_PAGE_BYTES);
        }
        if !success || fork.accepted == 1 {
            self.core.release_page(fork.new_page);
            return Status::Rejected;
        }
        self.page_table[0] = i32::try_from(p).unwrap();
        self.core.release_page(0);
        self.publish_slot_phys0(0);
        Status::Ready
    }
}

#[test]
fn baseline_publishes_despite_each_injected_copy_error() {
    for fail in [1, 2] {
        let mut host = HostPages::shared(2);
        let stream = CudaStream::new(Some(fail));
        assert!(host.ensure_writable_page(0, 0, 255, &stream));
        assert_eq!(stream.attempts.get(), 2);
        assert_eq!(host.page_table, [1, 0]);
        assert_eq!(host.published, 1);
    }
}

#[test]
fn failed_fork_preserves_peer_and_quarantines_pending_destination() {
    for fail in [Some(1), Some(2), None] {
        let mut host = HostPages::shared(2);
        let status = host.stage(255, &CudaStream::new(fail));
        if fail == Some(1) {
            assert_eq!(status, Status::Rejected);
        } else {
            assert_eq!(status, Status::Pending);
            assert_eq!(host.drain(false, false), Status::Pending);
            assert_eq!(host.core.alloc_page(), None);
            assert_eq!(host.page_table, [0, 0]);
            assert_eq!(host.published, 0);
            assert_eq!(host.drain(true, fail.is_some()), Status::Rejected);
        }
        assert_eq!(host.page_table, [0, 0]);
        assert_eq!(host.published, 0);
        assert_eq!(host.core.refcount(0), 2);
        assert_eq!(host.core.free_pages(), 1);
        assert_eq!(host.stage(255, &CudaStream::new(None)), Status::Pending);
        assert_eq!(host.drain(true, true), Status::Ready);
        assert_eq!(host.page_table, [1, 0]);
        assert_eq!(host.core.refcount(0), 1);
        assert_eq!(host.core.refcount(1), 1);
        for slot in 0..2 {
            host.core.release_slot(&mut host.page_table, slot);
        }
        assert_eq!(host.core.free_pages(), 2);
    }
}

#[test]
fn exhaustion_and_copy_boundaries() {
    let mut full = HostPages::shared(1);
    assert_eq!(full.stage(255, &CudaStream::new(None)), Status::Exhausted);
    assert_eq!(full.page_table, [0, 0]);
    for rows in [0, 1, 255, 256, 257] {
        let mut host = HostPages::shared(2);
        let stream = CudaStream::new(None);
        assert_eq!(host.stage(rows, &stream), Status::Pending);
        assert_eq!(stream.attempts.get(), if rows == 0 { 0 } else { 2 });
        assert_eq!(host.drain(true, true), Status::Ready);
        for (pool, width, value) in [
            (host.compress_kv_pool, COMP_KV_BYTES, 17),
            (host.index_k_pool, INDEX_K_BYTES, 29),
        ] {
            let (peer, dst) = pool.split_at(KV_PAGE_SIZE * width);
            let end = rows.min(KV_PAGE_SIZE) * width;
            assert!(peer.iter().all(|&b| b == value));
            assert_eq!(&dst[..end], &peer[..end]);
            assert!(dst[end..].iter().all(|&b| b == 0));
        }
    }
}

// Additional error path in the same allocator. A late hole can strand earlier retains.
fn checked_save(
    core: &mut KvPageTableCore,
    table: &[i32],
    slot: usize,
    len: usize,
) -> Result<Vec<u32>> {
    let count = len.div_ceil(KV_PAGE_SIZE);
    ensure!(slot < core.max_batch && count <= core.max_pages);
    let offset = slot * core.max_pages;
    let pages = table
        .get(offset..offset + count)
        .ok_or_else(|| anyhow::anyhow!("short table"))?;
    ensure!(pages.iter().all(|&p| p >= 0), "unmapped page");
    core.save_snapshot_pages(table, slot, len)
}

#[test]
fn baseline_failed_multi_page_save_strands_a_reference() {
    let mut core = KvPageTableCore::new(1, 2, 2, 2).unwrap();
    let mut table = [-1; 2];
    core.ensure_writable_page(&mut table, 0, 0);
    assert_eq!(core.refcount(0), 1);
    let err = core
        .save_snapshot_pages(&table, 0, KV_PAGE_SIZE + 1)
        .unwrap_err();
    assert!(err.to_string().contains("logical page 1 is unmapped"));
    core.release_slot(&mut table, 0);
    assert_eq!(core.refcount(0), 1);
    assert_eq!(core.free_pages(), 1);
}

#[test]
fn preflight_prevents_partial_retains_and_allows_retry() {
    for hole in 0..4 {
        let mut core = KvPageTableCore::new(2, 4, 4, 4).unwrap();
        let mut table = [-1; 8];
        for i in 0..4 {
            if i != hole {
                core.ensure_writable_page(&mut table, 1, i);
            }
        }
        let len = KV_PAGE_SIZE * 3 + 1;
        assert!(checked_save(&mut core, &table, 1, len).is_err());
        assert_eq!(core.total_zero_copy_shares, 0);
        core.ensure_writable_page(&mut table, 1, hole);
        let snap = checked_save(&mut core, &table, 1, len).unwrap();
        assert_eq!(snap.len(), 4);
        core.release_slot(&mut table, 1);
        assert!(snap.iter().all(|&p| core.refcount(p) == 1));
        core.release_snapshot_pages(&snap);
        assert_eq!(core.free_pages(), 4);
    }
}
