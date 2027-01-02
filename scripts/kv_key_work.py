"""Model logical key evaluations from BLK-015 m6-43. No timing or codegen claims."""
import gzip
import json
from statistics import mean

from scripts.warm_admission import BATCH, CASES, ROOT, verify, window


def visits(length, row):
    prior, shared, _, misses, _ = row
    # Successful jobs reach allocation. Every miss consumes a full key too.
    return prior + shared + misses, BATCH * (length // 16)


def main():
    folder = ROOT / "experiments/BLK-015/runs/m6-43"
    verify(folder)
    data = json.loads(gzip.decompress((folder / "samples.json.gz").read_bytes()))
    print("case batches full_allocation_keys warm_match_keys reset_match_keys extra_warm_keys")
    for case, (length, _, _) in CASES.items():
        skip, size = window(case)
        pairs = [(visits(length, a), visits(length, b))
                 for trial in data["fixed"] for row in trial
                 if row["case"] == case and "C" in row["runs"]
                 for a, b in zip(row["warm"][skip:], row["reset"][skip:], strict=True)]
        if len(pairs) != 24 * size:
            raise ValueError("incomplete case")
        warm = mean(w[0] for w, _ in pairs)
        reset = mean(r[0] for _, r in pairs)
        print(case, len(pairs), pairs[0][0][1], warm, reset, warm - reset)


if __name__ == "__main__":
    main()
