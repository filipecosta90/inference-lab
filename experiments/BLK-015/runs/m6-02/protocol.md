# BLK-015 turnover characterization

The original 1,000-mutation traces have hundreds of evictions. Test the risk
that maintaining the eager index loses money on the initial fill and on
caches discarded soon afterward. Compare a stateless longest-first scan.
The selector consumes only the longest matching length. Sorting a scratch
array by length, then scanning strictly shorter lengths in descending order,
makes the first exact match sufficient. Retain the original slot order for
ties. Require the exact upstream token, salt and positioned-image comparison.

Use 64 entries and 0, 1, 4, 16 or 64 replacements after filling nested text
snapshots. Length is 32768 + 2 × ((211 × id + 71) mod 541). Add disjoint
first tokens (64 replacements), eight branches diverging at 24576 with
every fourth save protected (16), and unique tokens at 32760 (16). All lengths
are distinct within each lifecycle. Unlike m6-01, time the exact duplicate
check on each save, always a miss. Include metadata allocation, insertion,
eviction, swap removal and victim logging. Exclude token construction, survivor
serialization, final teardown, correctness oracle and process startup.
Synthetic CPU metadata only. Physical KV, DMA and model work are excluded.

Compare the pinned scan, eager masks and ordered scan in all six permutations
shuffled with seed 211. Each block runs all eight cases in the same case order.
Fresh process per arm per case per block. For empty-turnover and disjoint
cases take the within-process median of 16 independently constructed lifecycles
to reduce short-duration noise. Otherwise use one lifecycle. Report median
microseconds per lifecycle across six blocks and median paired scan/arm ratios.
Keep all samples. This is exploratory characterization with no promotion gate,
confidence claim or optional extension. A cold-fill penalty or losses with
late divergence count against generalizing the high-turnover win.

Check complete ordered victim and survivor IDs per process. Check all masks,
both algorithms' ancestor lengths and victims after each insert and removal
outside timing. Require a logical footprint within 16 GiB. Abort on disagreement.

Run from a clean checkout after the offline history search and Rust tests.

```sh
export LAB_MEMORY_BACKEND=git LAB_MEMORY_OWNER=inference-lab
export LAB_MEMORY_NAMESPACE=research LAB_AGENT_ID=codex
python3 -m scripts.cpu_checks --offline --release
python3 -m scripts.turnover --mode explore --output .cache/turnover
```
