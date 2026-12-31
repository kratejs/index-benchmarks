#!/bin/bash
set -eu
export CHECKS_OUT=$(python3 -c 'import os; print(os.path.abspath(os.environ["CHECKS_OUT"]))')
here=$(cd "$(dirname "$0")" && pwd)
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$stage/target}"
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_INCREMENTAL=0 SLINT_STYLE=fluent SLINT_EMIT_DEBUG_INFO=1
cargo run --manifest-path "$here/slint-extra/Cargo.toml" -j2 --locked
