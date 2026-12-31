"""Build the eleven production JSON handlers with the reviewed behavior packages."""
from __future__ import annotations
from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
BEHAVIOR=Path(os.environ.get('BEHAVIOR_WEB', HERE.parents[1]/'behavior'/'web')).resolve()
sys.path.insert(0,str(BEHAVIOR))
try:
    from pins import pins
    from install import install,deps
finally:
    sys.path.pop(0)

TOOLS=('krate','next-js','astro','nuxt','sveltekit','remix','react-router','solidstart',
       'qwik-city','tanstack-start','fresh')
EXTRA={'react-router':'vite@8.4.6 @react-router/dev@8.5.5 @react-router/node@8.5.5 typescript@6.0.3'}

@dataclass
class Server:
    root: Path
    env: dict[str,str]
    version: str
    command: list[str]

    def serve(self,port):
        if not isinstance(port,int) or not 0<port<65536: raise ValueError(port)
        return [arg.replace('__PORT__',str(port)) for arg in self.command]

def setup(tool,base):
    if tool not in TOOLS: raise ValueError(tool)
    base=Path(base).resolve()
    root=base/tool
    home=base/'.work'/tool/'home'
    tmp=home/'tmp'
    for directory in (root,home,tmp): directory.mkdir(parents=True,exist_ok=True)
    env={**os.environ,'HOME':str(home),'USERPROFILE':str(home),'TMPDIR':str(tmp),
         'TMP':str(tmp),'TEMP':str(tmp),'XDG_CACHE_HOME':str(home/'.cache'),
         'XDG_CONFIG_HOME':str(home/'.config'),'DENO_DIR':str(root/'.deno'),
         'npm_config_cache':str(base/'.work'/'npm-cache'),
         'npm_config_userconfig':str(home/'.npmrc'),'npm_config_prefix':str(home/'npm-prefix'),
         'npm_config_update_notifier':'false','NO_UPDATE_NOTIFIER':'1',
         'CI':'1','NEXT_TELEMETRY_DISABLED':'1','NUXT_TELEMETRY_DISABLED':'1',
         'ASTRO_TELEMETRY_DISABLED':'1','FRESH_NO_UPDATE_CHECK':'true',
         'DENO_NO_UPDATE_CHECK':'1','DO_NOT_TRACK':'1'}
    env.pop('NODE_ENV',None)
    spec=pins[tool]+' '+EXTRA.get(tool,'')
    with patch.dict(pins,{tool:spec}),patch.dict(os.environ,env,clear=True):
        if not (root/'node_modules').is_dir(): install(root,tool)
        for name,version in deps(tool).items():
            package=root/'node_modules'/name/'package.json'
            actual=json.loads(package.read_text())['version']
            if actual!=version: raise ValueError(f'{name}@{version} required, found {actual}')
    version='2.3.3' if tool=='fresh' else spec.split()[0].rsplit('@',1)[1]
    env['NODE_ENV']='production'
    return root,env,version

def prepare(tool,base):
    root,env,version=setup(tool,base)
    sys.path.insert(0,str(HERE))
    try:
        from records_apps import application
        files,builds,command=application(tool)
    finally:
        sys.path.pop(0)
    for name,body in files.items():
        path=root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(body,encoding='utf-8')
    if tool=='fresh':
        fresh_setup(root,env,builds,command)
    for cmd in builds:
        subprocess.run(cmd,cwd=root,env=env,check=True,timeout=360)
    return Server(root,env,version,command)

def fresh_setup(root,env,builds,command):
    env['BROWSERSLIST_ROOT_PATH']=str(root)
    env['BROWSERSLIST_CONFIG']=str(root/'.browserslistrc')
    subprocess.run(['node_modules/.bin/deno','cache','--node-modules-dir=auto',
                    'jsr:@fresh/core@2.3.3/runtime-client','jsr:@fresh/core@2.3.3/internal',
                    'jsr:@fresh/plugin-vite@1.1.2/client','vite.config.ts','main.ts','routes/records/[key].ts'],
                    cwd=root,env=env,check=True,timeout=240)
    tools=sorted((root/'node_modules'/'.deno').glob('@esbuild+*/node_modules/@esbuild/*/bin/esbuild'))
    deno=[root/'node_modules'/'deno'/'deno',*(root/'node_modules'/'@deno').glob('*/deno')]
    native=next((p for p in deno if p.is_file() and os.access(p,os.X_OK)),None)
    if not tools or not native: raise RuntimeError('Fresh requires native Deno and esbuild executables')
    targets=','.join(str(p) for p in tools)
    builds[0]=[arg.replace('__DENO__',str(native)).replace('__ESBUILD__',targets) for arg in builds[0]]
    command[0]=str(native)
