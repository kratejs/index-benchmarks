#!/usr/bin/env bash
# Run one group in an isolated scratch directory. Caller supplies CHECKS_OUT.
set -euo pipefail
: "${CHECKS_OUT:?missing CHECKS_OUT}"
export CHECKS_OUT="$(python3 -c 'import os;print(os.path.abspath(os.environ["CHECKS_OUT"]))')"
src="$(cd "$(dirname "$0")" && pwd)"
dir="$(mktemp -d "$PWD/services.XXXXXXXX")"
export TOOLS="$dir/tools" TMPDIR="$dir/tmp"
export npm_config_cache="$dir/npm-cache" GOTOOLCHAIN=local GOPATH="$dir/gopath" GOCACHE="$dir/gocache"
export CARGO_HOME="$dir/cargo" CARGO_TARGET_DIR="$dir/target" GOTELEMETRY=off
export GOMAXPROCS=3 CARGO_BUILD_JOBS=3 BUN_DISABLE_TELEMETRY=1
mkdir -p "$TOOLS" "$TMPDIR"
cp -R "$src"/{go,native,js} "$dir/"
cp "$src"/{install.py,tools.json,package.json,package-lock.json,server.py} "$dir/"
cd "$dir"
test "$(node -v)" = v24.24.0
case "$1" in
 services-js)
  npm ci --legacy-peer-deps --no-fund --no-audit --ignore-scripts
  python3 -B install.py "$TOOLS" js
  test "$("$TOOLS/bun" --version)" = 1.5.0
  python3 -B server.py express fastify hono elysia ;;
 services-compiled)
  python3 -B install.py "$TOOLS" compiled
  export PATH="$TOOLS/go/bin:$PATH"
  go version
  rustc --version
  (cd go && go mod download && go mod verify && go build -mod=readonly -o "$TOOLS/records-go" .)
  (cd native && cargo build --locked && cargo check --locked --offline)
  cp "$CARGO_TARGET_DIR/debug/records" "$TOOLS/records-rust"
  python3 -B server.py gin go-net-http axum actix-web ;;
 services-static)
  cp "$src"/static.py .
  npm ci --legacy-peer-deps --ignore-scripts --no-audit --no-fund
  python3 -B install.py "$TOOLS" static
  "$TOOLS/hugo" version
  "$TOOLS/zola" --version
  python3 -B static.py ;;
 *) echo 'Unknown service group' >&2 ; exit 2 ;;
esac
