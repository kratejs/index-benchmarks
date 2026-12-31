#!/bin/bash
set -eu
python3 -m pip install -r "$GITHUB_WORKSPACE/tools/requirements.txt"
PYTHONPATH="$GITHUB_WORKSPACE" python3 ssr.py "${SUITE#ssr-}" || { tail -30 app/build.log; exit 1; }
