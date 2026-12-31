#!/bin/bash
set -eu
export CHECKS_OUT=$(python3 -c 'import os; print(os.path.abspath(os.environ["CHECKS_OUT"]))')
here=$(cd "$(dirname "$0")" && pwd)
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
cp -R "$here/tauri" "$stage/project"
cd "$stage/project"
npm ci --ignore-scripts --no-audit --no-fund
node checks.mjs
