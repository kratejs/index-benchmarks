"""Run selected Krate upstream WebKitGTK tests in isolated Linux CI displays.
Requires Ubuntu, libwebkit2gtk-4.1-0, xvfb, xauth, xdotool, openbox and dbus-x11.
The tested suite has its own harness. Verify each named case actually ran.
"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

REV = '63d9ea1117201055b5e7b4374b80e627dddd43f1'
CASES = {
 'page': [('Linux WebView integration','Post binary data and stream results in the embedded GTK WebView.'),
          ('Headless testing','Run the upstream platform integration test on a virtual Linux display. The CLI driver is outside this check.')],
 'two_windows': [('Multiple windows','Open two windows and verify each reports back. Close one and confirm it no longer accepts commands.')],
 'controls': [('Window management','Minimize, focus, hide, show and toggle full screen in a managed X11 window.')],
 'views': [('Split panes','Set up a horizontal and vertical split, then check the measured width and height of each view.')],
 'clipboard': [('Clipboard access','Copy text, HTML, PNG, file paths and a custom format on an isolated X clipboard and check replacement and clearing.')],
 'dialogs': [('Native dialogs','Accept and dismiss GTK message prompts through simulated key presses.'),
             ('File dialogs','Select a file through the GTK dialog and cancel a second picker.')],
 'menus': [('Native menus','Set application menus, invoke accelerators and check menu events.')],
 'tray': [('System tray','Register, click and remove an icon with the suite’s isolated X11 tray manager.')],
 'shortcuts': [('Global shortcuts','Register, trigger, unregister and re-register a shortcut on the virtual display.')],
 'downloads': [('Downloads','Download local resources, inspect bytes and duplicate filenames, and cancel refused files.')],
 'cookies': [('Cookie management','Set and delete site cookies in the WebKit jar and verify selective clearing of local storage. No remote navigation.')],
 'contents': [('Page zoom','Zoom the WebView to 2× and measure the logical page width.'),
              ('Find in page','Find three text matches, advance to the second one and move back.'),
              ('Screenshot automation','Decode a captured PNG and check dimensions and pixel color in visible and offscreen views.'),
              ('PDF export','Export portrait and landscape PDFs to temporary files and inspect the PDF headers.')],
 'permissions': [('Camera and microphone','Check permission decisions and track kinds for simulated WebKit camera and microphone devices. No physical devices used.'),
                 ('Screen capture','Deny and allow a simulated display capture request in WebKitGTK. No desktop portal or real screen capture.')],
 'sizes_at_the_answer': [('Remote web content','Add a remote view served on loopback beside a local view, resize the split and remove the view. No public site contacted.')],
}
def run_case(binary, source, name, run_dir):
    home = run_dir / 'home'
    home.mkdir(parents=True)
    env = dict(os.environ, KRATE_NATIVE_GUI='1', HOME=str(home), LIBGL_ALWAYS_SOFTWARE='1',
               XDG_CACHE_HOME=str(home/'.cache'),XDG_CONFIG_HOME=str(home/'.config'),
               XDG_DATA_HOME=str(home/'.local/share'),TMPDIR=str(run_dir))
    for key in ('KRATE_ON_DISPLAY','DISPLAY','WAYLAND_DISPLAY','DBUS_SESSION_BUS_ADDRESS'):
        env.pop(key,None)
    command = ['timeout','125s','dbus-run-session','--',str(source/'crates/krate-native-platform/tests/on-display.sh'),str(binary),name]
    out = subprocess.run(command, cwd=source, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    print(out.stdout[-2200:],flush=True)
    if out.returncode:
        return 'scenario failed, exit ' + str(out.returncode)
    if 'skipped:' in out.stdout or not re.search(r'^test '+re.escape(name)+r' \([0-9]+ ms\) \.\.\. ok$',out.stdout,re.M):
        return 'missing or skipped'
    return 'assertions passed'

if sys.platform != 'linux' or os.environ.get('GITHUB_ACTIONS') != 'true':
    raise RuntimeError('Reserved for isolated GitHub-hosted Linux CI')
dest = Path(os.environ['CHECKS_OUT']).resolve()
with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    src = root/'source'
    src.mkdir()
    for args in (['init','-q'],['fetch','--depth=1','https://github.com/kratejs/krate.git',REV],['checkout','--quiet','--detach','FETCH_HEAD']):
        subprocess.run(['git',*args],cwd=src,check=True)
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=src,text=True).strip()!=REV:
        raise RuntimeError('unexpected Krate revision')
    build = subprocess.check_output(['cargo','test','--locked','-j3','-p','krate-native-platform','--test','it','--no-run','--message-format=json'],
             cwd=src,text=True, env=dict(os.environ,CARGO_PROFILE_DEV_DEBUG='0',CARGO_INCREMENTAL='0'))
    binary, = [Path(x['executable']) for x in map(json.loads,build.splitlines()) if x.get('executable') and x['target']['name']=='it']
    rows = []
    for case, checks in CASES.items():
        actual = []
        for trial in (1,2):
            print(case,trial,flush=True)
            actual.append(run_case(binary,src,case,root/(case+str(trial))))
        for name,detail in checks:
            rows.append(dict(id='krate-webview',track='native',name=name,version=REV[:10],
                  scenario='Krate WebKitGTK on Xvfb, upstream '+case+' scenario. '+detail,
                  expected='assertions passed',actual=actual))
        dest.write_text(json.dumps(rows,indent=2)+'\n')
