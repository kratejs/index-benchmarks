"""Only run on disposable CI Windows desktops. No screenshots are stored or uploaded."""
from pathlib import Path
import json
import os
import shutil
import subprocess as sp
import sys
import time
import ctypes
import psutil
from PIL import ImageGrab

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from common import collect
BASE=Path.cwd()
VERSION='63d9ea1117201055b5e7b4374b80e627dddd43f1'
COLORS=['20b070','c46235','406ecd','7b42c2','d63470','20b070']


def run(*cmd,cwd=None,limit=1800,env=None):
    print('>', ' '.join(map(str,cmd))[:110],flush=True)
    sp.run(list(cmd),cwd=cwd,env=env,check=True,timeout=limit)


def write(path,text):
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text(text,encoding='utf-8')


def visible(color):
    screen=ImageGrab.grab().convert('RGB')
    red,green,blue=bytes.fromhex(color)
    # Sample one in sixteen pixels away from window chrome.
    image=screen.resize((screen.width//4,screen.height//4),0)
    return sum(n for n,(r,g,b) in image.getcolors(image.width*image.height)
               if abs(r-red)<7 and abs(g-green)<7 and abs(b-blue)<7)>1875


def launch(tool,cmd,color,trace=None):
    if visible(color):
        raise ValueError('Unexpected existing marker')
    env=dict(os.environ)
    if trace:
        env['KRATE_RENDERER_TRACE']='1'
    err=BASE/(tool+'.stderr')
    with err.open('wb') as stream:
        start=time.monotonic()
        proc=sp.Popen(cmd,cwd=Path(cmd[0]).parent,env=env,stderr=stream,stdin=sp.PIPE)
        try:
            while not visible(color):
                if proc.poll() is not None or time.monotonic()-start>35:
                    print(err.read_text(encoding='utf-8',errors='replace')[-1200:],flush=True)
                    raise RuntimeError((tool,'no marker',proc.poll()))
                time.sleep(.01)
            duration=(time.monotonic()-start)*1000
            time.sleep(2)
            if proc.poll() is not None or not visible(color):
                raise RuntimeError((tool,'unstable window'))
            if trace and trace not in err.read_text(encoding='utf-8',errors='replace'):
                raise RuntimeError((tool,'wrong renderer',trace))
            parent=psutil.Process(proc.pid)
            members=[parent]+parent.children(recursive=True)
            size=sum(x.memory_info().rss for x in members if x.is_running())
            print(tool,color,round(duration,1),round(size/1048576,1),flush=True)
            return dict(marker_ms=duration,working_set_mib=size/1048576),dict(
                stable=True,color=color,processes=len(members),renderer=trace)
        finally:
            if proc.poll() is None:
                sp.run(['taskkill','/pid',str(proc.pid),'/T','/F'],stdout=sp.DEVNULL,check=True)
                proc.wait(timeout=10)
            time.sleep(.6)
            if visible(color):
                raise ValueError('window still visible')


class App:
    def __init__(self,tool,version,source,template,root,command,launch_args,action,trace=None):
        self.tool=tool
        self.version=version
        self.source=source
        self.template=template
        self.root=root
        self.command=command
        self.launch_args=launch_args
        self.trace=trace
        self.action=action

    def sample(self,n):
        color=COLORS[n]
        write(self.source,self.template.replace('COLOR',color))
        start=time.monotonic()
        run(*self.command,cwd=self.root)
        elapsed=(time.monotonic()-start)*1000
        values,checks=launch(self.tool,self.launch_args,color,self.trace)
        return dict(rebuild_ms=elapsed,**values),checks


def krate():
    root=BASE/'krate'
    run('git','init','-q',root)
    run('git','fetch','--depth=1','https://github.com/kratejs/krate.git',VERSION,cwd=root)
    run('git','checkout','--detach','FETCH_HEAD',cwd=root)
    if sp.check_output(['git','rev-parse','HEAD'],text=True,cwd=root).strip()!=VERSION:
        raise ValueError('Krate pin mismatch')
    run('npm.cmd','install','--prefix',BASE/'tools','--ignore-scripts','--no-audit','--no-fund','pnpm@11.9.0')
    pnpm=BASE/'tools/node_modules/.bin/pnpm.cmd'
    run(pnpm,'install','--frozen-lockfile','--ignore-scripts',cwd=root)
    run(pnpm,'-r','--filter','@krate/core...','--filter','@krate/runtime...','--filter','@krate/app...','build',cwd=root)
    run('cargo','build','--locked','--release','-p','krate-cli','-p','krate-native-shell',cwd=root,limit=3600)
    dist=root/'target/release'
    shell=dist/'krate-shell-native.exe'
    cli=dist/'krate-rs.exe'
    template=root/'crates/krate-native-shell/tools/bench/app'
    apps=[]
    for name,renderer,backend in [('krate-native-cpu','native','cpu'),('krate-native-gpui','native','gpui'),('krate-webview','webview','system')]:
        app=BASE/name
        app.mkdir()
        shutil.copyfile(template/'package.json',app/'package.json')
        for pkg in ('app','core','runtime'):
            src=root/'packages'/pkg
            target=app/'node_modules/@krate'/pkg
            shutil.copytree(src/'dist',target/'dist')
            shutil.copyfile(src/'package.json',target/'package.json')
        config=(template/'krate.config.ts').read_text()
        write(app/'krate.config.ts',config.replace('1280','600').replace('800','400').replace('example.bench','example.'+backend))
        write(app/'src/pages/index.tsx',"""import './index.css';
export default function App(){return <main>Index window</main>}""")
        cmd=[cli,'native','build','.','--renderer',renderer]
        if renderer=='native':
            cmd+=['--window',backend]
        cmd+=['--shell',shell]
        apps.append(App(name,VERSION[:10],app/'src/pages/index.css',
                        'body { margin: 0; } main { width: 540px; height: 320px; background: #COLOR; }',
                        app,cmd,[shell,app/'dist-native/app'],'Krate native build with prebuilt release shell',
                        'renderer='+renderer+' window='+backend))
    return apps


def validate_applications(apps):
    rows=[]
    failed=[]
    for app in apps:
        try:
            for i in (0,1):
                values,checks=app.sample(i)
                rows.append(dict(tool=app.tool,color=checks['color'],stable=checks['stable']))
        except Exception as e:
            print('Error during',app.tool,repr(e),flush=True)
            failed.append(app.tool)
    path=Path(os.environ['OUT'])
    path.mkdir(exist_ok=True,parents=True)
    (path/'smoke.json').write_text(json.dumps(dict(checked=rows,failed=failed)))
    if failed:
        raise SystemExit('Missing visible windows '+repr(failed))


def main(key):
    if os.name!='nt' or os.environ.get('GITHUB_ACTIONS')!='true':
        raise RuntimeError('Requires dedicated hosted Windows CI')
    os.environ.update(CARGO_INCREMENTAL='0',CARGO_PROFILE_RELEASE_DEBUG='0',CARGO_PROFILE_RELEASE_LTO='false',
                      CARGO_PROFILE_RELEASE_CODEGEN_UNITS='16',DOTNET_CLI_TELEMETRY_OPTOUT='1')
    ctypes.windll.user32.SetProcessDPIAware()
    groups={'krate':krate}
    if key!='all':
        validate_applications(groups[key]())
        return
    apps={a.tool:a for prepare in groups.values() for a in prepare()}
    if len(apps)!=11:
        raise ValueError('Require the complete desktop roster')
    collect('desktop',{k:a.version for k,a in apps.items()},lambda k,n:apps[k].sample(n),
            dict(actions={k:a.action for k,a in apps.items()},colors=COLORS,settle=2,minimumPixels=30000))


if __name__=='__main__':
    main(sys.argv[1])
