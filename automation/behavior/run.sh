#!/bin/bash
set -euo pipefail
here="$GITHUB_WORKSPACE/automation/behavior"
mkdir -p "$OUT"
export CHECKS_OUT="$PWD/checks.json"
case "$SUITE" in
  routes) python3 -B "$here/web/run.py" remix react-router fresh ;;
  qt) bash "$here/desktop/qt.sh" ;;
  electron)
    set --
    source "$GITHUB_WORKSPACE/automation/coverage/display.sh"
    bash "$here/desktop/electron.sh"
    ;;
  *) echo "Unknown suite" >&2; exit 2;;
esac
python3 -B "$here/receipt.py"
