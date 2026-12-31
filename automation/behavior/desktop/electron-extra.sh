#!/bin/bash
set -euo pipefail
test "$(uname -s)" = Linux
test "${CI:-}" = true
export CHECKS_OUT=$(realpath -m "${CHECKS_OUT:?set output path}")
here=$(cd "$(dirname "$0")" && pwd)
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
cp -R "$here/electron-extra/." "$stage/"
cd "$stage"
npm ci --prefix "$stage" --no-fund --no-audit --ignore-scripts
node node_modules/electron/install.js
sudo chown root:root node_modules/electron/dist/chrome-sandbox
sudo chmod 4755 node_modules/electron/dist/chrome-sandbox
mkdir -p "$stage/work-home"
export HOME="$stage/work-home" LIBGL_ALWAYS_SOFTWARE=1
timeout 195 xvfb-run -a -s '-screen 0 1280x900x24' dbus-run-session -- node runner.cjs
