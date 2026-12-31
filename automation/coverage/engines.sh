#!/bin/bash
set -eu
sudo apt-get update -qq
sudo apt-get install -y libjavascriptcoregtk-4.1-dev libmozjs-115-dev
get() {
  curl -fsSL --retry 3 "$1" -o "$2"
  echo "$3  $2" | sha256sum -c -
}
get https://github.com/boa-dev/boa/releases/download/v0.22/boa-x86_64-unknown-linux-gnu boa d3484a63c9ee5f025de11379d055285a0bc015cf6d1d45b895e0d0f93566d671
get https://github.com/quickjs-ng/quickjs/releases/download/v0.19.0/qjs-linux-x86_64 ng a3ccc5e977de30b9441a9100fa07479f2e307330d9df6cd62dec0ea7e14393cb
get https://github.com/facebook/hermes/releases/download/v0.13.0/hermes-cli-linux.tar.gz hermes.tgz aead6eb0b8f563bb022354352eae32dad96c933330b6c1941b6db17674ca68ae
get https://bellard.org/quickjs/quickjs-2026-06-04.tar.xz qjs.xz b376e839b322978313d929fd20663b11ba58b75df5a46c126dd19ea2fa70ad2a
get https://codeload.github.com/jerryscript-project/jerryscript/tar.gz/refs/tags/v3.0.0 jerry.tgz 4d586d922ba575d95482693a45169ebe6cb539c4b5a0d256a6651a39e47bf0fc
chmod +x boa ng
tar xzf hermes.tgz
tar xf qjs.xz
make -j2 -C quickjs-2026-06-04 qjs
tar xzf jerry.tgz
(cd jerryscript-3.0.0 && python3 tools/build.py --build-type=MinSizeRel --compile-flag=-Wno-error)
cc jsc.c -o jsc $(pkg-config --cflags --libs javascriptcoregtk-4.1)
git init -q opon
git -C opon fetch --depth=1 https://github.com/kratejs/opon.git 1afc85aa53c4002c6ee5ad22c98072c0c5811ce7
git -C opon checkout --detach FETCH_HEAD
test "$(git -C opon rev-parse HEAD)" = 1afc85aa53c4002c6ee5ad22c98072c0c5811ce7
(cd opon && cargo build --release --locked -p opon-cli)
if [[ "${1:-}" != "--install-only" ]]; then python3 engines.py; fi
