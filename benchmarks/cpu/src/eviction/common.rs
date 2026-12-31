/// Compute the longest strictly shorter, same-salt, image-identical ancestor.
#[must_use]
pub fn compute_shorter_ancestors(snaps: &[PrefixView<'_>]) -> Vec<usize> {
    let mut out = vec![0; snaps.len()];
    let mut slots = [0usize; 64];
    // The engine caps resident snapshots at 64. Preserve the general API.
    if snaps.len() > slots.len() {
        for (i, &snap) in snaps.iter().enumerate() {
            for &candidate in snaps {
                let len = candidate.tokens.len();
                if len < snap.tokens.len() && len > out[i] && snap.through(len) == candidate {
                    out[i] = len;
                }
            }
        }
        return out;
    }
    if snaps.len() < 2 {
        return out;
    }

    // Sort scratch slots only. Keep the original order for eviction tie breaks.
    let order = &mut slots[..snaps.len()];
    for (i, slot) in order.iter_mut().enumerate() {
        *slot = i;
    }
    order.sort_unstable_by_key(|&i| snaps[i].tokens.len());
    let first = snaps[order[0]];
    let mut shared = first.tokens.len();
    // Only skip tokens proven equal for every snapshot. A mismatching block
    // remains in the exact comparison below, as do all positioned images.
    if snaps.iter().any(|s| s.salt != first.salt) {
        shared = 0;
    } else {
        for &i in &order[1..] {
            let other = snaps[i].tokens;
            if first.tokens[..shared] != other[..shared] {
                const BLOCK: usize = 256;
                shared = first.tokens[..shared]
                    .chunks_exact(BLOCK)
                    .zip(other.chunks_exact(BLOCK))
                    .take_while(|(a, b)| a == b)
                    .count()
                    * BLOCK;
                if shared == 0 {
                    break;
                }
            }
        }
    }

    for (rank, &i) in order.iter().enumerate() {
        let child = snaps[i];
        for &j in order[..rank].iter().rev() {
            let parent = snaps[j];
            let len = parent.tokens.len();
            if len < child.tokens.len()
                && child.salt == parent.salt
                && (len == shared || child.tokens[shared] == parent.tokens[shared])
                && child.tokens[shared..len] == parent.tokens[shared..]
                && child.through(len).images == parent.images
            {
                out[i] = len;
                break;
            }
        }
    }
    out
}
