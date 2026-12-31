#[test]
fn shorter_ancestors_match_reference_at_block_and_capacity_boundaries() {
    use crate::image_prefix::{ImageInterner, sample};

    let mut ids = ImageInterner::default();
    let a = ids
        .identify(&[sample(48, 1), sample(160, 2)])
        .expect("valid spans");
    let b = ids
        .identify(&[sample(48, 1), sample(160, 3)])
        .expect("valid spans");
    for divergence in [0, 1, 159, 160, 255, 256, 257, 511, 512, 513] {
        let tokens = [7; 640];
        let mut branch = tokens;
        branch[divergence] = 8;
        let first = PrefixView {
            tokens: &tokens,
            salt: None,
            images: &a,
        };
        let second = PrefixView {
            tokens: &branch,
            ..first
        };
        let different_image = PrefixView {
            images: &b,
            ..first
        };
        let equal = [
            first,
            second,
            first,
            second,
            first,
            second,
            different_image,
            first,
        ];
        assert_eq!(
            compute_shorter_ancestors(&equal),
            [0; 8],
            "strictly shorter only"
        );
        for salt in [None, Some("tenant")] {
            let isolated = PrefixView { salt, ..first };
            let mut views = Vec::new();
            for i in 0..65 {
                let view = [first, second, different_image, isolated][i % 4];
                let end = [512, 513, 518, 640, 519, 514, 615][i % 7];
                views.push(view.through(end));
                if !matches!(views.len(), 7 | 8 | 32 | 64 | 65) {
                    continue;
                }
                let expected: Vec<_> = views
                    .iter()
                    .map(|child| {
                        views
                            .iter()
                            .filter_map(|&candidate| {
                                let len = candidate.tokens.len();
                                (len < child.tokens.len() && child.through(len) == candidate)
                                    .then_some(len)
                            })
                            .max()
                            .unwrap_or_default()
                    })
                    .collect();
                assert_eq!(
                    compute_shorter_ancestors(&views),
                    expected,
                    "mismatch at {divergence}, salt {salt:?}, capacity {}",
                    views.len(),
                );
            }
        }
    }
}
