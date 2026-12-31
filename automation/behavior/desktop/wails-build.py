"""Cross-package a small Wails app without ever opening or installing the outputs.
Tested on macOS ARM64, Go 1.27.5, Node 26.15.1, NSIS 3.13. Requires Xcode CLI tools.
"""
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile

if sys.platform!='darwin':
    raise RuntimeError('The macOS bundle build requires macOS')
rows={}
def record(name,scenario,passed):
    row=rows.setdefault(name,dict(id='wails',track='native',name=name,version='2.17.8',scenario=scenario,expected='true',actual=[]))
    row['actual'].append(str(passed).lower())

def run(args,**kw):
    p=subprocess.run(args,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,**kw)
    print(' '.join(map(str,args)),p.returncode,p.stdout[-650:],flush=True)
    return p

with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    sample=Path(__file__).with_name('wails-bind').resolve()
    env=dict(os.environ,GOTELEMETRY='off')
    env.pop('START_SAMPLE_WINDOW',None)
    go=json.loads(subprocess.check_output(['go','env','-json','GOCACHE','GOPATH','GOMODCACHE','GOVERSION'],env=env,text=True))
    if go.pop('GOVERSION')!='go1.27.5': raise RuntimeError('Go 1.27.5 required')
    env.update(go)
    env['GOBIN']=str(root)
    install=run(['go','install','-p','3','github.com/wailsapp/wails/v2/cmd/wails@v2.17.8'],env=env)
    install.check_returncode()
    shutil.copytree(sample,root/'modules')
    run(['go','mod','download','all'],cwd=root/'modules',env=env).check_returncode()
    env.update(GOPROXY='off', GOSUMDB='off')
    common=[root/'wails','build','-m','-nosyncgomod','-nocolour']
    for n in range(2):
        build=root/str(n)
        shutil.copytree(sample,build)
        dir=build/'frontend/dist'
        dir.mkdir()
        (dir/'index.html').touch()
        (build/'home').mkdir()
        env.update(HOME=str(build/'home'))
        tests=run(['go','test','-json','-mod=readonly','-count=1','-run','^(TestBindings_GenerateModels|TestPromises)$','github.com/wailsapp/wails/v2/internal/binding/binding_test'],cwd=build,env=env)
        tested=[json.loads(line).get('Test','') for line in tests.stdout.splitlines() if line.startswith('{') and json.loads(line).get('Action')=='pass']
        mac=run(common,cwd=build,env=env)
        out=build/'build/bin'
        app=out/'Inventory.app/Contents'
        exe=app/'MacOS/Inventory'
        assets=(dir/'index.html').read_bytes()
        record('Build CLI','Run wails build with a Node frontend command. Verify that the compiled executable embeds the generated HTML.',mac.returncode==0 and exe.is_file() and b'Inventory' in assets and assets in exe.read_bytes())
        js=build/'frontend/wailsjs/go'
        types=js/'main/Inventory.d.ts'
        models=js/'models.ts'
        record('TypeScript bindings','Inspect the generated TypeScript model and bound method signature, then check the upstream model and promise tests.',mac.returncode==0 and types.exists() and models.exists() and 'Read(arg1:number):Promise<main.Item>' in types.read_text() and 'label: string' in models.read_text() and tests.returncode==0 and 'TestPromises' in tested and 'TestBindings_GenerateModels' in tested)
        info=app/'Info.plist'
        p=plistlib.loads(info.read_bytes().strip(),fmt=plistlib.FMT_XML) if info.exists() else {}
        record('macOS application bundle','Build an app bundle, check the package type and executable in Info.plist, and verify the resulting binary is executable.',mac.returncode==0 and p.get('CFBundlePackageType')=='APPL' and p.get('CFBundleExecutable')==exe.name and os.access(exe,os.X_OK))
        windows=run(common+['-platform','windows/amd64','-nsis','-skipbindings','-webview2','error'],cwd=build,env=env)
        installer=out/'Inventory-amd64-installer.exe'
        binary=out/'Inventory.exe'
        record('Windows installer','Cross-compile a Windows AMD64 executable and create an NSIS installer on macOS. Inspect both headers and the installer marker. No installer executed.',windows.returncode==0 and binary.is_file() and binary.read_bytes().startswith(b'MZ') and installer.is_file() and installer.read_bytes().startswith(b'MZ') and b'NullsoftInst' in installer.read_bytes())
Path(os.environ['CHECKS_OUT']).write_text(json.dumps(list(rows.values()),indent=2)+'\n')
