"""Minimal real application fixtures. Keep these out of the six-app ranking."""
from pathlib import Path
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from playwright.sync_api import sync_playwright
from httpcheck import check
from record import save

tool=sys.argv[1]
os.environ.update(PORT='4173',HOST='127.0.0.1',ORIGIN='http://127.0.0.1:4173')
root=Path.cwd()/'fixture'
root.mkdir()
os.chdir(root)
os.environ['PATH']=str(root/'node_modules/.bin')+os.pathsep+os.environ['PATH']


def write(name,content):
    path=Path(name)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(content)


def run(*cmd):
    subprocess.run(cmd,check=True,timeout=360)


def install(*packages):
    run('npm','i','--legacy-peer-deps','--no-audit','--no-fund','--save-exact',*packages)


def static(folder):
    return ['python3','-m','http.server','4173','--bind','127.0.0.1','--directory',folder]


write('package.json','{"name":"indexprobe","private":true,"type":"module","version":"1.0.0"}')
react=['react@19.3.1','react-dom@19.3.1']
vite=['vite@8.4.6','@vitejs/plugin-react@6']
html='<!doctype html><html><head><title>Index</title></head><body><h1>Index article</h1></body></html>'
build=['vite','build']
out='dist'
serve=['node','serve.mjs']
server=True
mode=''
adapter="""import {createServer} from 'node:http';
import {readFileSync,existsSync,statSync} from 'node:fs';
import {extname} from 'node:path';
createServer(async(req,res)=>{
 try{
 const url=new URL(req.url,'http://127.0.0.1:4173');
 const path='./dist/client'+url.pathname;
 if(existsSync(path)&&statSync(path).isFile()){
 res.setHeader('content-type',extname(path)==='.js'?'text/javascript':'text/css');
 res.end(readFileSync(path));return;}
 const response=await app.fetch(new Request(url,{headers:{accept:'text/html'}}));
 res.writeHead(response.status,Object.fromEntries(response.headers));
 res.end(Buffer.from(await response.arrayBuffer()));
 }catch(e){console.error(e);res.writeHead(500);res.end()}
}).listen(4173,'127.0.0.1');
"""
if tool in ('remix','qwik-city'):
    version='3.5.0' if tool=='remix' else '1.20.5'
    install('esbuild@0.27.4',*(['remix@'+version] if tool=='remix' else
            ['@builder.io/qwik-city@'+version,'@builder.io/qwik@'+version,'vite@7']))
    mode='HTML route, esbuild entry bundle with external packages'
    if tool=='remix':
        write('app.mjs',"""import {route} from 'remix/routes';
import {createRouter} from 'remix/router';
const app=createRouter();
app.map(route({home:'/'}),{actions:{home(){return new Response('"""+html+"""',{headers:{'content-type':'text/html'}})}}});
"""+adapter)
    else:
        write('app.mjs',"""import {requestHandler} from '@builder.io/qwik-city/middleware/request-handler';
import {_serializeData,_deserializeData,_verifySerializable} from '@builder.io/qwik';
const page={onGet:ev=>ev.html(200,'"""+html+"""')};
const app={async fetch(request){
 const result=await requestHandler({mode:'server',url:new URL(request.url),request,platform:{},
 env:{get:k=>process.env[k]},getClientConn:()=>({}),
 getWritableStream(status,headers,cookie,resolve){
 const stream=new TransformStream();resolve(new Response(stream.readable,{status,headers}));return stream.writable;
 }},{qwikCityPlan:{routes:[['/',[async()=>page]]]}},{_serializeData,_deserializeData,_verifySerializable});
 if(!result)return new Response(null,{status:404});
 result.completion.then(e=>{if(e)console.error(e)});
 return result.response;
}};
"""+adapter)
    build=['esbuild','app.mjs','--bundle','--platform=node','--format=esm','--packages=external','--outfile=dist/main.mjs']
    serve=['node','dist/main.mjs']
elif tool=='fresh':
    version='2.3.3'
    mode='Fresh HTML route, Deno standalone executable'
    install('deno@2.9.10')
    write('main.ts',"""import {App} from 'jsr:@fresh/core@2.3.3';
const app=new App();
app.get('/',ctx=>ctx.html('"""+html+"""'));
await app.listen({hostname:'127.0.0.1',port:4173});""")
    build=['deno','compile','--node-modules-dir=auto','-A','--output','dist/app','main.ts']
    serve=['./dist/app']
elif tool=='angular':
    version='22.3.4'
    mode='Angular CLI production client application'
    server=False
    run('npx','--yes','@angular/cli@22.3.2','new','article','--defaults','--skip-git','--skip-tests',
        '--skip-install','--package-manager=npm','--routing=false','--style=css','--ssr=false')
    os.chdir('article')
    install('@angular/core@'+version)
    write('src/main.ts',"""import {bootstrapApplication} from '@angular/platform-browser';
import {Component} from '@angular/core';
@Component({selector:'app-root',template:'<h1>Index article</h1>'})
class App{} bootstrapApplication(App);""")
    build=['node_modules/.bin/ng','build']
    serve=static('dist/article/browser')
elif tool=='gatsby':
    version='5.16.3'
    mode='Gatsby static production page'
    server=False
    write('package.json','{"name":"indexprobe","private":true,"version":"1.0.0"}')
    install('gatsby@'+version,'react@18.3.1','react-dom@18.3.1','ajv@8.17.1')
    write('src/pages/index.js',"import React from 'react'; export default function Page(){return <h1>Index article</h1>}")
    build=['gatsby','build']
    out='public'
    serve=static(out)
