#!/bin/bash
set -euo pipefail
here="$GITHUB_WORKSPACE/automation/behavior"
mkdir -p "$OUT"
export CHECKS_OUT="$PWD/checks.json"
case "$SUITE" in
  routes) python3 -B "$here/web/run.py" remix react-router fresh ;;
  frameworks) python3 -B "$here/web/run.py" krate next-js astro nuxt sveltekit ;;
  clients) python3 -B "$here/web/run.py" angular gatsby solidstart tanstack-start qwik-city ;;
  qt)
    sudo apt-get update -qq
    sudo apt-get install -y libegl1 libgl1 libxkbcommon0 libdbus-1-3 libfontconfig1
    bash "$here/desktop/qt.sh"
    ;;
  wails)
    source "$GITHUB_WORKSPACE/automation/coverage/display.sh" libwebkit2gtk-4.1-dev
    bash "$here/desktop/wails.sh"
    ;;
  flutter)
    git clone -q --depth 1 -b 3.50.4 https://github.com/flutter/flutter.git sdk
    export PATH="$PWD/sdk/bin:$PATH"
    flutter config --no-analytics
    bash "$here/desktop/flutter.sh"
    ;;
  electron)
    set --
    source "$GITHUB_WORKSPACE/automation/coverage/display.sh"
    bash "$here/desktop/electron.sh"
    ;;
  *) echo "Unknown suite" >&2; exit 2;;
esac
python3 -B "$here/receipt.py"
