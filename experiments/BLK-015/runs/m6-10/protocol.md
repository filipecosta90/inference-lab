# BLK-015 | Check the submitted restore selector

Repeat the [192-token trial](../m6-09/protocol.md) using the [full snapshot
layout and submitted function](../../../../scripts/native_restore.py).
Use the same primary, 17 controls, six A/A calibrations, order, timing
boundaries, oracle and gates. No extensions. Require identical resident
states and decisions to m6-09. Keep any regressions.

Compare upstream 4f17b09e5ca332d73021011e1f59ea0d8cdef710 with candidate
fc561d1fa29fb71ba507c8927b7a9fdef92efe3d. Compile both selectors together,
wrapping the original inline loop in a function with the same slice and
prompt inputs. Use upstream's current eviction code for setup. Materialize
the real Rust snapshot and window block types outside timing. Give each
snapshot the logical block count, with empty payloads and shared references.
This tests host selection on warm synthetic data. There is no full engine
build, GPU, CUDA, live request traffic or change to tensor arithmetic.
Use the isolated locked Cargo release profile as in m6-09.
