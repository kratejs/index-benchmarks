#!/bin/bash
set -euo pipefail
test "$(uname -s)" = Linux
test "${CI:-}" = true
export CHECKS_OUT=$(realpath -m "${CHECKS_OUT:?set output path}")
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
cp -R "$(dirname "$0")/wails/." "$stage/"
cd "$stage"
go build -mod=readonly -tags 'desktop production webkit2_41' -o fixture .
for n in 1 2; do
 mkdir -p "home$n"
 HOME="$stage/home$n" LIBGL_ALWAYS_SOFTWARE=1 timeout 45 xvfb-run -a -s '-screen 0 1280x900x24' dbus-run-session -- ./fixture "trial$n.json"
done
python3 - <<'PY'
import json,os
trials=[json.load(open('trial%d.json'%n)) for n in [1,2]]
rows=[]
for name,expected,scenario in [
 ('Host process messaging','42','Send a JS result back to Go via a runtime event.'),
 ('Linux WebView integration','true','Read the embedded DOM in WebKitGTK and verify its computed value through a runtime message.'),
 ('Clipboard access','café','Round-trip Unicode text through the isolated X11 clipboard.'),
 ('Window management','540x340','Change the application size and read it back.'),
 ('Display information','true','Query the virtual display through ScreenGetAll and check its logical width.'),
 ('Logging','true','Send an info message and observe it in a configured logger.'),
 ('Application lifecycle','true','Check that startup, DOM-ready and shutdown callbacks fire.')]:
 rows.append(dict(id='wails',track='native',name=name,version='2.17.8',scenario='Wails with WebKitGTK on Xvfb. '+scenario,expected=expected,actual=[trial.get(name,'missing') for trial in trials]))
json.dump(rows,open(os.environ['CHECKS_OUT'],'w'),indent=2)
PY
