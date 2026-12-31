/// Compute the longest strictly shorter, same-salt, image-identical ancestor.
#[must_use]
pub fn compute_shorter_ancestors(snaps: &[PrefixView<'_>]) -> Vec<usize> {
    // With only one length there is no strictly shorter candidate. Avoid
    // touching prompt storage even when every prompt shares a long prefix.
    if snaps
        .windows(2)
        .all(|p| p[0].tokens.len() == p[1].tokens.len())
    {
        return vec![0; snaps.len()];
    }
    varied_length_ancestors(snaps)
}

fn varied_length_ancestors(snaps: &[PrefixView<'_>]) -> Vec<usize> {
    let mut out = vec![0; snaps.len()];
    let mut slots = [0usize; 64];
    // The engine caps resident snapshots at 64. Keep the original scan for
    // larger inputs and small sets where sorting has little room to help.
    if snaps.len() > slots.len() || snaps.len() < 8 {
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

    // Sort scratch slots only. Keep the original order for eviction tie breaks.
    let order = &mut slots[..snaps.len()];
    for (i, slot) in order.iter_mut().enumerate() {
        *slot = i;
    }
    order.sort_unstable_by_key(|&i| snaps[i].tokens.len());
    let first = snaps[order[0]];
    let mut shared = first.tokens.len();
    // A common token prefix says nothing about positioned image identity.
    // Always compare images from position zero. Do not mix salt partitions.
    if snaps.iter().any(|s| s.salt != first.salt) {
        shared = 0;
    } else {
        for &i in &order[1..] {
            let other = snaps[i].tokens;
            if first.tokens[..shared] != other[..shared] {
                const BLOCK: usize = 256;
                // Locate the first mismatch inside the first unequal block.
                // Repeated comparisons can then reject on that token alone.
                let start = first.tokens[..shared]
                    .chunks_exact(BLOCK)
                    .zip(other.chunks_exact(BLOCK))
                    .take_while(|(a, b)| a == b)
                    .count()
                    * BLOCK;
                let end = shared.min(start + BLOCK);
                shared =
                    start + longest_common_prefix(&first.tokens[start..end], &other[start..end]);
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
