#!/usr/bin/env bash
set -euo pipefail
: "${CHECKS_OUT:?missing CHECKS_OUT}"
export CHECKS_OUT="$(python3 -c 'import os;print(os.path.abspath(os.environ["CHECKS_OUT"]))')"
src="$(cd "$(dirname "$0")" && pwd)"
dir="$(mktemp -d "$PWD/services-adapters.XXXXXXXX")"
export npm_config_cache="$dir/.npm"
cp -R "$src"/{pages,*.js,*.mjs,*.cjs,package.json,package-lock.json,run.py} "$dir/"
cd "$dir"
test "$(node -v)" = v24.24.0
npm ci --ignore-scripts --no-audit --no-fund
if [[ -z "${DENO_BIN:-}" ]]; then
 python3 -B - <<'PY'
import os,sys
from pathlib import Path
sys.path.insert(0,os.environ['GITHUB_WORKSPACE'])
from automation.cli_matrix import binary
binary(Path.cwd(),'deno')
PY
 export DENO_BIN="$dir/deno"
fi
"$DENO_BIN" --version | grep -F 'deno 2.9.10 '
python3 -B run.py