elif tool=='solidstart':
    version='2.2.6'
    mode='SolidStart Vite server rendering'
    install('@solidjs/start@'+version,'solid-js@1.9.15','@solidjs/router','vite@8.4.6','h3@2.0.1-rc.26')
    write('vite.config.js',"import {solidStart} from '@solidjs/start/config'; export default {plugins:[solidStart()]}")
    write('src/app.jsx',"export default function App(){return <h1>Index article</h1>}")
    write('src/entry-client.jsx',"""import {mount,StartClient} from '@solidjs/start/client';
mount(()=> <StartClient/>, document.getElementById('app'));""")
    write('src/entry-server.jsx',"""import {createHandler,StartServer} from '@solidjs/start/server';
export default createHandler(()=> <StartServer document={p=><html><head>{p.assets}</head><body><div id="app">{p.children}</div>{p.scripts}</body></html>}/>);""")
    write('serve.mjs',"import app from './dist/server/entry-server.js';\n"+adapter)
elif tool=='tanstack-start':
    version='1.170.3'
    mode='TanStack Start Vite server rendering'
    install('@tanstack/react-start@'+version,'@tanstack/react-router',*react,*vite)
    write('vite.config.js',"""import {tanstackStart} from '@tanstack/react-start/plugin/vite';
import react from '@vitejs/plugin-react';
export default {plugins:[tanstackStart(),react()]};""")
    write('src/router.tsx',"""import {createRouter} from '@tanstack/react-router';
import {routeTree} from './routeTree.gen';export const getRouter=()=>createRouter({routeTree});""")
    write('src/routes/__root.tsx',"""import {createRootRoute,Outlet,HeadContent,Scripts} from '@tanstack/react-router';
export const Route=createRootRoute({component:()=> <html><head><HeadContent/></head><body><Outlet/><Scripts/></body></html>});""")
    write('src/routes/index.tsx',"""import {createFileRoute} from '@tanstack/react-router';
export const Route=createFileRoute('/')({component:()=> <h1>Index article</h1>});""")
    write('serve.mjs',"import app from './dist/server/server.js';\n"+adapter)
elif tool in ('vite-react','react-router'):
    router=tool=='react-router'
    version='8.5.5' if router else '8.4.6'
    mode='Vite client build'+(' with React Router browser routing' if router else '')
    server=False
    install(*vite,*react,*(['react-router@'+version] if router else []))
    write('index.html','<div id="root"></div><script type="module" src="/main.jsx"></script>')
    write('main.jsx',"""import React from 'react';import {createRoot} from 'react-dom/client';
const page=<h1>Index article</h1>;const root=createRoot(document.getElementById('root'));
"""+("""import {BrowserRouter,Routes,Route} from 'react-router';
root.render(<BrowserRouter><Routes><Route path="/" element={page}/></Routes></BrowserRouter>);""" if router else 'root.render(page);'))
    serve=static(out)
else:
    raise ValueError(tool)

scope='Linux x64. '+mode+'.'
builds=[]
for i in range(4):
    if tool=='gatsby' and Path('.cache').exists():
        shutil.rmtree('.cache')
    if Path(out).exists():
        shutil.rmtree(out)
    Path(out).mkdir()
    start=time.perf_counter()
    run(*build)
    elapsed=(time.perf_counter()-start)*1000
    files=[p for p in Path(out).rglob('*') if p.is_file()]
    if i:
        builds.append(dict(build_ms=elapsed,output_kib=sum(p.stat().st_size for p in files)/1024,files=len(files)))
print('Build output',list(Path('dist/server').glob('*.js'))[:10],flush=True)
proc=subprocess.Popen(serve,start_new_session=True)
url='http://127.0.0.1:4173/'
try:
    for i in range(40):
        if proc.poll() is not None:
            raise RuntimeError('server exited')
        try:
            with urllib.request.urlopen(url,timeout=5) as response:
                if response.status==200:
                    break
        except urllib.error.HTTPError as e:
            print(e.read()[:300])
            raise
        except OSError:
            time.sleep(.25)
    else:
        raise RuntimeError('no response')
    if server:
        check(tool,version,scope)
    if tool not in ('react-router','vite-react'):
        rows=[]
        with sync_playwright() as pw, pw.chromium.launch() as browser:
            for i in range(6):
                page=browser.new_page()
                page.on('pageerror',lambda error:print('Page error',str(error)[:200]))
                response=page.goto(url)
                if response.status!=200:
                    raise ValueError(response.status)
                page.locator('h1',has_text='Index article').first.wait_for(state='visible',timeout=8000)
                page.wait_for_function("performance.getEntriesByName('first-contentful-paint').length")
                row=page.evaluate("""()=>{let nav=performance.getEntriesByType('navigation')[0];return {
                ttfb_ms:nav.responseStart, fcp_ms:performance.getEntriesByName('first-contentful-paint')[0].startTime,
                dom_loaded_ms:nav.domContentLoadedEventEnd}}""")
                if i:
                    rows.append(row)
                page.close()
            save('web','article',tool,version,scope+' One heading in Chromium. Five fresh contexts after warmup. Heading must be visible. Independent runners and rendering modes, no index score.',rows,browser=browser.version)
    save('tooling','page-build',tool,version,scope+' Three builds after warmup. '+('Output and Gatsby cache cleared.' if tool=='gatsby' else 'Output cleared, caches retained.')+' Verified final page. Output sizes exclude external dependencies.',builds)
finally:
    if proc.poll() is None:
        os.killpg(proc.pid,signal.SIGTERM)
        proc.wait(timeout=10)
