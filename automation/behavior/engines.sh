#!/bin/bash
set -euo pipefail
export DENO_NO_UPDATE_CHECK=1 BUN_DISABLE_TELEMETRY=1 CARGO_INCREMENTAL=0 CARGO_PROFILE_RELEASE_DEBUG=0
cp "$GITHUB_WORKSPACE/automation/coverage/jsc.c" .
bash "$GITHUB_WORKSPACE/automation/coverage/engines.sh" --install-only
python3 -B - <<'PY'
import os,sys
from pathlib import Path
root=Path(os.environ['GITHUB_WORKSPACE'])
folder=Path.cwd()
os.chdir(root)
sys.path.insert(0,str(root))
from automation.cli_matrix import binary
for tool in ('bun','deno'):
    binary(folder,tool)
PY
banner="$(./hermes -version 2>&1 | grep -E 'Hermes release|bytecode version|HBC file format' | paste -sd ' ' - || true)"
python3 -B "$GITHUB_WORKSPACE/automation/behavior/engine_checks.py" \
  --tool opon ./opon/target/release/opon "$(git -C opon rev-parse HEAD)" \
  --tool boa ./boa 0.22.0 \
  --tool hermes ./hermes "0.13.0 release asset · $banner" \
  --tool spidermonkey js115 "$(dpkg-query -W '-f=${Version}' libmozjs-115-dev)" \
  --tool javascriptcore ./jsc "$(dpkg-query -W '-f=${Version}' libjavascriptcoregtk-4.1-dev)" \
  --tool jerryscript ./jerryscript-3.0.0/build/bin/jerry 3.0.0 \
  --tool quickjs ./quickjs-2026-06-04/qjs 2026-06-04 \
  --tool quickjs-ng ./ng 0.19.0 \
  --tool v8 node "$(node -p 'process.versions.v8') via Node $(node -v)" \
  --tool node-js node "$(node -v)" \
  --tool bun ./bun 1.5.0 \
  --tool deno ./deno 2.9.10
