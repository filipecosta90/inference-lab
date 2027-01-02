# What to test after m6-43

**Measure the cost of generating KV page keys twice during admission.**
This is the first controlled change in the allocator cost study. Keep the
reference allocator, free list and rank lookup intact. The proposal is
CPU-only. There is no new performance result or upstream submission.

## Decision and dissent

Ten concurrent Claude Fable 5.2 reviewers saw the same public evidence
with different specialties and no access to each other's responses.
The [vote record](review.json) contains the model, public revisions,
evidence and response digests and Git memory searches. This is a
single-model panel. The packet included the prior report's recommendation,
so the votes may be anchored. They are planning input.

| First choice | Votes | Decision |
|---|---:|---|
| A. Separate matching, free-list and index costs | 5 | Start here. Change one mechanism in the full admission path. |
| C. Keep live requests across batches | 3 | Require this before recommending an upstream change. |
| B. Reuse the key iterator | 2 | Use this as the first ablation for A. |
| D. Prepare H100 controls | 0 | Separate [EU pilot](../../HOP-001/eu-pilot.md) pending readiness. |

Reviewers 1 and 9 argued that two passes cost the same warm or fresh.
[Matching stops at the first miss](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/c405fdab9cf131c1b3ef79232086cc304656bf55/crates/ds-engine/src/kv_cache.rs#L142-L162).
[The allocation loop restarts from block zero](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/c405fdab9cf131c1b3ef79232086cc304656bf55/crates/ds-engine/src/scheduler.rs#L5515-L5544).
Only the second pass has fixed length on these successful jobs. The
[iterator chains each full 16-token block](https://github.com/ombori/deepseek-v4.1-flash-1214-rust-blackwell/blob/c405fdab9cf131c1b3ef79232086cc304656bf55/crates/ds-engine/src/kv_cache.rs#L19-L64).
Reviewer 10's assumption about the hash algorithm was incorrect.
The chain uses explicit integer mixing. Salt has a separate hasher.

Run `python3 -m scripts.kv_key_work` from the lab root. It verifies
[m6-43](../runs/m6-43/results.md) and counts logical full-key visits
per 32-job batch. Matching visits equal page hits plus first misses.
Allocation visits equal 32 times floor(length / 16). Incomplete tails
generate no full key. The compiler may eliminate unused work.

| Half turnover | Warm match | Fresh match | Allocation each | Extra warm visits |
|---|---:|---:|---:|---:|
| 65 tokens | 104 | 68 | 128 | 36 |
| 193 tokens | 296 | 164 | 384 | 132 |
| 8,192 tokens | 12,272 | 6,152 | 16,384 | 6,120 |
| 8,193 tokens | 12,296 | 6,164 | 16,384 | 6,132 |

## Proposed BLK-015 trial

1. **Isolate key reuse.** Pin the unmodified upstream revision in
   [review.json](review.json). Freeze the harness and candidate Git
   revisions before timing. Use the same eager owner lookup for every
   arm. E and C are warm and fresh baselines. S and T respectively
   resume one key iterator after matching. Retain the first mismatching
   key for allocation exactly once. When matching reaches the strict
   limit, leave the last full block or private tail for allocation.
   Check reservations before any allocation. No new key buffer.
2. **Fail on changed behavior.** Before timing, compare all page IDs,
   image serials, salt separation, hits, misses, free-list order, index
   contents, references, slot assignments, reservations and deferred
   queue order with upstream and an independent model. Include lengths
   1, 15, 16, 17, 127, 128 and 129, first and interior misses, identical
   tokens with different image histories, insufficient capacity, rollback
   and retry. Preserve final-token exclusion. No arithmetic conversion.
   Count chain calls in a separate diagnostic build. Check optimized
   assembly if the timing conflicts with the model.
3. **Measure.** Repeat the [m6-43 protocol](../runs/m6-43/protocol.md)
   for all ten streams with 24 balanced E/C/S/T orders, seeds 4300–4323,
   plus a 4× capacity long stream. Separately run E/S and duplicate
   E/S in all 24 orders. Flag same-code median deviations over 2% as
   inconclusive. Keep all samples. Primary is 8,192 tokens at half
   turnover. Require median paired S/E ≤0.97 and 23rd sorted ratio <1.
   Report the second and 23rd ratios and admission plus release.
   Reject promotion for >2% median regressions on short or fresh controls.
4. **Distinguish two claims.** Within each process compute the warm
   penalty E−C and remaining penalty S−T in ns/request. For a positive,
   repeatable E−C, require median (S−T)/(E−C) ≤0.5 to say the change
   removes at least half the penalty. If the second sorted E−C is
   nonpositive, report paired absolute differences only. A faster S
   can leave the warm penalty intact. Report this outcome too.
5. **Account for the residual.** Capture operations outside timing.
   Replay index get/insert/remove and free-list pull/pop/push separately
   from matched initial states, with an empty trace traversal control.
   Include stable, roomy, half, long and roomy-long. Use the same paired
   process design. Compare against full coupled replay. Report unexplained
   time explicitly. If estimates miss the positive gap by >20%, or the
   gap is unstable, withhold additive attribution. No per-page timers.

The overlap reviewers identified an important scope limit. Before any
PR, repeat with 0%, 50% and 100% of the previous batch's jobs still live
for one more admission, holding enlarged capacity constant across arms.
Track sharing of live pages separately from reactivating free pages.
Run constrained deferral separately. Require no eviction of a live page,
exact reference counts through drain and no unplanned deferrals.
Synthetic lifetimes cannot establish production frequency or GPU prefill savings.
