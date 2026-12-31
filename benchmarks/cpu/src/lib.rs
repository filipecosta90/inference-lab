// SPDX-License-Identifier: Apache-2.0
//! Isolated upstream CPU tests. Build through python3 -m scripts.cpu_checks.
#![allow(dead_code)]
extern crate self as ds_config;
extern crate self as ds_frontend;
include!("types.rs");

mod cacheslide;
mod dspark_control;
mod image_prefix;
mod kv_block;
mod kv_cache;
mod nums;
mod prefix_policy;
mod suffix_draft;

mod eviction;
mod paged_kv;
