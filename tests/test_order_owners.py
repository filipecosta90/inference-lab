import unittest
from collections import Counter
from unittest.mock import patch

from scripts.order_owners import SHAPE, design, inputs, summarize


class OrderOwners(unittest.TestCase):
    def test_orders(self):
        counts = Counter(design())
        self.assertEqual(len(counts), 80)
        self.assertEqual(set(counts.values()), {2})

    def test_mirrored_ratios(self):
        for order, expected in (("ELLE", 2), ("LEEL", 0.5)):
            row = dict(load=2, seed=3, order=order, inputs=inputs(SHAPE, 3),
                       runs=[dict(arm=int(x == "L")) for x in order])
            data = [dict(response_p95_us=x, service_p95_us=x, reads_per_s=1, queued_pct=0)
                    for x in (4, 1, 2, 2)]
            with patch("scripts.order_owners.metrics", side_effect=data):
                result = summarize(row, 2, 3, order)
            self.assertEqual(result["eager_over_lazy"], expected)
            self.assertEqual(result["first_over_second"], 4)
            self.assertEqual(result["first_over_last"], 2)
            row["runs"].pop()
            with self.assertRaises(ValueError):
                summarize(row, 2, 3, order)
