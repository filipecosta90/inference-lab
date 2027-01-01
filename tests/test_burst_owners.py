import unittest
from collections import Counter

from scripts.burst_owners import design, overlap, p95_us


class BurstOwners(unittest.TestCase):
    def test_intersections(self):
        reads = [[0, 3, 10, 11], [14, 14, 20, 23], [23, 24, 27, 30]]
        for start, end, expected in [(0, 3, 0), (10, 14, 0), (5, 25, 12), (25, 27, 2),
                                     (0, 31, 16), (0, 0, 0), (27, 31, 0)]:
            self.assertEqual(overlap(start, end, reads, [10, 20, 27]), expected)

    def test_schedule(self):
        counts = Counter(design())
        self.assertEqual(len(counts), 80)
        for (mode, seed, first), n in counts.items():
            self.assertEqual(n, 3 if mode in ("plain", "trace") else 1)
        self.assertEqual(p95_us(list(range(512))), 0.486)
