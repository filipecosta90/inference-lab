import unittest
from collections import Counter

from scripts.placement_owners import design, placement, WRITES


class PlacementOwners(unittest.TestCase):
    def test_schedule(self):
        counts = Counter(design())
        self.assertEqual(len(counts), 120)
        self.assertEqual(set(counts.values()), {2})

    def test_boundaries(self):
        run = dict(reads=[[4, 0, 0, 0, 0, 100000]],
                   writes_ns=[[0, 41000]] + [[0, 1]] * (WRITES - 1),
                   samples=dict(zero=0, writer=[0] * WRITES,
                                reader=[[100, 1], [1100, 1], [2100, 0], [3100, 0]]))
        result = placement(run, dict(gaps_us=[1] * WRITES), {"0": "P", "1": "M"})
        self.assertEqual(result["by_placement"], {
            "MP": [1, 1], "change": [1, 0], "PP": [1, 0], "edge": [WRITES-3, 0]})
        run["samples"]["writer"].pop()
        with self.assertRaises(ValueError):
            placement(run, dict(gaps_us=[1] * WRITES), {"0": "P", "1": "M"})
