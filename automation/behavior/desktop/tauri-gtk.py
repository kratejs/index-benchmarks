"""Build a pinned Tauri sample. On macOS, inspect a bundle without launching.
On hosted Ubuntu CI, inspect a deb package and run the GTK application under Xvfb.
Requires libwebkit2gtk-4.1-dev libayatana-appindicator3-dev librsvg2-dev
xvfb xauth openbox dbus-x11 xdotool on Ubuntu 24.04, plus Node and Rust.
"""
from pathlib import Path
import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile

linux=sys.platform=='linux'
if sys.platform!='darwin' and not (linux and os.environ.get('GITHUB_ACTIONS')=='true'):
    raise RuntimeError('The GUI checks require isolated Linux CI')
base=Path(__file__).resolve().parent
dest=Path(os.environ['CHECKS_OUT']).resolve()
checks={
 'Linux WebView integration':'Load the embedded document in WebKitGTK and report a DOM calculation to a Rust command.',
 'Display information':'Verify the reported Xvfb monitor resolution is 1280×900.',
 'Dark theme':'Read the active GTK window theme and confirm the API returns a recognized light or dark variant.',
 'Clipboard access':'Write and read Unicode text through the Clipboard plugin on the virtual display.',
 'Global shortcuts':'Register a key combination, simulate it with xdotool, check the callback and remove the registration.',
 'Single instance':'Start the application again and check the first process receives the second launch argument.',
 'Page zoom':'Set 2× zoom and verify the document’s CSS viewport width halves.',
 'Native menus':'Attach an application menu, read back an updated item label and inspect the submenu and visibility.',
 'Window management':'Resize a GTK window and verify the reported inner width.',
 'Window state restore':'Persist the window size through the Window State plugin and verify the width on a fresh launch.'
}
rows={}
def record(name,scenario,result,version='2.13.1'):
    row=rows.setdefault(name,dict(id='tauri',track='native',name=name,version=version,scenario=scenario,expected='true',actual=[]))
    row['actual'].append(str(result).lower())

with tempfile.TemporaryDirectory() as d:
    stage=Path(d).resolve()
    src=stage/'project'
    cli=stage/'cli'
    shutil.copytree(base/'tauri-gtk',src)
    shutil.copytree(base/'tauri-bundle',cli)
    subprocess.run(['npm','ci','--prefix',str(cli),'--ignore-scripts','--no-audit','--no-fund'],check=True)
    target=Path(os.environ.get('CARGO_TARGET_DIR',stage/'target')).resolve()
    build=dict(os.environ,CARGO_TARGET_DIR=str(target),CARGO_PROFILE_DEV_DEBUG='0',CARGO_INCREMENTAL='0')
    subprocess.run(['cargo','build','-j3','--locked'],cwd=src,env=build,check=True)
    binary=target/'debug/index-tauri-gtk'
    bundle='deb' if linux else 'app'
    for i in (1,2):
        trial=stage/str(i)
        trial.mkdir()
        # Isolate bundle output, even when the compiled binary came from a shared cache.
        bundle_target=trial/'package'
        (bundle_target/'debug').mkdir(parents=True)
        shutil.copy2(binary,bundle_target/'debug'/binary.name)
        result=subprocess.run([cli/'node_modules/.bin/tauri','bundle','--ci','--debug','--bundles',bundle],
            cwd=src,env=dict(build,CARGO_TARGET_DIR=str(bundle_target),CARGO_NET_OFFLINE='true'))
        out=bundle_target/'debug/bundle'
        if not linux:
            app=out/'macos/Local Desktop Fixture.app/Contents'
            info=app/'Info.plist'
            config=plistlib.loads(info.read_bytes()) if info.exists() else {}
            prog=app/'MacOS'/config.get('CFBundleExecutable','missing')
            ok=result.returncode==0 and config.get('CFBundleIdentifier')=='org.example.local-desktop-fixture' and prog.is_file() and os.access(prog,os.X_OK)
            record('macOS application bundle','Use the CLI bundler on a debug fixture. Check the bundle identifier and executable specified in Info.plist. No launch or signing.',ok,'CLI 2.13.1')
            continue
        files=list((out/'deb').glob('*.deb'))
        ok=False
        if result.returncode==0 and len(files)==1:
            # Debian package names can be derived from productName instead of the Cargo target.
            import shlex
            unpacked=trial/'unpacked'
            subprocess.run(['dpkg-deb','--extract',files[0],unpacked],check=True)
            desktop=list((unpacked/'usr/share/applications').glob('*.desktop'))
            if len(desktop)==1:
                commands=[s[5:] for s in desktop[0].read_text().splitlines() if s.startswith('Exec=')]
                if commands:
                    exe=unpacked/'usr/bin'/Path(shlex.split(commands[0])[0]).name
                    ok=exe.is_file() and os.access(exe,os.X_OK) and exe.read_bytes()[:4]==b'\x7fELF'
                    print('Desktop launcher',commands[0],'packaged executable',exe.name,ok)
        record('Linux packaging','Create a Debian package with the CLI bundler and inspect its executable and desktop entry. No installation.',ok,'CLI 2.13.1')
        home=trial/'home'
        home.mkdir(mode=0o700)
        env=dict(os.environ,HOME=str(home),XDG_CONFIG_HOME=str(home/'config'),XDG_DATA_HOME=str(home/'data'),
                 XDG_CACHE_HOME=str(home/'cache'),XDG_RUNTIME_DIR=str(home),LIBGL_ALWAYS_SOFTWARE='1',
                 GDK_BACKEND='x11',WEBKIT_DISABLE_DMABUF_RENDERER='1')
        for k in ('DISPLAY','WAYLAND_DISPLAY','DBUS_SESSION_BUS_ADDRESS'):
            env.pop(k,None)
        shell='openbox --sm-disable & wm=$!; trap "kill $wm || true" EXIT; sleep 1; timeout 55 "$1" && sleep 1 && timeout 25 "$1" --restore'
        result=subprocess.run(['timeout','95','xvfb-run','-a','-s','-screen 0 1280x900x24','dbus-run-session','--','bash','-c',shell,'run',binary],
            env=env,cwd=trial)
        out=trial/'out.json'
        values=json.loads(out.read_text()) if out.exists() else {}
        restored=trial/'restored.txt'
        if 'Window state restore' in values:
            values['Window state restore']=values['Window state restore'] and restored.is_file() and restored.read_text()=='594' and result.returncode==0
        for name,detail in checks.items():
            record(name,'Tauri WebKitGTK on Xvfb. '+detail,values.get(name,f'missing, exit {result.returncode}'))
dest.write_text(json.dumps(list(rows.values()),indent=2)+'\n')
