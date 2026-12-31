"""Drive tiny Krate apps using the unmodified upstream TypeScript driver on Xvfb.
Check window persistence separately with a test-only Go file in a temporary source tree.
Requires Go 1.27.5, Node 24, Rust, Xvfb, GTK/WebKitGTK, Openbox, dbus-x11.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

SHA='63d9ea1117201055b5e7b4374b80e627dddd43f1'
CPU='krate-native-cpu'
GPUI='krate-native-gpui'
WEB='krate-webview'
if sys.platform!='linux' or os.environ.get('RUNNER_ENVIRONMENT')!='github-hosted':
    raise RuntimeError('Hosted Ubuntu CI only')
out=Path(os.environ['CHECKS_OUT']).resolve()
base=Path(__file__).resolve().parent
rows=[]
def record(profile,name,scope,actual):
    rows.append(dict(id=profile,track='native',name=name,scenario=scope,version=SHA[:10],expected='assertions passed',actual=actual))
    out.write_text(json.dumps(rows,indent=2)+'\n')

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp).resolve()
    src=root/'source'
    src.mkdir()
    for args in (['init','-q'],['fetch','--depth=1','https://github.com/kratejs/krate.git',SHA],['checkout','-q','--detach','FETCH_HEAD']):
        subprocess.run(['git',*args],cwd=src,check=True)
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=src,text=True).strip()!=SHA:
        raise RuntimeError('Unexpected source revision')
    sdk=src/'packages/native'
    shutil.copy2(base/'krate-state.go',sdk/'sdk/window/local_state_test.go')
    build=dict(os.environ,GOTOOLCHAIN='go1.27.5',GOTELEMETRY='off',CARGO_PROFILE_DEV_DEBUG='0',CARGO_INCREMENTAL='0',CARGO_NET_RETRY='10')
    state=root/'state'
    subprocess.run(['go','test','-mod=readonly','-c','-o',state,'./sdk/window'],cwd=sdk,env=build,check=True)
    actual=[]
    for i in (1,2):
        home=root/f'state{i}'
        home.mkdir(mode=0o700)
        ok=True
        for phase in ('save','restore'):
            env=dict(os.environ,HOME=str(home),XDG_CONFIG_HOME=str(home/'.config'),ISOLATED_PROFILE=str(home),STATE_PHASE=phase,KRATE_APP_ID='dev.local.fixture')
            result=subprocess.run([state,'-test.v','-test.run','^TestLocalWindowState$'],env=env,cwd=home,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            print(result.stdout)
            ok=ok and result.returncode==0 and '--- PASS: TestLocalWindowState ' in result.stdout
        actual.append('assertions passed' if ok else 'failed')
    for profile in (CPU,GPUI,WEB):
        record(profile,'Window state restore','Shared Go SDK with a simulated window backend. Save three states and reload them in a fresh process. Verify normal size and position, maximize and fullscreen requests. No OS windows.',actual)
    subprocess.run(['go','run','-mod=readonly','github.com/evanw/esbuild/cmd/esbuild','../app/src/driver.ts','--platform=node','--format=esm','--outfile='+str(root/'driver.mjs')],cwd=sdk,env=build,check=True)
    shutil.copy2(base/'krate-driver.mjs',root/'test.mjs')
    subprocess.run(['cargo','build','-j3','--locked','-p','krate-native-shell','--target-dir',root/'target'],cwd=src,env=build,check=True)
    binary=root/'target/debug/krate-shell-native'
    for profile,renderer,trace in ((CPU,'native','renderer=native window=cpu'),(WEB,'webview','renderer=webview window=system')):
        trials=[]
        for i in (1,2):
            trial=root/(renderer+str(i))
            dist=trial/'project/dist'
            home=trial/'home'
            dist.mkdir(parents=True)
            home.mkdir(mode=0o700)
            (dist/'index.html').write_text('<!doctype html><title>Example</title><body><input id="entry"><button id="write">Write</button><p id="out"></p></body>')
            (dist.parent/'app.json').write_text(json.dumps(dict(appId='dev.local.fixture',renderer=renderer,permissions=['kv','shell:openExternal'])))
            fake=home/'xdg-open'
            fake.write_text('#!/bin/sh\nprintf "%s" "$1" > "$OPENED_URL"\n')
            fake.chmod(0o700)
            env=dict(os.environ,HOME=str(home),PATH=str(home)+os.pathsep+os.environ['PATH'],OPENED_URL=str(trial/'handoff'),
                KRATE_RENDERER_TRACE='1',KRATE_TEST_SHELL=str(binary),KRATE_TEST_APP=str(dist.parent),SELECTION=trace,
                LIBGL_ALWAYS_SOFTWARE='1',GDK_BACKEND='x11',WEBKIT_DISABLE_DMABUF_RENDERER='1')
            if shutil.which('xdg-open',path=env['PATH'])!=str(fake):
                raise RuntimeError('Isolated handler missing')
            for key in ('KRATE_NATIVE_WINDOW','KRATE_NATIVE_RENDERER','DISPLAY','WAYLAND_DISPLAY','DBUS_SESSION_BUS_ADDRESS'):
                env.pop(key,None)
            shell='openbox --sm-disable & wm=$!; trap "kill $wm || true" EXIT; sleep 1; timeout 110 node "$1"'
            result=subprocess.run(['timeout','135s','xvfb-run','-a','dbus-run-session','--','bash','-c',shell,'run',root/'test.mjs'],cwd=trial,env=env)
            receipt=trial/'trial.json'
            data=json.loads(receipt.read_text()) if receipt.exists() and result.returncode==0 else {}
            trials.append((data,result.returncode))
        for name,scope in (
            ('UI testing','Launch an existing app directory through the test driver, fill and click via DOM events, call the key-value SDK and verify the separate page.screenshot() driver method rejects. No CLI build or native input.'),
            ('Open external URLs','From a page with permission invoke krate/os.openExternal on HTTPS. Verify the URL reaches a local xdg-open recorder and a file URL is refused. No browser or network request.')):
            record(profile,name,'Krate on Xvfb. '+scope,[t.get(name,'missing, exit '+str(status)) for t,status in trials])
