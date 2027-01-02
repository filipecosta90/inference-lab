# BLK-015 | Resume the KV key iterator during admission

Test the [first ablation](../../next/README.md) using the
[patch](../../../../benchmarks/cpu-single/single-pass.patch) against
[upstream c405fda](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/tree/c405fdab9cf131c1b3ef79232086cc304656bf55).
The candidate retains the key at the first miss and continues the same
iterator. It neither allocates a key buffer nor changes identity, ownership,
precision or the last-token rule. Both arms use the unmodified eager L1
owner lookup. No accelerator, model or live server.

## Correctness before timing

Apply the patch to temporary upstream sources. The
[builder](../../../../scripts/single_pass.py) compiles the original matching
method and the new cursor method with their respective scheduler loops.
The wrapper used by callers requesting matching alone is outside timing.
Use all the [m6-43](../m6-43/protocol.md) CPU substitutions, exact
routing and LRU checks. Compare full prefix maps, serials and page phases
after release. Require release-mode tests including the patch regression,
image and salt isolation, private tails, stale serials, constrained
deferral, failure injection, retry and strict final-token exclusion.
The test-only thread-local counter must agree with the predicted chain
calls for fresh and warm half turnover at 65, 193, 8192 and 8193 tokens.
Inspect generated code if the timing conflicts with the model.

## Timing and decisions

Reuse the ten m6-43 fixed workloads and add roomy-long (8192 tokens,
stride eight, four times the original 16448-page capacity). Each
32-job batch finishes before the next. Timers cover admission, then
release. Allocator construction is excluded. Skip 16 warmup batches
and retain 80, or skip 8 and retain 16 at lengths ≥8192. Use all
24 permutations of ECST, shuffled with seed 44. In each process use
the same input seed (4300–4323) across its arms. E and C are warm
and fresh upstream. S and T are warm and fresh single-pass. Pair
each process with a second one replacing C and T with X and A,
duplicates of E and S. Shuffle process pair order and case order.
Keep every sample. No concurrent writers in this ablation.

Use the process median per request, then the median of 24 paired
ratios with second and 23rd ordered ratios. Primary warm long S/E
must be ≤0.97 with upper bound <1. Report release-inclusive timing
separately. Flag duplicate admission medians outside 0.98–1.02 as
inconclusive. Reject promotion on >2% median regressions in short
(≤193 tokens) or fresh admission. For each pair compare E−C with
S−T. If the second ordered E−C is positive and all denominators
are nonzero, report median (S−T)/(E−C). Require ≤0.5 to conclude
at least half the warm penalty was removed. Otherwise report absolute
gaps only. These observations cannot isolate remaining costs. Component
replay and overlapping lifetimes are separate follow-ups.
