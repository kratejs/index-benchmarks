"""Exercise a second set of production routes and browser features."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
from pins import pins
from install import install,deps

HERE=Path(__file__).resolve().parent
WORK=Path(os.environ.get('CHECKS_WORK','depth-fixtures')).resolve()
OUT=Path(os.environ.get('CHECKS_OUT','depth-results.json')).resolve()
GROUPS={
    'web-routing':['krate','next-js','nuxt','sveltekit'],
    'web-rendering':['angular','astro','qwik-city','fresh'],
    'web-modules':['remix','react-router','solidstart','tanstack-start','gatsby','vite-react'],
}
TYPES='typescript@6.0.3'
REACT_TYPES=TYPES+' @types/react@19.3.4 @types/react-dom@19.3.0'
EXTRA={
    'krate':TYPES,
    'next-js':REACT_TYPES+' @types/node@26.6.12',
    'sveltekit':TYPES,
    'angular':'@angular/ssr@22.3.2 @angular/platform-server@22.3.4 @angular/service-worker@22.3.4',
    'astro':'@astrojs/sitemap@3.7.0 @astrojs/rss@4.0.20 @astrojs/mdx@8.2.1 @astrojs/vue@7.1.7 vue@3.5.48 @astrojs/svelte@9.1.7 svelte@5.63.0 '+TYPES,
    'react-router':REACT_TYPES+' vite@8.4.6 @react-router/dev@8.5.5 @react-router/node@8.5.5 @remix-run/form-data-parser@1.1.3',
    'remix':TYPES,
    'qwik-city':'zod@4.6.7',
    'vite-react':'sass@1.97.3 vite-plugin-svgr@5.2.0 vite-plugin-pwa@2.0.0 @vitejs/plugin-legacy@8.2.7 terser@5.51.4 vite-plugin-checker@1.2.0 '+TYPES,
    'tanstack-start':REACT_TYPES,
    'solidstart':'@solidjs/meta@0.29.8',
    'gatsby':'gatsby-source-filesystem@5.16.1 gatsby-plugin-feed@5.16.1 gatsby-plugin-sass@6.16.1 sass@1.97.3 gatsby-plugin-manifest@5.17.0 gatsby-plugin-mdx@5.16.1 @mdx-js/react@3.2.0 @mdx-js/mdx@3.2.0 gatsby-plugin-offline@6.16.1',
}
for name in pins:
    pins[name]+=' '+EXTRA.get(name,'')
    if name not in ['vite-react','fresh']:pins[name]+=' playwright@1.66.1'

def prepare(tool):
    root=WORK/tool
    env={**os.environ,'CI':'1','NEXT_TELEMETRY_DISABLED':'1','NUXT_TELEMETRY_DISABLED':'1',
        'GATSBY_TELEMETRY_DISABLED':'1','ASTRO_TELEMETRY_DISABLED':'1','NG_CLI_ANALYTICS':'false',
        'DENO_NO_UPDATE_CHECK':'1','FRESH_NO_UPDATE_CHECK':'true','NO_UPDATE_NOTIFIER':'1'}
    if tool=='fresh':
        root.mkdir(parents=True,exist_ok=True)
        # The production Fresh adapter primes its isolated Deno and Vite cache.
        sys.path.insert(0,os.environ.get('FRESH_CATALOGUE',str(HERE.parents[1]/'comparisons'/'web')))
        import adapter
        app=adapter.prepare(tool,WORK)
        env.update(app.env)
        # setup-python's shared library path belongs to Python only. Deno
        # rejects inherited loader settings when spawning a scoped esbuild.
        env.pop('LD_LIBRARY_PATH',None)
        # This test runs Chromium as the original CI user. Deno's home is isolated.
        if sys.platform.startswith('linux'):
            env.setdefault('PLAYWRIGHT_BROWSERS_PATH',str(Path(os.getenv('XDG_CACHE_HOME',Path.home()/'.cache'))/'ms-playwright'))
        env.update(DEPTH_BUILD=json.dumps(app.build),DEPTH_SERVE=json.dumps(app.server))
        version=app.version
        runner=WORK/'.browser'
        if not (runner/'node_modules').is_dir():
            runner.mkdir(exist_ok=True)
            (runner/'package.json').write_text('{"name":"fresh-ui-check","private":true,"version":"1.0.0","dependencies":{"playwright":"1.66.1"}}')
            subprocess.run(['npm','install','--prefix',str(runner),'--no-fund','--no-audit'],cwd=runner,check=True)
        env['DEPTH_CHROMIUM']=(runner/'node_modules/playwright/index.mjs').as_uri()
    else:
        if not (root/'node_modules').exists():install(root,tool)
        packages=deps(tool)
        for name,version in packages.items():
            actual=json.loads((root/'node_modules'/name/'package.json').read_text())['version']
            if version!=actual:raise ValueError(f'{tool} requires {name}@{version}, installed {actual}')
        version=next(iter(packages.values()))
    for source in ['probes/check.mjs','probes/fixture.mjs','journeys/host.mjs','depth/support.mjs']:
        shutil.copyfile(HERE/source,root/Path(source).name)
    return root,env,version

def run(tool):
    root,env,version=prepare(tool)
    shutil.copyfile(HERE/'depth'/f'{tool}.mjs',root/'audit.mjs')
    observations={}
    for trial in [1,2]:
        print(tool,version,'trial',trial,file=sys.stderr,flush=True)
        proc=subprocess.run(['node','audit.mjs'],env=env,cwd=root,timeout=280,text=True,stdout=subprocess.PIPE)
        if proc.returncode:
            print(proc.stdout[-2500:],file=sys.stderr)
            proc.check_returncode()
        seen=set()
        for line in proc.stdout.splitlines():
            if not line.startswith('CHECK '):continue
            row=json.loads(line[6:])
            sample=row.pop('observed')
            key=(row['track'],row['name'])
            if key in seen:raise ValueError(f'Duplicate claim {tool} {key}')
            seen.add(key)
            if trial==1:observations[key]=dict(id=tool,version=version,**row,actual=[])
            entry=observations[key]
            if any(entry[k]!=v for k,v in row.items()):raise ValueError(f'Inconsistent trial {tool} {key}')
            entry['actual'].append(sample)
        if not seen or seen!=set(observations):raise ValueError(f'Incomplete trial {tool}')
    return list(observations.values())

def main(tools):
    rows=[]
    issues=[]
    for tool in tools:
        try:rows.extend(run(tool))
        except Exception as exc:
            print(f'{tool}: {exc}',file=sys.stderr)
            issues.append(tool)
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
    failures=[r for r in rows if r['actual']!=[r['expected']]*2]
    for r in failures:print(r,file=sys.stderr)
    print(len(rows),'checks,',len(failures),'mismatches,',len(issues),'incomplete fixtures')
    # Completed mismatches remain evidence. Missing observations invalidate the fixture.
    if issues:raise SystemExit(1)

if __name__=='__main__':
    main(GROUPS[sys.argv[1]])
