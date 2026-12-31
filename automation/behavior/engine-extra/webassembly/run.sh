#!/usr/bin/env bash
# Node 24.24.0, Ubuntu 24.04. Rust tooling, package cache and build output are private.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
export PYTHONPATH="$here/.."
export FEATURE_TOOLS="$PWD/portable-examples"
export RUSTUP_HOME="$FEATURE_TOOLS/rust" CARGO_HOME="$FEATURE_TOOLS/cargo"
export CARGO_TARGET_DIR="$FEATURE_TOOLS/target" CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0
export CARGO_TARGET_WASM32_UNKNOWN_UNKNOWN_RUSTFLAGS='--cfg getrandom_backend="wasm_js"'
export TMPDIR="$FEATURE_TOOLS/temp"
mkdir -p "$TMPDIR"
: "${CHECKS_OUT:?Provide a JSON result path}"
[[ "$(uname -sm)" == 'Linux x86_64' ]]
get() {
  curl -fsSL --retry 3 --max-time 240 "$1" -o "$2"
  echo "$3  $2" | sha256sum -c -
}
(
 cd "$FEATURE_TOOLS"
 rustup toolchain install 1.101.0 --no-self-update --profile minimal --target wasm32-unknown-unknown
 rustup run 1.101.0 cargo build --locked --manifest-path "$here/Cargo.toml" --target wasm32-unknown-unknown
 get https://github.com/wasm-bindgen/wasm-bindgen/releases/download/0.2.132/wasm-bindgen-0.2.132-x86_64-unknown-linux-musl.tar.gz bindgen.tgz b541dbefbab6f8aa68dd86bc0f52a3877bd5ef042bc851639616536ead9bc630
 tar xf bindgen.tgz
 ./wasm-bindgen-0.2.132-x86_64-unknown-linux-musl/wasm-bindgen --target nodejs --out-dir wasm "$CARGO_TARGET_DIR/wasm32-unknown-unknown/debug/boa_wasm_example.wasm"
 mirror=https://mirrors.edge.kernel.org/ubuntu/pool/main/m/mozjs115
 get "$mirror/libmozjs-115-dev_115.10.0-1_amd64.deb" moz.deb 867cd1e67649b4b6ce974e7a0e30831b612933c16f49bd4ba182c20375877a40
 get "$mirror/libmozjs-115-0t64_115.10.0-1_amd64.deb" mozlib.deb af3dbc3ff4d082b2d8502586958c8fc0874f36532c218720bf3e53cdf38fcace
 for deb in moz.deb mozlib.deb; do dpkg-deb -x "$deb" root; done
 get "$mirror/mozjs115_115.10.0.orig.tar.xz" mozsrc.xz 9f59a734cd5d5444b1afc2f83c1c7c8098fc781c04bf856550f64f240e644219
 # Only extract the runner, one named test and the suite setup scripts it loads.
 t=firefox-115.10.0/js/src/tests
 tar xf mozsrc.xz "$t/lib" "$t/jstests.py" "$t/jstests.list" "$t/shell.js" \
  "$t/test262/shell.js" "$t/test262/built-ins/shell.js" "$t/test262/built-ins/Array/shell.js" \
  "$t/test262/built-ins/Array/prototype/shell.js" "$t/test262/built-ins/Array/prototype/map/shell.js" \
  "$t/test262/built-ins/Array/prototype/map/length.js"
)
# The older Mozilla harness imports pipes, available in Ubuntu's system Python 3.12.
python3 -B "$here/examples.py"
