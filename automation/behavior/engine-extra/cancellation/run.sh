#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
export PYTHONPATH="$here/.."
export FEATURE_TOOLS="$PWD"
[[ "$(node -v)" == 'v24.24.0' ]]
include="$(dirname "$(command -v node)")/../include/node"
c++ -std=c++20 -shared -fPIC -I"$include" "$here/task.cpp" -o task.node
python3 -B "$here/task.py"
