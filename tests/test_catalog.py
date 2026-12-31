"""Reproduce the exact design packet reviewed by the panel."""

import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import experiment_catalog as catalog


class ReviewPacketTests(unittest.TestCase):
    def test_digest_covers_ordered_plan_bytes_map_and_protocol(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            plans = root / "experiments"
            index = plans / "README.md"
            protocol = root / "docs/experiment-protocol.md"
            for name in ("HOP-001", "BLK-001"):
                (plans / name).mkdir(parents=True)
                (plans / name / "plan.json").write_bytes(name.encode())
            index.write_bytes(b"map\n")
            protocol.parent.mkdir()
            protocol.write_bytes(b"rules")
            with patch.multiple(catalog, ROOT=root, PLANS=plans, INDEX=index):
                expected = hashlib.sha256(b"BLK-001HOP-001map\nrules").hexdigest()
                self.assertEqual(catalog.review_digest(), expected)
                protocol.write_bytes(b"rules\n")
                self.assertNotEqual(catalog.review_digest(), expected)
