#!/bin/bash
set -euo pipefail
test "$(uname -s)" = Linux
test "${RUNNER_ENVIRONMENT:-}" = github-hosted
export CHECKS_OUT=$(realpath -m "${CHECKS_OUT:?set output path}")
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
cp -R "$(dirname "$0")/wails/." "$stage/"
cp "$(dirname "$0")/wails-extra.go" "$stage/main.go"
cd "$stage"
go build -mod=readonly -tags 'desktop production webkit2_41' -o fixture .
for n in 1 2; do
 home="$stage/home$n"
 mkdir -p "$home/bin"
 printf '%s\n' '#!/bin/sh' 'printf "%s" "$1" > "$HOME/url"' > "$home/bin/xdg-open"
 chmod 700 "$home/bin/xdg-open"
 status=0
 HOME="$home" PATH="$home/bin:$PATH" LIBGL_ALWAYS_SOFTWARE=1 timeout 55 xvfb-run -a -s '-screen 0 1280x900x24' dbus-run-session -- bash -c 'openbox --sm-disable & wm=$!; trap "kill $wm || true" EXIT; sleep 1; ./fixture "$1"' test "trial$n.json" || status=$?
 echo "$status" > "trial$n.status"
done
python3 - <<'PY'
import json,os
from pathlib import Path
rows=[]
trials=[]
for n in (1,2):
    path=Path('trial%d.json'%n)
    status=path.with_suffix('.status').read_text().strip()
    trial=json.loads(path.read_text()) if path.is_file() else {}
    trials.append((trial,status))
for name,expected,scenario in [
 ('Native menus','activated','Find the native GTK submenu item by its label, activate it through GTK and check the Go callback. No accelerator tested.'),
 ('Native dialogs','OK','Find and click the OK button of a Wails message dialog through GTK. Verify the result in Go.'),
 ('File dialogs','true','Invoke the native GTK save button on a mapped Wails file chooser and verify the proposed temporary path is returned.'),
 ('Notifications','Local message note-1','Use a private simulated D-Bus notification service. Verify title and body delivery and return the default action to Go.'),
 ('Open external URLs','https://example.invalid/local','Check that BrowserOpenURL passes the URL to a test xdg-open handler. No real browser or network request.'),
 ('Printing','requested','Verify that WindowPrint calls a test replacement for window.print in WebKitGTK. No printer or output tested.'),
 ('Single instance','1 --relay','Confirm the first instance receives the argument from a second process. The Linux implementation exits 1 after forwarding.')]:
 rows.append(dict(id='wails',track='native',name=name,version='2.17.8',scenario='Wails GTK on Xvfb. '+scenario,expected=expected,actual=[t.get(name,'missing, exit '+s) for t,s in trials]))
json.dump(rows,open(os.environ['CHECKS_OUT'],'w'),indent=2)
PY
