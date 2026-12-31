#!/bin/bash
# Run inside an empty directory on an Intel Mac with Node 24.
set -eu
curl -fsSL --retry 3 https://github.com/gohugoio/hugo/releases/download/v0.173.2/hugo_0.173.2_darwin-universal.pkg -o hugo.pkg
curl -fsSL --retry 3 https://github.com/getzola/zola/releases/download/v0.23.6/zola-v0.23.6-x86_64-apple-darwin.tar.gz -o zola.tar.gz
echo 'c822d34d40f5bb0c81e47aff7d720d12824a4df3245689312f50be4eb135103a  hugo.pkg
79a4d0ab51a4d863c068e6e594c6fce36f0aa17429a414ea63066f5910d14460  zola.tar.gz' | shasum -a 256 -c -
pkgutil --expand-full hugo.pkg unpacked
cp "$(find unpacked -type f -name hugo | head -1)" ./hugo
tar -xzf zola.tar.gz zola
npm install --prefix . --no-audit --no-fund --ignore-scripts @11ty/eleventy@3.2.0
./hugo version
./zola --version
