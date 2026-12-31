#!/bin/bash
set -eu
here=$(cd "$(dirname "$0")" && pwd)
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
python3 -m venv "$stage/venv"
"$stage/venv/bin/python" -m pip install --disable-pip-version-check PySide6-WebEngine==6.12.1.140 PySide6-Addons==6.12.1 PySide6-Essentials==6.12.1 shiboken6==6.12.1
ldd "$(find "$stage" -name libqxcb.so |head -1)"
"$stage/venv/bin/python" "$here/qt-web.py"
