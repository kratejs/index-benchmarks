#!/usr/bin/env bash
# Disposable Ubuntu 24.04 x86_64 runner. The browser binaries are unpacked into a private root.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
export PYTHONPATH="$here/.."
export FEATURE_TOOLS="$PWD/shell-tools"
mkdir -p "$FEATURE_TOOLS/temp"
export TMPDIR="$FEATURE_TOOLS/temp"
: "${CHECKS_OUT:?Provide a JSON result path}"
[[ "$(uname -sm)" == 'Linux x86_64' ]]
get() {
  curl -fsSL --retry 3 --max-time 180 "$1" -o "$2"
  echo "$3  $2" | sha256sum -c -
}
case "$1" in
  engines-shells)
    # Cross-compile to Linux ARM64 and run under user-mode emulation on x64.
    if ! command -v aarch64-linux-gnu-gcc >/dev/null || ! command -v qemu-aarch64 >/dev/null; then
      sudo apt-get update -qq
      sudo apt-get install -y gcc-aarch64-linux-gnu qemu-user
    fi
    export ARM64_EXAMPLE=1
    (
      cd "$FEATURE_TOOLS"
      get https://storage.googleapis.com/chromium-v8/official/canary/v8-linux64-rel-16.2.100.zip d8.zip 481dfdd53945079dc6a2339b836724df095a5cb78245c77b6f8966f9f761d486
      unzip -q d8.zip -d d8
      chmod +x d8/d8
      get https://codeload.github.com/quickjs-ng/quickjs/tar.gz/56499f410f593162fe2b64c782ca684fe0a3617d ngdev.tgz 00f88fd9fbd03c8c9f9a91553e2f2c7c66cf0091ec4d51f2e706a867a376cccd
      tar xf ngdev.tgz
      q=quickjs-56499f410f593162fe2b64c782ca684fe0a3617d
      cmake -S "$q" -B ngdev -DQJS_ENABLE_NAPI=ON -DCMAKE_BUILD_TYPE=Release
      cmake --build ngdev --target qjs_exe -j2
      cc -shared -fPIC -I"$q" "$here/../addon.c" -o binding.so
      get https://codeload.github.com/jerryscript-project/jerryscript/tar.gz/refs/tags/v3.0.0 jerry.tgz 4d586d922ba575d95482693a45169ebe6cb539c4b5a0d256a6651a39e47bf0fc
      tar xf jerry.tgz
      (
        cd jerryscript-3.0.0
        python3 tools/build.py --jobs=2 --build-type=MinSizeRel --compile-flag=-Wno-error --jerry-debugger=ON
        python3 tools/build.py --jobs=2 --build-type=MinSizeRel --compile-flag=-Wno-error --builddir=arm64 \
          --toolchain=cmake/toolchain_linux_aarch64.cmake --profile=es.next
        readelf -h arm64/bin/jerry | grep AArch64
      )
      mirror=https://mirrors.edge.kernel.org/ubuntu/pool
      get "$mirror/main/m/mozjs115/libmozjs-115-dev_115.10.0-1_amd64.deb" moz.deb 867cd1e67649b4b6ce974e7a0e30831b612933c16f49bd4ba182c20375877a40
      get "$mirror/main/m/mozjs115/libmozjs-115-0t64_115.10.0-1_amd64.deb" mozlib.deb af3dbc3ff4d082b2d8502586958c8fc0874f36532c218720bf3e53cdf38fcace
      get "$mirror/universe/w/webkit2gtk/libjavascriptcoregtk-bin_2.52.6-0ubuntu0.24.04.2_amd64.deb" jsc.deb 6d3dfd7f70bb75a4d4f5173d32f82408ebe5f0551e1cdc73c66a4179a3d57a99
      get "$mirror/main/w/webkit2gtk/libjavascriptcoregtk-4.1-0_2.52.6-0ubuntu0.24.04.2_amd64.deb" jsclib.deb ef4483cc2a26f0f9a432eb784a927f45a6f9efa5b48e9e1d187ffa8361a845f4
      for deb in moz.deb mozlib.deb jsc.deb jsclib.deb; do dpkg-deb -x "$deb" root; done
      c++ -std=c++17 -isystem root/usr/include/mozjs-115 "$here/spider.cpp" -Lroot/usr/lib/x86_64-linux-gnu -lmozjs-115 -o mozprobe
    )
    python3 -B "$here/shells.py"
    ;;
  engines-shermes)
    (
      cd "$FEATURE_TOOLS"
      get https://codeload.github.com/meta/hermes/tar.gz/0eb9b94e72438fa29e298f1756b96e38cfa3e033 hermesdev.tgz 218aaf3c56c4889a79da7ca05be963711126d72f987d072b2e8a0a41f8d234e1
      tar xf hermesdev.tgz
      h=hermes-0eb9b94e72438fa29e298f1756b96e38cfa3e033
      CC=clang CXX=clang++ cmake -S "$h" -B hdev -DCMAKE_BUILD_TYPE=Release \
        -DHERMES_ENABLE_WERROR=OFF -DHERMESVM_ALLOW_JIT=1 -DHERMES_ENABLE_TEST_SUITE=OFF \
        -DCMAKE_CXX_FLAGS_RELEASE="-O1 -DNDEBUG"
      cmake --build hdev --target shermes-dep hermes -j2
    )
    python3 -B "$here/shells.py" --modern
    ;;
  *) echo "Unknown supplemental suite" >&2; exit 2 ;;
esac
