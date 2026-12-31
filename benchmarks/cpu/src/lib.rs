// SPDX-License-Identifier: Apache-2.0
//! Isolated upstream CPU tests. Build through python3 -m scripts.cpu_checks.
#![allow(dead_code)]
extern crate self as ds_config;
extern crate self as ds_frontend;
include!("types.rs");

#[cfg(test)]
mod cacheslide;
#[cfg(test)]
mod dspark_control;
mod image_prefix;
#[cfg(test)]
mod kv_block;
#[cfg(test)]
mod kv_cache;
#[cfg(test)]
mod nums;
mod prefix_policy;
#[cfg(test)]
mod suffix_draft;

mod eviction;
pub use eviction::trace::replay;
#[cfg(test)]
mod paged_kv;
#[cfg(test)]
mod precision;
pub use eviction::turnover::replay as turnover;
mod lookup;
pub use lookup::replay as lookup;
pub use lookup::probe;
pub use lookup::occupancy;
