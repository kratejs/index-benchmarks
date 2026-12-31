#!/bin/bash
set -euo pipefail
here="$GITHUB_WORKSPACE/automation/comparisons"
export DENO_NO_UPDATE_CHECK=1 BUN_DISABLE_TELEMETRY=1 CARGO_INCREMENTAL=0 CARGO_PROFILE_RELEASE_DEBUG=0
if [[ "$(uname -s)" == Linux ]]; then
  export MEASURE_CHILD="$PWD/measure-child"
  cc -O2 -Werror -Wall "$here/child.c" -o "$MEASURE_CHILD"
fi
case "$SUITE" in
  windows-ui) bash "$here/windows/run.sh" ;;
  windows-*)
    python -m pip install psutil==7.2.2 Pillow==12.2.0
    python -B "$here/windows/desktop.py" "${SUITE#windows-}"
    ;;
  catalogue-*)
    python3 -m venv browser-env
    browser-env/bin/pip install playwright==1.66.1
    browser-env/bin/playwright install --with-deps chromium --only-shell
    browser-env/bin/python -B "$here/catalogue.py" "${SUITE#catalogue-}"
    ;;
  api-*)
    python3 -m venv cpu-env
    cpu-env/bin/pip install psutil==7.2.2
    cpu-env/bin/python -B "$here/http_suite.py" "${SUITE#api-}"
    ;;
  shells)
    cp "$GITHUB_WORKSPACE/automation/coverage/jsc.c" .
    bash "$GITHUB_WORKSPACE/automation/coverage/engines.sh" --install-only
    python3 -B "$here/shells.py"
    ;;
  *) echo "Unknown suite" >&2; exit 2;;
esac
