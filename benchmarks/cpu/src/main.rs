// SPDX-License-Identifier: Apache-2.0
// Worker for scripts.blk015. The driver owns preflight, process order and records.
fn main() {
    let mut args = std::env::args().skip(1);
    let case = args.next().expect("expected fixture");
    let arm = args.next().expect("expected arm");
    assert!(args.next().is_none());
    inference_lab_cpu::replay(&case, &arm);
}
