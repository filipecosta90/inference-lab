// SPDX-License-Identifier: Apache-2.0
// Worker for scripts.blk015. The driver owns preflight, process order and records.
fn main() {
    let mut args = std::env::args().skip(1);
    let case = args.next().expect("expected fixture");
    let arm = args.next().expect("expected arm");
    assert!(args.next().is_none());
    if let Some(case) = case.strip_prefix("turnover:") {
        inference_lab_cpu::turnover(case, &arm);
    } else if let Some(case) = case.strip_prefix("lookup:") {
        inference_lab_cpu::lookup(case, &arm);
    } else if let Some(case) = case.strip_prefix("occupancy:") {
        inference_lab_cpu::occupancy(case, &arm);
    } else if let Some(case) = case.strip_prefix("probe:") {
        inference_lab_cpu::probe(case, &arm);
    } else {
        inference_lab_cpu::replay(&case, &arm);
    }
}
