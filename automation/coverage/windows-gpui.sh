#!/bin/bash
set -eu
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_INCREMENTAL=0
ref=63d9ea1117201055b5e7b4374b80e627dddd43f1
git init -q krate
cd krate
git fetch --depth=1 https://github.com/kratejs/krate.git "$ref"
git checkout --detach FETCH_HEAD
test "$(git rev-parse HEAD)" = "$ref"
npm install -g pnpm@11.9.0
pnpm install --frozen-lockfile --ignore-scripts
pnpm -r --filter '@krate/core...' --filter '@krate/runtime...' --filter '@krate/app...' build
cargo build --locked -p krate-cli -p krate-native-shell
python crates/krate-native-shell/tools/bench/desktop.py --bin target/debug --renderer native --window gpui --sha "$ref" --rounds 3 --out ../gpui.json
cd ..
python gpui.py
