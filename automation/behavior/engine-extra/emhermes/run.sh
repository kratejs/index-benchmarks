#!/usr/bin/env bash
# Hermes's documented two-stage build. Run in an empty Linux x64 CI directory.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
: "${CHECKS_OUT:?Provide a JSON result path}"
[[ "$(uname -sm)" == 'Linux x86_64' ]]
[[ "$(node -v)" == 'v24.24.0' ]]
export PYTHONPATH="$here/.." FEATURE_TOOLS="$PWD/emscripten"
export TMPDIR="$FEATURE_TOOLS/temp" EMCC_CORES=2
mkdir -p "$TMPDIR"
(
  cd "$FEATURE_TOOLS"
  h=hermes-0eb9b94e72438fa29e298f1756b96e38cfa3e033
  curl -fsSL --retry 3 --max-time 180 https://codeload.github.com/meta/hermes/tar.gz/0eb9b94e72438fa29e298f1756b96e38cfa3e033 -o hermesdev.tgz
  echo '218aaf3c56c4889a79da7ca05be963711126d72f987d072b2e8a0a41f8d234e1  hermesdev.tgz' | sha256sum -c -
  tar xf hermesdev.tgz
  curl -fsSL --retry 3 --max-time 300 https://storage.googleapis.com/webassembly/emscripten-releases-builds/linux/0c579737e35d4ae5609d3984dbda51ac113f7dff/wasm-binaries.tar.xz -o em.xz
  echo '7f9040402eddaa48a673ba1d4268a83b3271222fe6534d7d579f8607e715ebd0  em.xz' | sha256sum -c -
  mkdir -p em
  tar xf em.xz --strip-components=1 -C em
  CC=clang CXX=clang++ cmake -S "$h" -B hdev -DCMAKE_BUILD_TYPE=Release \
    -DHERMES_ENABLE_WERROR=OFF -DHERMES_ENABLE_TEST_SUITE=OFF \
    -DCMAKE_CXX_FLAGS_RELEASE="-O1 -DNDEBUG"
  cmake --build hdev --target hermesc shermes -j2
  export EM_CONFIG="$PWD/emsdk.py" PATH="$PWD/em/emscripten:$PATH"
  printf "LLVM_ROOT = '%s/em/bin'\nBINARYEN_ROOT = '%s/em'\nNODE_JS = '%s'\n" "$PWD" "$PWD" "$(command -v node)" >"$EM_CONFIG"
  emcc --version
  cmake -S "$h" -B wasm-hermes -DCMAKE_TOOLCHAIN_FILE="$PWD/em/emscripten/cmake/Modules/Platform/Emscripten.cmake" \
    -DCMAKE_BUILD_TYPE=Release -DHERMES_ENABLE_WERROR=OFF -DHERMES_ENABLE_TEST_SUITE=OFF \
    -DIMPORT_HOST_COMPILERS="$PWD/hdev/ImportHostCompilers.cmake" \
    -DHAVE_SYS_IOCTL_H=0 -DCMAKE_C_FLAGS=-pthread -DCMAKE_CXX_FLAGS=-pthread \
    -DCMAKE_EXE_LINKER_FLAGS="-pthread -sPTHREAD_POOL_SIZE=2 -sEXIT_RUNTIME=1 -sNODERAWFS=1 -sALLOW_MEMORY_GROWTH=1 -sSTACK_SIZE=256KB" \
    -DCMAKE_CXX_FLAGS_RELEASE="-O1 -DNDEBUG"
  cmake --build wasm-hermes --target hermes -j2
)
python3 -B "$here/example.py"
