# Experiment design review

**All 23 Astra 6.3 reviewers agreed on the revised design.** Three reviewers
covered all [26 plans](../experiments/README.md) and the [protocol](experiment-protocol.md).
Twenty additional reviewers challenged specific aspects. Agreement applies to
planning only. Shared history, run manifests, correctness evidence and spending
approval remain separate requirements. No performance gain has been measured.

Run `python3 -m scripts.experiment_catalog` to print the SHA-256 of the current
packet. The digest covers the concatenated bytes of all 26
`experiments/*/plan.json` files in lexicographic path order, then
`experiments/README.md`, then `docs/experiment-protocol.md`.
A changed digest requires fresh review before carrying these votes forward.

| Packet | SHA-256 |
| --- | --- |
| [Draft](https://github.com/filipecosta90/inference-lab/tree/4b0d7feab87b0432bde02dce7b388fa03edeb9a4) | `e709ebb1c4f20b1c2649d160095547404942cfe1d9a8492fc708a19bf4b17a64` |
| Revised | `68a51e0d9c49e37b40ee4ca120b3036bd50bd3d929f56e3c583474dfa292350c` |

## Original design reviews

Each of the three original reviewers agreed on the draft after the changes below.
All three checked the revised packet again after the adversarial review and agreed.

| Reviewer scope | First decision | Changes made | Draft decision |
| --- | --- | --- | --- |
| Author evidence | Agree with minor corrections | Corrected the long-context script anchors, identified the lower batch bound for W2 slicing and specified matching prompt tokens | Agree |
| Implementation | Request changes | Required a common head choice across ranks, restricted collective timings to legal alignment, and clarified the platform-specific NUMA call | Agree |
| Measurement | Request changes | Included graph setup, made the NVLink hypothesis testable on one fabric, separated fallback and primary cases, clarified independent correctness fixtures, and corrected the 2% latency floor | Agree |

## Adversarial review

Twenty Astra 6.3 subagents reviewed the same draft in groups of up to three.
Each took one focus area and received the revised packet for another vote.
These are same-model assessments. No Fable 5.2 reviewer participated.

The first vote was 19 agreements and one request for changes. Reviewer 03
identified a false-positive risk in the ten-pair percentile bootstrap. With a
true median speed ratio of 1.04, a two-point distribution can still place eight
of ten samples at 1.10 often enough to overstate confidence. The new
[decision rule](experiment-protocol.md#controls-and-timing) requires at least
nine of ten independent ratios above 1.05 and protects every required control.
All 20 reviewers agreed after revision. The other changes address nonblocking
recommendations.

| Reviewer | Focus | Draft | Revision | Change checked |
| --- | --- | --- | --- | --- |
| 01 | Author negatives | Agree | Agree | BLK-013 and BLK-014 protect diverse routes and alternate PCIe topology. |
| 02 | Serving workload | Agree | Agree | BLK-001 and HOP-010 verify prompt identity, seed state and output counts. |
| 03 | Statistical inference | Request changes | Agree | All 19 comparisons use the new interval and check order effects and dependence. |
| 04 | Precision | Agree | Agree | Record every conversion and test both byte-255 interpretations. |
| 05 | Hopper builds | Agree | Agree | HOP-009 checks SM103, mixed devices, compiler replacement and final device images. |
| 06 | HBM and launch latency | Agree | Agree | HOP-001 orders initialization and checks each copy arm. HOP-007 includes cold graph setup. |
| 07 | FP8 GEMM | Agree | Agree | HOP-002 fixes layouts, scale direction, accumulation and amortization. |
| 08 | Packed experts | Agree | Agree | HOP-010 compares HOP-003 B and C with matching BF16 arithmetic. |
| 09 | MoE dispatch | Agree | Agree | BLK-002 protects uniform routes at the same 384-expert count. |
| 10 | NVFP4 fallback | Agree | Agree | BLK-003 tests both boundaries and requires prelaunch checks. |
| 11 | Collectives | Agree | Agree | BLK-013 records shard sizes. BLK-014 and HOP-008 verify agreement across ranks and transport. |
| 12 | Overlap | Agree | Agree | BLK-013 distinguishes logical block coverage from measured memory traffic. |
| 13 | KV ownership | Agree | Agree | BLK-006 retains buffers across upload and synchronization failures. |
| 14 | KV transfers | Agree | Agree | BLK-004 exercises stage boundaries and accounts for aggregate pinned memory. |
| 15 | Partial restore | Agree | Agree | BLK-005 and BLK-010 distinguish raw prefix length from usable state after backoff. |
| 16 | Scheduler | Agree | Agree | BLK-009 fixes batch membership and tests stale hints and page collisions. |
| 17 | Speculation | Agree | Agree | BLK-011 and BLK-012 test rollback, shard failures and ties. |
| 18 | Engram locality | Agree | Agree | BLK-016 and HOP-006 control worker placement and page residency. |
| 19 | Prefix metadata | Agree | Agree | BLK-015 tests nested prefixes, byte limits and full mutation cost. |
| 20 | Integration | Agree | Agree | HOP-010 requires evidence of actual dispatch and links smoke and correctness records. |
