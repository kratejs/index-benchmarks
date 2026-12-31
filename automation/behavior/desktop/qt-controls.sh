#!/bin/bash
set -eu
: "${CHECKS_OUT:?set output file}"
here=$(cd "$(dirname "$0")" && pwd)
run=$(mktemp -d)
trap 'rm -rf "$run"' EXIT
python3 -m venv "$run/venv"
"$run/venv/bin/python" -m pip install --disable-pip-version-check PySide6-Essentials==6.12.1 shiboken6==6.12.1
HOME="$run" QT_QPA_PLATFORM=offscreen "$run/venv/bin/python" "$here/qt-controls.py"
