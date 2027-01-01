import unittest
from collections import Counter

from scripts.scheduled_owners import ROOT, WRITES, design, inputs, metrics, stats, verify_run


class ScheduledOwners(unittest.TestCase):
    def test_archived_run(self):
        summary = verify_run(ROOT / "experiments/BLK-015/runs/m6-17")
        self.assertEqual(len(summary), 45)

    def test_matched_schedules(self):
        counts = Counter()
        for shape, pair, first in design():
            counts[shape, first] += 1
            work = inputs(shape, pair)
            gaps = work["gaps_us"]
            self.assertEqual(len(gaps), WRITES)
            pace = shape.split("-")[0]
            self.assertEqual(sum(gaps), WRITES * (int(pace) if pace.isdigit() else 100))
            for pattern in work["patterns"]:
                self.assertEqual(len(pattern), 100)
        self.assertEqual(len(counts), 90)
        self.assertEqual(set(counts.values()), {5})

    def test_queue_and_dispatch(self):
        work = inputs("100-idle-0", 0)
        writes = [[0, 130000], [32000, 20000]] * (WRITES // 2)
        result = metrics(work, dict(writes_ns=writes, reads=[]))
        self.assertEqual(result["response_p50_us"], 52)
        self.assertEqual(result["response_p95_us"], 130)
        self.assertEqual(result["dispatch_p95_us"], 2)
        self.assertEqual(result["queued_pct"], 50)
        writes[1][0] = 29000
        with self.assertRaisesRegex(ValueError, "FIFO"):
            metrics(work, dict(writes_ns=writes, reads=[]))

    def test_incomplete_or_wrong_trace(self):
        work = inputs("jitter-equal-1", 0)
        writes = [[0, 1000]] * WRITES
        with self.assertRaisesRegex(ValueError, "sequence"):
            metrics(work, dict(writes_ns=writes, reads=[[19, 20, 20, 20, 21, 1000]]))
        with self.assertRaises(ValueError):
            metrics(work, dict(writes_ns=writes[:-1], reads=[]))
        with self.assertRaises(ValueError):
            stats([])
