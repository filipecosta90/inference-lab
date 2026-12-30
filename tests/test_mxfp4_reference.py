import math
import unittest
from fractions import Fraction

from scripts.mxfp4_reference import (
    decode_e2m1, decode_scale, decode_pair, expert_footprint,
    fp32_to_bf16, to_fp16, to_fp32,
)


class FormatContractTests(unittest.TestCase):
    def test_all_nibbles_and_valid_scales_against_rational_oracle(self):
        magnitudes = [0, Fraction(1, 2), 1, Fraction(3, 2), 2, 3, 4, 6]
        for nibble in range(16):
            for byte in range(255):
                expected = magnitudes[nibble & 7] * Fraction(2) ** (byte - 127)
                if nibble & 8:
                    expected = -expected
                self.assertEqual(decode_e2m1(nibble) * decode_scale(byte), float(expected))

    def test_every_packed_byte_order(self):
        for byte in range(256):
            self.assertEqual(decode_pair(byte, 127),
                             (decode_e2m1(byte % 16), decode_e2m1(byte // 16)))

    def test_signed_zero(self):
        self.assertEqual(math.copysign(1, decode_e2m1(8)), -1)
        self.assertEqual(math.copysign(1, decode_pair(0x08, 0)[0]), -1)
        self.assertEqual(math.copysign(1, fp32_to_bf16(-0.0)), -1)

    def test_invalid_scale_is_not_silently_zero(self):
        for nibble in range(16):
            with self.assertRaises(ValueError):
                decode_pair(nibble, 255)
            self.assertTrue(math.isnan(decode_pair(nibble, 255, invalid="ocp-nan")[0]))
            self.assertEqual(decode_pair(nibble, 255, invalid="upstream-zero")[0], 0)
        self.assertEqual(decode_scale(0), 2.0 ** -127)

    def test_reject_invalid_inputs(self):
        for value in (-1, 256, True, 1.5, "1"):
            with self.assertRaises(ValueError):
                decode_scale(value)
        with self.assertRaises(ValueError):
            decode_e2m1(16)
        with self.assertRaises(ValueError):
            decode_pair(256, 127)
        with self.assertRaises(ValueError):
            decode_scale(127, invalid="guess")

    def test_predecode_can_overflow_before_a_finite_dot(self):
        scale = decode_scale(254)
        # E2M1 2 * 2**127 overflows FP32/BF16; .25 * 2 * 2**127 is finite.
        self.assertTrue(math.isinf(fp32_to_bf16(2 * scale)))
        self.assertEqual(to_fp32((0.25 * 2) * scale), 2.0 ** 126)

    def test_fp16_activation_conversion_changes_range(self):
        self.assertTrue(math.isinf(to_fp16(65536.0)))
        self.assertEqual(fp32_to_bf16(65536.0), 65536.0)

    def test_bf16_rounding_ties_and_subnormals(self):
        self.assertEqual(fp32_to_bf16(1 + 2.0 ** -8), 1)
        self.assertEqual(fp32_to_bf16(1 + 3 * 2.0 ** -8), 1 + 2.0 ** -6)
        self.assertEqual(fp32_to_bf16(2.0 ** -133), 2.0 ** -133)
        self.assertEqual(fp32_to_bf16(2.0 ** -134), 0)
        self.assertEqual(fp32_to_bf16(3 * 2.0 ** -134), 2.0 ** -132)

    def test_exceptional_casts(self):
        for cast in (to_fp16, to_fp32, fp32_to_bf16):
            self.assertTrue(math.isnan(cast(math.nan)))
            self.assertEqual(cast(math.inf), math.inf)
            self.assertEqual(cast(-math.inf), -math.inf)

    def test_known_expert_offsets_and_capacity(self):
        result = expert_footprint()
        self.assertEqual(result["packed_bytes_per_expert"], 18_800_640)
        self.assertEqual(result["bf16_bytes_per_expert"], 70_778_880)
        self.assertEqual(result["packed_routed_expert_bytes"], 288_777_830_400)
        self.assertEqual(result["bf16_routed_expert_bytes"], 1_087_163_596_800)
        self.assertEqual(result["fresh_materialization_logical_bytes_per_expert"], 160_358_400)
        self.assertAlmostEqual(result["bf16_storage_ratio"], 64 / 17)
        self.assertAlmostEqual(result["fresh_materialization_logical_traffic_ratio"], 145 / 17)

    def test_byte_model_scales_with_dimensions_and_experts(self):
        result = expert_footprint(hidden=32, intermediate=64, experts=2, layers=3)
        self.assertEqual(result["packed_bytes_per_expert"], 3264)
        self.assertEqual(result["packed_routed_expert_bytes"], 19584)

    def test_byte_model_rejects_unsupported_shapes(self):
        for value in (0, -32, 33, True, 32.0):
            with self.assertRaises(ValueError):
                expert_footprint(hidden=value)


if __name__ == "__main__":
    unittest.main()
