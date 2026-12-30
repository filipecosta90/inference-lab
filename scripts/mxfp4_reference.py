"""CPU format oracle and logical byte model; not a GPU arithmetic emulator.

E2M1 values and power-of-two scales are exactly representable in Python binary64.
No dot-product accumulation, Tensor Core behavior or performance is modeled here.
"""

import json
import math
import struct


def _uint(value, bits):
    if type(value) is not int or not 0 <= value < (1 << bits):
        raise ValueError(f"expected unsigned {bits}-bit integer")


def decode_e2m1(nibble):
    """Decode one nibble, preserving signed zero (bias 1, one mantissa bit)."""
    _uint(nibble, 4)
    exponent, mantissa = (nibble >> 1) & 3, nibble & 1
    magnitude = mantissa * 0.5 if exponent == 0 else math.ldexp(1 + mantissa * 0.5, exponent - 1)
    return math.copysign(magnitude, -1 if nibble & 8 else 1)


def decode_scale(byte, *, invalid="reject"):
    """UE8M0: 0 means 2**-127; 255 needs an explicit compatibility policy."""
    _uint(byte, 8)
    if invalid not in ("reject", "upstream-zero", "ocp-nan"):
        raise ValueError("unknown invalid-scale policy")
    if byte == 255:
        if invalid == "reject":
            raise ValueError("invalid scale byte 255")
        return 0.0 if invalid == "upstream-zero" else math.nan
    return math.ldexp(1.0, byte - 127)


def decode_pair(byte, scale_byte, *, invalid="reject"):
    """Low nibble is even K; high nibble is odd K. Returns binary64 values."""
    _uint(byte, 8)
    scale = decode_scale(scale_byte, invalid=invalid)
    return decode_e2m1(byte & 15) * scale, decode_e2m1(byte >> 4) * scale


def _cast(value, fmt):
    try:
        return struct.unpack(fmt, struct.pack(fmt, value))[0]
    except OverflowError:
        return math.copysign(math.inf, value)


def to_fp16(value):
    """IEEE round-to-nearest/even, without saturation or flush-to-zero."""
    return _cast(value, ">e")


def to_fp32(value):
    return _cast(value, ">f")


def fp32_to_bf16(value):
    """Cast to FP32, then BF16 RN-even; not a direct binary64-to-BF16 cast.

    Canonicalizes NaNs. Does not emulate CUDA fast-math or subnormal flushing.
    """
    bits = struct.unpack(">I", struct.pack(">f", to_fp32(value)))[0]
    if bits & 0x7F800000 == 0x7F800000:
        result = bits | 0x00400000 if bits & 0x007FFFFF else bits
    else:
        result = bits + 0x7FFF + ((bits >> 16) & 1)
    return struct.unpack(">f", struct.pack(">I", result & 0xFFFF0000))[0]


def expert_footprint(hidden=5120, intermediate=2304, experts=384, layers=40):
    """Three matrices per expert, E2M1 + one scale byte per 32 weights.

    Logical single-pass traffic excludes padding, rereads, caches, activation,
    routing, epilogue and allocator costs. It is not a DRAM or speed estimate.
    """
    for value in (hidden, intermediate, experts, layers):
        if type(value) is not int or value <= 0:
            raise ValueError("dimensions and counts must be positive integers")
    if hidden % 32 or intermediate % 32:
        raise ValueError("both reduction dimensions must be multiples of 32")
    elements = 3 * hidden * intermediate
    packed = elements // 2 + elements // 32
    bf16 = 2 * elements
    return {
        "hidden": hidden, "intermediate": intermediate,
        "experts_per_layer": experts, "layers": layers,
        "payload_bytes_per_expert": elements // 2,
        "scale_bytes_per_expert": elements // 32,
        "packed_bytes_per_expert": packed,
        "bf16_bytes_per_expert": bf16,
        "packed_routed_expert_bytes": packed * experts * layers,
        "bf16_routed_expert_bytes": bf16 * experts * layers,
        "fresh_materialization_logical_bytes_per_expert": packed + 2 * bf16,
        "bf16_storage_ratio": bf16 / packed,
        "fresh_materialization_logical_traffic_ratio": (packed + 2 * bf16) / packed,
        "scope": "Analytical byte model only; excludes MTP, shared/dense weights, KV and all runtime state",
    }


if __name__ == "__main__":
    print(json.dumps(expert_footprint(), indent=2, allow_nan=False))
