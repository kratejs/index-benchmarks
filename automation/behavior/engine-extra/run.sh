#!/usr/bin/env bash
# Run from an empty per-job scratch directory. CHECKS_OUT must be an absolute path.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
: "${CHECKS_OUT:?Provide a JSON result path}"
export FEATURE_TOOLS="$PWD/extra-tools"
mkdir -p "$FEATURE_TOOLS"/{temp,home}
export TMPDIR="$FEATURE_TOOLS/temp"
export CARGO_TARGET_DIR="$FEATURE_TOOLS/target" CARGO_HOME="$FEATURE_TOOLS/cargo"
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2
export DENO_NO_UPDATE_CHECK=1 BUN_DISABLE_TELEMETRY=1
suite="${1:?Select a suite}"
if [[ "$suite" == engines-jsc ]]; then
  clang -fobjc-arc -framework Foundation -framework JavaScriptCore "$here/apple.m" -o "$FEATURE_TOOLS/apple"
  python3 -B "$here/apple.py"
  exit
fi
[[ "$(uname -sm)" == 'Linux x86_64' ]]
[[ "$(node -v)" == 'v24.24.0' ]]
python3 -B "$here/install.py" "$suite"
(
cd "$FEATURE_TOOLS"
case "$suite" in
  runtimes-extra)
    include="$(dirname "$(command -v node)")/../include/node"
    cc -shared -fPIC -I"$include" "$here/addon.c" -o answer.node
    cc -shared -fPIC "$here/add.c" -o add.so
    c++ -std=c++20 -shared -fPIC -I"$include" "$here/v8.cpp" -o example.node
    ;;
  engines-hermes)
    h=src/hermes-0.13.0
    # Linux uses libstdc++, whose locks lack the libc++ annotations
    # assumed by Hermes 0.13's optional Clang analysis pass.
    # GCC 14 no longer includes <string> transitively for DomainState.cpp.
    CC=clang CXX=clang++ cmake -S "$h" -B hb -DCMAKE_BUILD_TYPE=Release -DHERMES_THREAD_SAFETY_ANALYSIS=OFF \
      -DCMAKE_CXX_FLAGS_RELEASE="-O1 -DNDEBUG -include string" -DHERMES_ENABLE_TEST_SUITE=OFF \
      -DHERMES_BUILD_APPLE_FRAMEWORK=OFF -DHERMES_ENABLE_WERROR=OFF -DBUILD_SHARED_LIBS=ON
    cmake --build hb --target libhermes -j2
    clang++ -std=c++17 "$here/hermes.cpp" -I"$h/API" -I"$h/API/jsi" -I"$h/public" \
      -Lhb/API/hermes -Lhb/jsi -Wl,-rpath,"$PWD/hb/API/hermes" -Wl,-rpath,"$PWD/hb/jsi" \
      -lhermes -ljsi -o hermesprobe
    ;;
  engines-extra)
    if ! command -v js115 >/dev/null; then
      sudo apt-get update -qq
      sudo apt-get install -y libmozjs-115-dev
    fi
    ln -s "$(command -v js115)" js115
    q=src/quickjs-2026-06-04
    make -j2 -C "$q" qjs qjsc libquickjs.a run-test262
    cc "$here/quick.c" -I"$q" "$q/libquickjs.a" -lm -lpthread -ldl -o quickprobe
    cmake -S src/quickjs-0.19.0 -B ngbuild -DCMAKE_BUILD_TYPE=Release
    cmake --build ngbuild --target run-test262 -j2
    cc -c quickjs-amalgam.c -o ng.o
    cc -DNG -I. "$here/quick.c" ng.o -lm -lpthread -ldl -o ngprobe
    cc -I. "$here/bytecode.c" ng.o -lm -lpthread -ldl -o bytecode
    j=src/jerryscript-3.0.0
    (cd "$j" && python3 tools/build.py --jobs=2 --build-type=MinSizeRel --compile-flag=-Wno-error \
      --mem-heap=768 --stack-limit=256 --cmake-param=-DJERRY_MEM_STATS=ON \
      --snapshot-save=ON --snapshot-exec=ON --vm-exec-stop=ON --promise-callback=ON)
    cc "$here/jerry.c" -I"$j/jerry-core/include" -L"$j/build/lib" -ljerry-core -ljerry-port -lm -o jerryprobe
    cargo build --manifest-path "$here/boa/Cargo.toml" --locked
    op=src/opon-1afc85aa53c4002c6ee5ad22c98072c0c5811ce7
    # Add the host example only in the verified source archive in this job's scratch space.
    cp "$here/opon.rs" "$op/crates/opon/examples/feature_checks.rs"
    (cd "$op" && cargo build --locked -p opon-cli -p opon-test262 &&
      cargo build --locked -p opon --example feature_checks --features macro)
    ;;
esac
)
case "$suite" in
  engines-extra)
    export JS115_VERSION="$(dpkg-query -W '-f=${Version}' libmozjs-115-dev)"
    python3 -B "$here/engines.py" ;;
  engines-hermes) python3 -B "$here/engines.py" --hermes ;;
  runtimes-extra) python3 -B "$here/runtimes.py" ;;
esac
