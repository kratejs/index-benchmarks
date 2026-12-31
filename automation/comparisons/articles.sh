#!/bin/bash
# Run only in a new private work directory. The distribution archives are checksum pinned.
set -euo pipefail
: "${GITHUB_SHA:?provide source revision}"
: "${OUT:?provide destination}"
test ! -e package.json
here="$(cd "$(dirname "$0")" && pwd)"
export HOME="$PWD/local-home" npm_config_cache="$PWD/npm-cache" npm_config_prefix="$PWD/npm-prefix"
mkdir -p "$HOME"
echo '{"name":"index-article-check","version":"1.0.0","private":true}' >package.json
bash "$here/../coverage/static.sh"
python3 -B "$here/articles.py"
