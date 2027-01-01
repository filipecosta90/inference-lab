// SPDX-License-Identifier: Apache-2.0
//! macOS-only diagnostics for the one-reader burst replay in a temporary crate.
use std::cell::RefCell;
use std::ops::{Deref, DerefMut};
use std::time::Instant;

unsafe extern "C" {
    fn pthread_cpu_number_np(cpu: *mut usize) -> i32;
    fn pthread_set_qos_class_self_np(class: u32, priority: i32) -> i32;
}

fn cpu() -> usize {
    let mut id = 0;
    // SAFETY: macOS 11+, valid output pointer to a size_t.
    assert_eq!(unsafe { pthread_cpu_number_np(&mut id) }, 0);
    id
}

pub fn configure(role: &str) {
    if std::env::var("BURST_BACKGROUND").as_deref() == Ok(role) {
        // SAFETY: QOS_CLASS_BACKGROUND in sys/qos.h, relative priority zero.
        assert_eq!(unsafe { pthread_set_qos_class_self_np(0x09, 0) }, 0);
    }
}

type Event = [u64; 6];
thread_local! {
    static LOG: RefCell<Option<(Instant, Vec<Event>)>> = const { RefCell::new(None) };
}

pub fn begin(origin: Instant) {
    LOG.with_borrow_mut(|log| *log = Some((origin, Vec::with_capacity(16384))));
}

pub fn finish() -> Vec<Event> {
    LOG.take().unwrap().1
}

pub struct Probe<G> {
    inner: Option<G>,
    start: Instant,
    acquired: Instant,
    first: usize,
}

pub fn lock<G>(acquire: impl FnOnce() -> G) -> Probe<G> {
    let first = cpu();
    let start = Instant::now();
    let guard = acquire();
    let acquired = Instant::now();
    Probe {
        inner: Some(guard),
        start,
        acquired,
        first,
    }
}

impl<G> Deref for Probe<G> {
    type Target = G;
    fn deref(&self) -> &G {
        self.inner.as_ref().unwrap()
    }
}

impl<G> DerefMut for Probe<G> {
    fn deref_mut(&mut self) -> &mut G {
        self.inner.as_mut().unwrap()
    }
}

impl<G> Drop for Probe<G> {
    fn drop(&mut self) {
        let releasing = Instant::now();
        drop(self.inner.take());
        let released = Instant::now();
        let last = cpu();
        LOG.with_borrow_mut(|log| {
            if let Some((origin, events)) = log {
                let ns = |at: Instant| at.duration_since(*origin).as_nanos() as u64;
                events.push([
                    ns(self.start),
                    ns(self.acquired),
                    ns(releasing),
                    ns(released),
                    self.first as u64,
                    last as u64,
                ]);
            }
        });
    }
}
