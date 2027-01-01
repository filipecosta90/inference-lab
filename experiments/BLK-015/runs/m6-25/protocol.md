# BLK-015 | Isolate reader costs on one permanent matching chain

The [chain trial](../m6-24/results.md) conflated extra lock operations,
a repeated search, Arc traffic, storage changes and hashing placement.
Test whether lock reacquisition is the largest of the three incremental
costs with four readers on long prompts sharing only 64 tokens and a
burst writer (early-4w). Check whether the ranking changes with guide
position, depth or contention. This is a diagnostic on the extracted
index, not a proposed implementation for a changing set of guides.

## Design

Use the pinned slot fix, lazy.patch and chain.patch. Compare twelve
runtime modes in one Rust function. Keep 92 permanent entries across
four ranks. An independent reference pins the first matching hash
chain for the entire process in every mode. Only a temporary 128-token
entry on rank 4 changes. It never precedes or outmatches the guide.
This makes it safe to use the same hashes with and without a per-query
clone. All modes compute the same prompt hashes and always perform one
complete final owner scan in one locked view. Match and check all 16
ranks on every lookup, with present and absent checks before timing.
Test-only checks verify reference counts, guide identity and write
availability during hashing. No per-query timestamp probes.

| Arm code | Lock lifetime |
|---|---|
| 0–3 | Hold a read guard over the whole operation |
| 4–7 | Release and immediately reacquire after hashing, before final scan |
| 8–b | Release before hashing, reacquire before final scan |
| c, d | Real lazy and real chain reference paths from m6-24 |

In the twelve factorial modes, bit 0 adds one Arc clone and drop around
suffix hashing. Bit 1 repeats the lookup of the first matching chain
under the initial guard instead of retaining the gate's result. The
first match always extends past block one. Force consumption of the
selected chain in all modes. Arm b resembles the chain algorithm, but
uses the fixed fixture and a specialized traversal. Report b minus d
as a check on how closely it represents the real path.

Use 32 writer warmups, one full 100-query warmup per reader and the
m6-17 absolute schedule for 512 initial and 512 measured deadlines.
Eight arrivals per burst, 730 µs then seven gaps of 10 µs. Without a
writer keep the same spinning clock thread and omit updates. Record
both phases. Reader indices continue across phases. Reuse 32,769-token
prompts and 32,768-token resident entries. All queries without a mixed
designation match 64 tokens. In mixed shapes shuffle equal proportions
of 64, 512, 4096, 16384 and 32704 per reader. Early and mixed have 92
matching first blocks. Front and late have one eligible guide at the
first or last position respectively, with 91 first-block misses.
Use early-1, early-4, early-4w, front-1, late-1, late-4w, mixed-1,
mixed-4 and mixed-4w. Suffix w denotes a writer. Use 14 fresh processes
per shape, a seed-25 Williams square balancing each arm position and
immediate predecessor, 126 processes total. No optional extensions.

## Analysis

Use the sustained window. Reader ns/lookup is summed elapsed reader
time divided by total queries. It includes waiting, checks and loop
overhead. Writer response p95 includes backlog and dispatch lag.
Within each process subtract matched variants then average differences
over all other settings. Report medians and second and thirteenth
ordered deltas across 14 processes. Positive means slower.

- Adjacent minus held estimates adding a release and reacquisition.
- Split minus adjacent measures moving hashing outside with the same
  lock count. Split minus held is their combined effect.
- Scan and Arc each compare on versus off over six matched backgrounds.
  Also report their effects with split guards and their interaction.
- Compare real chain minus lazy separately. Do not assign residuals to
  one mechanism or sum marginal medians as a causal decomposition.

Call a direction consistent only if both endpoints are on the same
side of zero. Measure wait-inclusive costs on this Apple M6 only. No
claim about instruction latency, production serving or GPU performance.
