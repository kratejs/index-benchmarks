#!/bin/bash
set -eu
export GATSBY_TELEMETRY_DISABLED=1 NG_CLI_ANALYTICS=false DENO_NO_UPDATE_CHECK=1
python3 -m pip install playwright==1.66.1
python3 -m playwright install chromium --only-shell
python3 web.py "$SUITE"
