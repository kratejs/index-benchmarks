"""Tauri GTK + Linux plugins on disposable Ubuntu CI. Use Xvfb, Openbox,
dbus-run-session, xdg-utils, desktop-file-utils, libwebkit2gtk-4.1-dev.
The macOS path builds and inspects a bundle only, with no application launch.
"""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile

base=Path(__file__).resolve().parent
dest=Path(os.environ['CHECKS_OUT']).resolve()
linux=sys.platform=='linux'
if sys.platform!='darwin' and not (linux and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted'):
    raise RuntimeError('Run GUI checks on hosted Ubuntu only')
checks={
 'http':('HTTP client','From an embedded page use the HTTP plugin’s fetch, send and body commands with a loopback-only permission. Check the custom request header, HTTP status and response bytes.'),
 'opener':('Open external URLs','Use the Opener plugin to pass a URL to an explicit local recorder. No browser or network access.'),
 'deeplink':('Deep link handling','Register a temporary scheme through the Deep Link plugin. Inspect the generated Linux desktop file and process a matching argument at launch. No OS link click tested.'),
 'login':('Launch at login','Use the Autostart plugin to enable and remove an XDG entry in a temporary profile. Verify the executable, argument and reported state. No login attempted.'),
 'remote':('Remote web content','Load two external URLs on the fixture’s loopback HTTP server. Verify their locations and receive a request from JavaScript on both pages.'),
 'panes':('Split panes','Enable the unstable feature. Add two child WebViews to one window and check their CSS viewport widths from the rendered pages.'),
 'cookies':('Cookie management','Read a cookie set by the loopback server through the Rust WebView API, remove it and query the jar again.'),
 'download':('Downloads','Give the child view a separate WebKit context. Request a loopback attachment, choose a destination in on_download and compare the saved bytes. The original shared-context run reported completion without passing the destination check.'),
 'lifecycle':('Application lifecycle','Observe Ready, ExitRequested and Exit from a running desktop application.'),
} if linux else {'assoc':('File associations','Bundle a debug macOS application and verify its custom extension in CFBundleDocumentTypes. No installation or Finder launch.')}

class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        extra={}
        mime='text/plain'
        body=b''
        if self.path in ('/left','/right'):
            mime='text/html'
            extra['Set-Cookie']='local_cookie=sample; Path=/; SameSite=Lax'
            body=b"""<!doctype html><a id="download" href="/file" download>Download</a>
            <script>addEventListener('load',()=>setTimeout(()=>fetch('/width'+location.pathname+'/'+innerWidth),220))</script>"""
        elif self.path=='/api' and self.headers.get('X-Local-Probe')=='answer':
            body=b'verified'
        elif self.path=='/file':
            extra['Content-Disposition']='attachment; filename="test.bin"'
            mime='application/octet-stream'
            body=b'checked'
        elif self.path.startswith('/width/'):
            _,_,side,value=self.path.split('/')
            if side in ('left','right') and value.isdigit():
                (self.server.trial/(side+'.width')).write_text(value)
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(body)))
        for k,v in extra.items():
            self.send_header(k,v)
        self.end_headers()
        self.wfile.write(body)

def observe(trial,binary):
    home=trial/'home'
    home.mkdir(mode=0o700)
    for sub in ('.config','data','cache','run'):
        (home/sub).mkdir(mode=0o700)
    handler=trial/'recorder'
    handler.write_text('#!/bin/sh\nprintf "%s" "$1" > "$HOME/../opened"\n')
    handler.chmod(0o700)
    env=dict(os.environ,HOME=str(home),XDG_CONFIG_HOME=str(home/'.config'),XDG_DATA_HOME=str(home/'data'),
             XDG_CACHE_HOME=str(home/'cache'),XDG_RUNTIME_DIR=str(home/'run'),LIBGL_ALWAYS_SOFTWARE='1',
             GDK_BACKEND='x11',WEBKIT_DISABLE_DMABUF_RENDERER='1',NO_PROXY='127.0.0.1,localhost',no_proxy='127.0.0.1,localhost')
    for k in ('DISPLAY','WAYLAND_DISPLAY','DBUS_SESSION_BUS_ADDRESS','APPIMAGE','APPDIR'):
        env.pop(k,None)
    shell='openbox --sm-disable & wm=$!; trap "kill $wm || true" EXIT; sleep 1; timeout 65 "$1" localprobe://item/42'
    with ThreadingHTTPServer(('127.0.0.1',19741),Fixture) as server:
        server.trial=trial
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            status=subprocess.run(['timeout','85','xvfb-run','-a','-s','-screen 0 1280x900x24','dbus-run-session',
                       '--','bash','-c',shell,'run',binary],env=env,cwd=trial).returncode
        finally:
            server.shutdown()
    data={key:(trial/key).read_text() if (trial/key).exists() else 'missing, exit '+str(status) for key in checks}
    data['lifecycle']=str(status==0 and all((trial/key).exists() for key in ('ready','exiting','exit'))).lower()
    return data

with tempfile.TemporaryDirectory() as d:
    stage=Path(d).resolve()
    src=stage/'project'
    shutil.copytree(base/'tauri-network',src)
    target=Path(os.environ.get('CARGO_TARGET_DIR',stage/'target')).resolve()
    build=dict(os.environ,CARGO_TARGET_DIR=str(target),CARGO_PROFILE_DEV_DEBUG='0',CARGO_INCREMENTAL='0')
    subprocess.run(['cargo','build','-j3','--locked'],cwd=src,env=build,check=True)
    binary=target/'debug/index-tauri-network'
    if not linux:
        cli=stage/'cli'
        shutil.copytree(base/'tauri-bundle',cli)
        subprocess.run(['npm','ci','--prefix',cli,'--ignore-scripts','--no-audit','--no-fund'],check=True)
    trials=[]
    for i in (1,2):
        trial=stage/str(i)
        trial.mkdir()
        if linux:
            trials.append(observe(trial,binary))
        else:
            (trial/'debug').mkdir()
            shutil.copy2(binary,trial/'debug'/binary.name)
            status=subprocess.run([cli/'node_modules/.bin/tauri','bundle','--ci','--debug','--bundles','app'],
                       cwd=src,env=dict(build,CARGO_TARGET_DIR=str(trial),CARGO_NET_OFFLINE='true')).returncode
            plist=trial/'debug/bundle/macos/Local Desktop Fixture.app/Contents/Info.plist'
            info=plistlib.loads(plist.read_bytes()) if plist.is_file() else {}
            rows=info.get('CFBundleDocumentTypes',[])
            ok=status==0 and any('localprobe' in x.get('CFBundleTypeExtensions',[]) for x in rows)
            print(rows)
            trials.append({'assoc':str(ok).lower()})
    rows=[dict(id='tauri',track='native',name=name,version='2.13.1' if linux else 'CLI 2.13.1',
                scenario=('Tauri WebKitGTK on Xvfb. ' if linux else '')+detail,
                expected={'http':'200 verified','download':'requested=true, completed=true, bytes=true'}.get(k,'true'),actual=[t[k] for t in trials])
          for k,(name,detail) in checks.items()]
    dest.write_text(json.dumps(rows,indent=2)+'\n')
