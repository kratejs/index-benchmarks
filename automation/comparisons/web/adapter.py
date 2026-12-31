"""Create isolated production catalogue apps with the shared behavior package pins."""
from __future__ import annotations
from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
BEHAVIOR = Path(os.environ.get('BEHAVIOR_WEB', HERE.parents[1] / 'behavior' / 'web')).resolve()
sys.path.insert(0, str(BEHAVIOR))
try:
    from install import deps, install
    from pins import pins
finally:
    sys.path.pop(0)

EXTRA = {
    'react-router': 'vite@8.4.6 @react-router/dev@8.5.5 @react-router/node@8.5.5 typescript@6.0.3',
}
TOOLS = tuple(pins)

@dataclass
class Catalogue:
    root: Path
    build: list[str]
    env: dict[str,str]
    version: str
    entry: Path
    template: str
    static: str | None
    server: list[str]

    def edit(self, n):
        if not isinstance(n,int) or n<0:
            raise ValueError('Expected a nonnegative integer round')
        self.entry.write_text(self.template.replace('__ROUND__',str(n)),encoding='utf-8')

    def serve(self,port):
        if self.static:
            return [sys.executable,'-B','-m','http.server',str(port),'--bind','127.0.0.1',
                    '--directory',self.static]
        return [x.replace('__PORT__',str(port)) for x in self.server]

def environment(base,tool):
    # Keep framework state, package downloads and temporary files in the workspace.
    work=base/'.work'/tool
    home=work/'home'
    tmp=work/'tmp'
    for directory in (home,tmp): directory.mkdir(parents=True,exist_ok=True)
    return {**os.environ,'HOME':str(home),'USERPROFILE':str(home),'TMPDIR':str(tmp),
            'TMP':str(tmp),'TEMP':str(tmp),'XDG_CACHE_HOME':str(home/'.cache'),
            'XDG_CONFIG_HOME':str(home/'.config'),'DENO_DIR':str(work/'deno'),
            'npm_config_cache':str(base/'.work'/'npm-cache'),
            'npm_config_userconfig':str(home/'.npmrc'),
            'npm_config_prefix':str(home/'npm-prefix'),
            'npm_config_update_notifier':'false','NO_UPDATE_NOTIFIER':'1',
            'CI':'1','NEXT_TELEMETRY_DISABLED':'1','NUXT_TELEMETRY_DISABLED':'1',
            'GATSBY_TELEMETRY_DISABLED':'1','GATSBY_CPU_COUNT':'2',
            'ASTRO_TELEMETRY_DISABLED':'1','NG_CLI_ANALYTICS':'false',
            'FRESH_NO_UPDATE_CHECK':'true','DENO_NO_UPDATE_CHECK':'1','DO_NOT_TRACK':'1'}

def packages(root,tool,env):
    # The shared Fresh installer sets DENO_DIR explicitly to <root>/.deno.
    if tool=='fresh': env['DENO_DIR']=str(root/'.deno')
    spec=pins[tool]+' '+EXTRA.get(tool,'')
    with patch.dict(pins,{tool:spec}),patch.dict(os.environ,env):
        if not (root/'node_modules').is_dir():
            install(root,tool)
        for name,version in deps(tool).items():
            package=root/'node_modules'/name/'package.json'
            actual=json.loads(package.read_text())['version']
            if actual!=version: raise ValueError(f'{name}@{version} required, found {actual}')
    return '2.3.3' if tool=='fresh' else spec.split()[0].rsplit('@',1)[1]

def prepare(tool,base):
    if tool not in TOOLS: raise ValueError(tool)
    base=Path(base).resolve()
    root=base/tool
    root.mkdir(parents=True,exist_ok=True)
    env=environment(base,tool)
    version=packages(root,tool,env)
    sys.path.insert(0,str(HERE))
    try:
        from catalogue_apps import project
        contents,build,static,server=project(tool)
    finally:
        sys.path.pop(0)
    editable=[]
    for name,source in contents.items():
        dest=root/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        if '__ROUND__' in source: editable.append((dest,source))
        else: dest.write_text(source,encoding='utf-8')
    if len(editable)!=1: raise ValueError((tool,'expected one editable component'))
    app=Catalogue(root,build,env,version,*editable[0],static,server)
    app.edit(0)
    if tool=='fresh':
        env['BROWSERSLIST_ROOT_PATH']=str(root)
        env['BROWSERSLIST_CONFIG']=str(root/'.browserslistrc')
        subprocess.run(['node_modules/.bin/deno','cache','--node-modules-dir=auto',
                        'jsr:@fresh/core@2.3.3/runtime-client','jsr:@fresh/core@2.3.3/internal',
                        'jsr:@fresh/plugin-vite@1.1.2/client','vite.config.ts','main.ts','routes/index.tsx','islands/Catalogue.tsx'],
                       cwd=root,env=env,check=True,timeout=240)
        executables=sorted((root/'node_modules' / '.deno').glob('@esbuild+*/node_modules/@esbuild/*/bin/esbuild'))
        if not executables: raise RuntimeError('Vite needs a native esbuild executable')
        targets=','.join(str(p) for p in executables)
        app.build=[arg.replace('__BUILD_TOOLS__',targets) for arg in app.build]
    return app
