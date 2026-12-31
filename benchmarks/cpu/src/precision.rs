// SPDX-License-Identifier: Apache-2.0
//! HOP-003/005. Compare the original scalar CPU paths against Python fixtures.
include!("scalar.rs");

fn reference(nibble: u8, scale: u8) -> f32 {
    let bytes = include_bytes!("expected.bin");
    let i = (usize::from(scale) * 16 + usize::from(nibble)) * 4;
    f32::from_le_bytes(bytes[i..i + 4].try_into().unwrap())
}

// Fail closed before materializing FP32 weights. This guard alone cannot
// certify subsequent dot products or the fit of activations in narrower formats.
fn materializable(block: &[u8; 16], scale: u8) -> bool {
    scale != 255
        && block.iter().all(|&pair| {
            [pair & 15, pair >> 4]
                .iter()
                .all(|&nibble| (decode_e2m1_nibble(nibble) * decode_ue8m0(scale)).is_finite())
        })
}

#[test]
fn every_nibble_and_scale_matches_except_documented_signed_zero() {
    let mut overflows = 0;
    for scale in 0..=255u8 {
        for nibble in 0..16u8 {
            let expected = reference(nibble, scale);
            let weight = decode_e2m1_nibble(nibble) * decode_ue8m0(scale);
            let lut =
                f32::from(E2M1_X2_I8_LUT[usize::from(nibble)]) * UE8M0_HALF_LUT[usize::from(scale)];
            if nibble == 8 {
                // Both integer LUT entries for E2M1 zero are 0.
                assert_eq!(expected.to_bits(), (-0.0f32).to_bits());
                assert_eq!(weight.to_bits(), 0);
            } else {
                assert_eq!(
                    weight.to_bits(),
                    expected.to_bits(),
                    "scale={scale} nibble={nibble}"
                );
            }
            assert_eq!(weight.to_bits(), lut.to_bits());
            overflows += usize::from(!expected.is_finite());
            for byte in [nibble, nibble << 4] {
                assert_eq!(
                    materializable(&[byte; 16], scale),
                    scale != 255 && expected.is_finite()
                );
            }
        }
    }
    assert_eq!(overflows, 12);
}

#[test]
fn packed_order_and_block_boundaries_match_single_and_multi_token_dots() {
    // All terms are small dyadic rationals, exactly representable in FP32.
    let mut weights = [0u8; 32];
    let mut even = [0.0f32; 64];
    let mut odd = even;
    let scales = [126, 129];
    for packed in 0..=255u8 {
        weights[15] = packed;
        weights[16] = packed.rotate_left(4);
        even[30] = 1.0;
        even[32] = 2.0;
        odd[31] = 1.0;
        odd[33] = 2.0;
        let mut got = [0.0; 2];
        dot_mxfp4_row_multi_scalar(&weights, &scales, &[&even, &odd], &mut got);
        for (lane, x) in [even, odd].iter().enumerate() {
            let a = (packed >> (4 * lane)) & 15;
            let b = (packed >> (4 * (1 - lane))) & 15;
            let expected = reference(a, scales[0]) + 2.0 * reference(b, scales[1]);
            assert_eq!(got[lane], expected);
            assert_eq!(dot_mxfp4_row_scalar(&weights, &scales, x), expected);
        }
    }
}

#[test]
fn baseline_predecode_overflows_before_finite_dot() {
    let mut weights = [0; 16];
    weights[0] = 6; // +4 times 2^127 exceeds f32::MAX.
    let mut quarter = [0.0; 32];
    quarter[0] = 0.25;
    let zero = [0.0; 32];
    let mut multi = [0.0; 2];
    dot_mxfp4_row_multi_scalar(&weights, &[254], &[&quarter, &zero], &mut multi);
    assert_eq!(multi[0], f32::INFINITY);
    assert!(multi[1].is_nan());
    assert_eq!(
        dot_mxfp4_row_scalar(&weights, &[254], &quarter),
        f32::from_bits(254 << 23)
    );
    assert_eq!(dot_mxfp4_row_scalar(&weights, &[254], &zero), 0.0);
    assert!(!materializable(&weights, 254));
    assert!(materializable(&weights, 252));
}

#[test]
fn baseline_block_accumulator_can_overflow_before_scaling() {
    // The opposite direction also matters. FP32 can represent (4 * 2^-126)
    // * 2^126, but the unscaled integer accumulator sees 8 * 2^126 first.
    let mut weights = [0; 16];
    weights[0] = 6;
    let mut x = [0.0; 32];
    x[0] = f32::from_bits(253 << 23);
    let mut multi = [0.0];
    assert!(materializable(&weights, 1));
    dot_mxfp4_row_multi_scalar(&weights, &[1], &[&x], &mut multi);
    assert_eq!(multi[0], 4.0);
    assert_eq!(dot_mxfp4_row_scalar(&weights, &[1], &x), f32::INFINITY);
}
