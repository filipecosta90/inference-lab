from collections import Counter
from fractions import Fraction
import math
import unittest

from scripts.blackwell_scales import (
    decode_ue4m3, require_lossless_scales, scale_cases, shifted_scale_byte,
)


class BlackwellScaleTests(unittest.TestCase):
    def test_exact_domain_matches_independent_representability(self):
        representable = {Fraction(decode_ue4m3(byte)) / 16 for byte in range(127)}
        for byte in range(255):
            original = Fraction(2) ** (byte - 127)
            recovered = Fraction(decode_ue4m3(shifted_scale_byte(byte))) / 16
            self.assertEqual(original == recovered, original in representable)

    def test_boundary_encodings(self):
        expected = {0: 0, 113: 0, 114: 1, 115: 2, 116: 4, 117: 8,
                    127: 88, 131: 120, 132: 120, 254: 120, 255: 0}
        for byte, encoded in expected.items():
            self.assertEqual(shifted_scale_byte(byte), encoded)

    def test_all_byte_classifications_and_order(self):
        rows = scale_cases()
        self.assertEqual([x['ue8m0'] for x in rows], list(range(256)))
        self.assertEqual(Counter(x['classification'] for x in rows),
                         {'exact': 18, 'underflow-to-zero': 114,
                          'clamped': 123, 'invalid-mapped-to-zero': 1})
        self.assertEqual([x['ue8m0'] for x in rows if x['classification'] == 'exact'],
                         list(range(114, 132)))

    def test_unsigned_e4m3_special_and_subnormal_values(self):
        for byte, expected in {0: 0, 1: 2**-9, 7: 7*2**-9, 8: 2**-6,
                               56: 1, 120: 256, 126: 448}.items():
            self.assertEqual(decode_ue4m3(byte), expected)
        self.assertTrue(math.isnan(decode_ue4m3(127)))

    def test_guard_accepts_only_complete_lossless_domain(self):
        self.assertEqual(require_lossless_scales(bytes(range(114, 132))), 18)
        self.assertEqual(require_lossless_scales(iter([119, 124])), 2)
        for byte in list(range(114)) + list(range(132, 256)):
            with self.assertRaises(ValueError):
                require_lossless_scales([119, byte, 124])

    def test_guard_rejects_empty_and_malformed_inputs(self):
        for values in ([], [True], [-1], [256], [119.0], ['119']):
            with self.assertRaises(ValueError):
                require_lossless_scales(values)
        for byte in (-1, 128, True, 1.5):
            with self.assertRaises(ValueError):
                decode_ue4m3(byte)

    def test_clamping_is_not_general_saturation_to_e4m3_max(self):
        self.assertEqual(decode_ue4m3(shifted_scale_byte(132)) / 16, 16)
        self.assertNotEqual(decode_ue4m3(shifted_scale_byte(132)), 448)


if __name__ == '__main__':
    unittest.main()
