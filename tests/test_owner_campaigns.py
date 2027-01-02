from collections import Counter, defaultdict
from itertools import permutations
import unittest

from scripts import owner_before, owner_bound, owner_first, owner_probe, owner_rank


class OwnerCampaigns(unittest.TestCase):
    def test_orders_rates_and_arrival_pairs(self):
        for study, codes, mean in ((owner_before, "ETBA", 1000), (owner_rank, "ETRA", 1000),
                                   (owner_bound, "ECSA", 1000), (owner_first, "ECSA", 200),
                                   (owner_probe, "ESGA", 200)):
            with self.subTest(study=study.__name__):
                orders = defaultdict(Counter)
                pairs = defaultdict(list)
                for name, load, seed, order, work, args in study.cases():
                    pace, shape = name.split("-", 1)
                    readers, *config, depth = study.SHAPES[shape]
                    self.assertEqual(load, 0)
                    self.assertEqual(work["config"], config)
                    self.assertEqual(args, [",".join(map(str, config))])
                    self.assertEqual(len(work["patterns"]), readers)
                    if depth is None:
                        for pattern in work["patterns"]:
                            self.assertEqual(Counter(pattern), Counter("01234" * 20))
                    else:
                        self.assertEqual(work["patterns"], [str(depth) * 100] * readers)
                    gaps = [mean] * 8 if pace == "steady" else [8 * mean - 70] + [10] * 7
                    self.assertEqual(work["gaps_us"], gaps * 64)
                    orders[name][order] += 1
                    pairs[shape, seed].append((order, work["patterns"]))
                self.assertEqual(len(orders), 2 * len(study.SHAPES))
                for counts in orders.values():
                    self.assertEqual(counts, {"".join(p): 1 for p in permutations(codes)})
                for steady, burst in pairs.values():
                    self.assertEqual(steady, burst)

    def test_isolated_patch_and_direct_path(self):
        self.assertEqual(set(owner_first.PATCHES) - set(owner_bound.PATCHES), {"first.patch"})
        for shape in owner_first.SHAPES:
            old = owner_bound.SHAPES.get(shape)
            if shape in ("shared", "one-block"):
                self.assertEqual(owner_first.SHAPES[shape], old)
        self.assertEqual(owner_first.SHAPES["tail"][3], 128)
        self.assertEqual(owner_first.SHAPES["miss"][3:6], (65, 128, 1))

    def test_probe_repeats_direct_shapes_and_varies_occupancy(self):
        for name, config in owner_first.SHAPES.items():
            self.assertEqual(owner_probe.SHAPES[name], config)
        self.assertEqual({slots for _, slots, _, _, _, layout, _ in owner_probe.SHAPES.values()
                          if layout == 1}, {1, 23, 64})
        self.assertEqual(owner_probe.SHAPES["first"][5], 2)
        self.assertEqual(owner_probe.SHAPES["last"][5], 4)
