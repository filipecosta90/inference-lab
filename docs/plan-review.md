# Experiment design review

**Draft with the second panel pending.** The [26 plans](../experiments/README.md)
and [protocol](experiment-protocol.md) have three affirmative Astra 6.3 planning
reviews. Each reviewer covered every ID. No Fable 5.2 review has run. The two
panels have yet to reach a joint decision. This review concerns design only.

The reviewed SHA-256 is `e709ebb1c4f20b1c2649d160095547404942cfe1d9a8492fc708a19bf4b17a64`.
Hash the concatenated file bytes in this order to identify the reviewed revision.

1. All 26 `experiments/*/plan.json` files in lexicographic path order
2. `experiments/README.md`
3. `docs/experiment-protocol.md`

## Astra 6.3 review record

| Reviewer scope | First decision | Changes made | Revised decision |
| --- | --- | --- | --- |
| Author evidence | Agree with minor corrections | Corrected the long-context script anchors, identified the lower batch bound for W2 slicing and specified matching prompt tokens | Agree |
| Implementation | Request changes | Required a common head choice across ranks, restricted collective timings to legal alignment, and clarified the platform-specific NUMA call | Agree |
| Measurement | Request changes | Included graph setup, made the NVLink hypothesis testable on one fabric, separated fallback and primary cases, clarified independent correctness fixtures, and corrected the 2% latency floor | Agree |

## Pending independent reviews

Give each reviewer the full same-revision packet. Ask for the strongest
counterexample to the design, a decision on planning adequacy, and affected IDs
with concrete changes for every blocker. Keep dissent visible. Treat failed calls
and missing replies as outstanding. Recheck the revised packet with both panels
after substantive changes. An agreement applies only to the reviewed revision.

1. Check reported vs measured scope, duplicate author experiments and missing negative controls.
2. Review exact archive and serving workload comparability, power, EOS, cache and timeouts.
3. Assess statistical independence, confidence intervals, false positives and thresholds.
4. Challenge precision conversion, exceptional values, hidden arithmetic changes and oracles.
5. Check Hopper build isolation, capabilities and hardware-specific unsupported instructions.
6. Review HBM and launch timing, L2 controls and graph amortization.
7. Check FP8 library comparability, layouts, scaling and adapter costs.
8. Challenge Hopper packed expert decode, FP16 partials and grouped scheduling.
9. Check SM120 MoE dispatch controls, skew fixtures and selection costs.
10. Review NVFP4 scale constraints and conditional fallback evidence.
11. Challenge distributed reduction alignment, buffers, rank order and topology.
12. Review communication overlap and single-pass weight accounting.
13. Challenge KV copy-on-write and promotion failure state invariants.
14. Check KV DMA stage lifetimes, fragmentation and bounded memory.
15. Review KV promotion cost modeling, partial restore and missing state.
16. Challenge CacheSlide causal correctness, sharing keys and scheduler fairness.
17. Check speculative verification, rollback, output head certification and fallback.
18. Review Engram NUMA locality, transfer controls and host worker confounders.
19. Check prefix metadata reference semantics, eviction policy and mutation costs.
20. Review integration, reproducibility, controls, scientific claim limits and execution order.
