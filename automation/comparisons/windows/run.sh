#!/bin/bash
set -euo pipefail
test "$CI" = true
here="$(cd "$(dirname "$0")" && pwd)"
pwsh -NoProfile -File "$here/react.ps1"
python -m pip install psutil==7.2.2 Pillow==12.2.0
mkdir electron
(
  cd electron
  echo '{"name":"electronwindow","private":true}' > package.json
  npm install --prefix "$PWD" --no-audit --no-fund --ignore-scripts electron@45.8.3
  node node_modules/electron/install.js
  cp "$here/electron.cjs" .
)
python -B "$here/measure.py"
