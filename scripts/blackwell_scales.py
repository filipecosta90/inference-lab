"""CPU contract for the pinned engine's +4 UE8M0 -> UE4M3 weight scale shift.

This models the scalar mapping, not device execution, swizzling or activation
quantization. See docs/designs/blackwell.md for source links and limitations.
"""

import argparse
from collections import Counter
import json
import math

from scripts.mxfp4_reference import decode_scale


def decode_ue4m3(byte):
    """Decode the nonnegative E4M3FN encodings used for unsigned scales."""
    if type(byte) is not int or not 0 <= byte <= 127:
        raise ValueError("expected a nonnegative E4M3 encoding")
    if byte == 127:
        return math.nan
    exponent, mantissa = divmod(byte, 8)
    return math.ldexp(mantissa, -9) if exponent == 0 else math.ldexp(1 + mantissa / 8, exponent - 7)


def shifted_scale_byte(byte):
    """Reproduce the observed upstream scalar mapping, including clamping.

    Not a general quantizer and not a promise of lossless conversion.
    """
    decode_scale(byte, invalid="upstream-zero")  # Validate the byte.
    if byte < 114 or byte == 255:
        return 0
    if byte < 117:
        return 1 << (byte - 114)
    return (min(byte, 131) - 116) * 8


def scale_cases():
    """All 256 encodings; exceptional scales are explicitly labeled."""
    rows = []
    for byte in range(256):
        encoded = shifted_scale_byte(byte)
        reconstructed = decode_ue4m3(encoded) / 16
        original = decode_scale(byte, invalid="upstream-zero")
        if byte == 255:
            kind = "invalid-mapped-to-zero"
        elif reconstructed == original:
            kind = "exact"
        elif reconstructed == 0:
            kind = "underflow-to-zero"
        else:
            kind = "clamped"
        rows.append({"ue8m0": byte, "shifted_ue4m3": encoded,
                     "upstream_scale": original, "reconstructed_scale": reconstructed,
                     "classification": kind})
    return rows


def require_lossless_scales(scales):
    """Preparation guard for this mapping; rejects invalid/unsupported scales.

    It is intentionally stricter than upstream's 255->zero policy. It is not
    wired into the engine and cannot validate the source or coverage of its input.
    """
    count = 0
    for index, byte in enumerate(scales):
        decode_scale(byte)  # Reject invalid byte 255, booleans and non-integers.
        if not 114 <= byte <= 131:
            raise ValueError(f"scale at index {index} is outside lossless range 114..131")
        count += 1
    if count == 0:
        raise ValueError("empty scale input is not validation evidence")
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all-cases", action="store_true", help="include every byte's conversion")
    args = parser.parse_args()
    rows = scale_cases()
    report = {
        "scope": "CPU scalar contract only; no GPU or checkpoint data evaluated",
        "upstream_commit": "d6837b65612825eb0b8615a3a13c9281be8810d4",
        "alpha": 0.0625,
        "exact_finite_scale_bytes": [row["ue8m0"] for row in rows if row["classification"] == "exact"],
        "counts": dict(Counter(row["classification"] for row in rows)),
        "checkpoint_scale_coverage": "unknown",
    }
    if args.all_cases:
        report["cases"] = rows
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
