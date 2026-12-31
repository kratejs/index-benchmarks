#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
export PYTHONPATH="$here/.."
export FEATURE_TOOLS="$PWD"
[[ "$(node -v)" == 'v24.24.0' ]]
# Pinned mozilla-release shell, build 20261211005322 from mozilla-spidermonkey/sm-wasi-demo/data.json
curl -fsSL --retry 3 --max-time 180 https://firefoxci.taskcluster-artifacts.net/U_yFifQRQxGiqUKkOP46Lw/1/public/build/js.wasm -o spider.wasm
echo "f3292138061cb6d34600df25e800ac9845f1b7002275271f997576f7c6eeb3b0  spider.wasm" | sha256sum -c -
python3 -B "$here/example.py"
