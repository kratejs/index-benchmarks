#!/bin/bash
set -eu
export CHECKS_OUT=$(python3 -c 'import os; print(os.path.abspath(os.environ["CHECKS_OUT"]))')
here=$(cd "$(dirname "$0")" && pwd)
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
cp -R "$here/flutter" "$stage/project"
cp "$here/flutter-extra.dart" "$stage/project/test/desktop_test.dart"
cd "$stage/project"
flutter --version |grep 'Flutter 3.50.4'
flutter pub get --enforce-lockfile
flutter test --no-pub --reporter expanded
