"""One dynamic GET endpoint for each framework's production router."""
import json
BIN='node_modules/.bin/'
# Match automation/server/fixture.mjs, including Number's conversion semantics.
RECORD="""function record(key) {
  const id=Number(key);
  return Number.isInteger(id)&&id>=0&&id<1000
    ? [200,{id,label:'Record '+id,group:id%7}]
    : [400,{error:'Invalid record'}];
}
"""
ENDPOINT=RECORD+"""function respond(key) {
  const [status,data]=record(key);
  return Response.json(data,{status,headers:{'cache-control':'no-store, no-transform'}});
}
"""
PORT="""const port=Number(process.argv[2]);
if(!Number.isInteger(port)||port<1||port>65535) throw Error('Missing loopback port');
const host='127.0.0.1';
"""
BIND=PORT+"""Object.assign(process.env,{PORT:String(port),HOST:host,HOSTNAME:host,
 NITRO_PORT:String(port),NITRO_HOST:host,ORIGIN:'http://'+host+':'+port});
"""
HOST="""import {createServer} from 'node:http';
"""
FETCH_HOST=HOST+PORT+"""
import app from '__ENTRY__';
createServer(async (req,res)=>{
  try {
    const url=new URL(req.url,'http://'+host+':'+port);
    const input=new Request(url,{method:req.method,headers:req.headers});
    const reply=await app.fetch(input);
    const bytes=Buffer.from(await reply.arrayBuffer());
    res.writeHead(reply.status,Object.fromEntries(reply.headers));
    res.end(bytes);
  } catch(error) {
    console.error(error);
    if(!res.headersSent)res.writeHead(500);
    res.end();
  }
}).listen(port,host);
"""

def application(tool):
    files={}
    builds=[]
    command=['node','server.mjs','__PORT__']
    entry=None
    if tool=='krate':
        files['krate.config.ts']="""export default {
 site:{url:'https://example.org'},
 rewrites:[{source:'/records/:key',destination:'/api/records/:key'}]
};"""
        files['src/pages/index.tsx']='export default function Root(){return <main>Records</main>}'
        files['src/api/records/[key].ts']=ENDPOINT+"""
export function GET(request,context){return respond(context.params.key)}
"""
        builds=[[BIN+'krate','deploy','--target','node']]
        entry='./dist/.krate/server/server.mjs'
    elif tool=='next-js':
        files['next.config.mjs']='export default {compress:false,generateEtags:false,poweredByHeader:false};'
        files['app/layout.jsx']='export default function Root({children}){return <html><body>{children}</body></html>}'
        files['app/records/[key]/route.js']=ENDPOINT+"""
export const dynamic='force-dynamic';
export async function GET(request,{params}){return respond((await params).key)}
"""
        builds=[[BIN+'next','build']]
        command=['node','node_modules/next/dist/bin/next','start','-H','127.0.0.1','-p','__PORT__']
    elif tool=='astro':
        files['astro.config.mjs']="""import {defineConfig} from 'astro/config';
import node from '@astrojs/node';
export default defineConfig({output:'server',adapter:node({mode:'standalone'})});"""
        files['src/pages/records/[key].js']=ENDPOINT+"""
export const prerender=false;
export function GET({params}){return respond(params.key)}
"""
        builds=[[BIN+'astro','build']]
        entry='./dist/server/entry.mjs'
    elif tool=='sveltekit':
        files['vite.config.js']="""import {sveltekit} from '@sveltejs/kit/vite';
import adapter from '@sveltejs/adapter-node';
export default {plugins:[sveltekit({adapter:adapter({precompress:false})})]};"""
        files['src/app.html']='<!doctype html><html><head>%sveltekit.head%</head><body><div>%sveltekit.body%</div></body></html>'
        files['src/routes/records/[key]/+server.js']=ENDPOINT+"""
export const prerender=false;
export function GET({params}){return respond(params.key)}
"""
        builds=[[BIN+'vite','build']]
        entry='./build/index.js'
    elif tool=='nuxt':
        files['nuxt.config.ts']="""export default defineNuxtConfig({
 compatibilityDate:'2026-12-01',telemetry:false,devtools:{enabled:false},
 nitro:{preset:'node-server',compressPublicAssets:false}
});"""
        files['app/app.vue']='<template><main>Records</main></template>'
        files['server/routes/records/[key].get.ts']=ENDPOINT+"""
import {defineHandler,getRouterParam} from 'nuxt/server';
export default defineHandler(event=>respond(getRouterParam(event,'key')));
"""
        builds=[[BIN+'nuxt','build']]
        entry='./.output/server/index.mjs'
    elif tool=='remix':
        files['server.mjs']=HOST+PORT+ENDPOINT+"""
import {createRouter} from 'remix/router';
import {createRequestListener} from 'remix/node-fetch-server';
const router=createRouter();
router.get('/records/:key',ctx=>respond(ctx.params.key));
// Remix treats a raw dot as a path delimiter. Accept single dotted keys too.
router.get('/records/*key',ctx=>{
 const key=ctx.params.key;
 return key&&!key.includes('/')?respond(key):new Response(null,{status:404});
});
createServer(createRequestListener(request=>router.fetch(request))).listen(port,host);
"""
    elif tool=='react-router':
        files['vite.config.ts']="""import {reactRouter} from '@react-router/dev/vite';
export default {plugins:[reactRouter()]};"""
        files['app/routes.ts']="""import {route} from '@react-router/dev/routes';
export default [route('records/:key','record.js')];"""
        files['app/root.jsx']="""import {Outlet} from 'react-router';
export default function Root(){return <html><body><Outlet/></body></html>}"""
        files['app/entry.server.jsx']="""import {ServerRouter} from 'react-router';
import {renderToReadableStream} from 'react-dom/server';
export default async function render(request,status,headers,context) {
 const body=await renderToReadableStream(<ServerRouter context={context} url={request.url}/>);
 headers.set('content-type','text/html');
 return new Response(body,{status,headers});
}"""
        files['app/record.js']=ENDPOINT+"""
export function loader({params}){return respond(params.key)}
"""
        files['server.mjs']=HOST+PORT+"""
import {createRequestListener} from '@react-router/node';
import * as build from './build/server/index.js';
createServer(createRequestListener({build,mode:'production'})).listen(port,host);
"""
        builds=[[BIN+'react-router','build']]
    elif tool=='solidstart':
        files['vite.config.js']="""import {solidStart} from '@solidjs/start/config';
export default {plugins:[solidStart()]};"""
        files['src/app.jsx']="""import {Router} from '@solidjs/router';
import {Suspense} from 'solid-js';
import {FileRoutes} from '@solidjs/start/router';
export default function App(){return <Router root={p=><Suspense>{p.children}</Suspense>}><FileRoutes/></Router>}"""
        files['src/entry-client.jsx']="""import {mount,StartClient} from '@solidjs/start/client';
mount(()=> <StartClient/>,document.getElementById('app'));"""
        files['src/entry-server.jsx']="""import {createHandler,StartServer} from '@solidjs/start/server';
export default createHandler(()=> <StartServer document={p=><html><head>{p.assets}</head>
<body><div id="app">{p.children}</div>{p.scripts}</body></html>}/>);"""
        files['src/routes/index.jsx']='export default function Home(){return <main>Records</main>}'
        files['src/routes/records/[key].js']=ENDPOINT+"""
export function GET(event){return respond(event.params.key)}
"""
        files['server.mjs']=FETCH_HOST.replace('__ENTRY__','./dist/server/entry-server.js')
        builds=[[BIN+'vite','build']]
    elif tool=='tanstack-start':
        files['vite.config.js']="""import {tanstackStart} from '@tanstack/react-start/plugin/vite';
import react from '@vitejs/plugin-react';
export default {plugins:[tanstackStart(),react()]};"""
        files['src/router.tsx']="""import {createRouter} from '@tanstack/react-router';
import {routeTree} from './routeTree.gen';export const getRouter=()=>createRouter({routeTree});"""
        files['src/routes/__root.tsx']="""import {createRootRoute,Outlet} from '@tanstack/react-router';
export const Route=createRootRoute({component:()=> <html><body><Outlet/></body></html>});"""
        files['src/routes/index.tsx']="""import {createFileRoute} from '@tanstack/react-router';
export const Route=createFileRoute('/')({component:()=> <main>Records</main>});"""
        files['src/routes/records.$key.ts']=ENDPOINT+"""
import {createFileRoute} from '@tanstack/react-router';
export const Route=createFileRoute('/records/$key')({
 server:{handlers:{GET:({params})=>respond(params.key)}}
});"""
        files['server.mjs']=FETCH_HOST.replace('__ENTRY__','./dist/server/server.js')
        builds=[[BIN+'vite','build']]
    elif tool=='fresh':
        return fresh()
    elif tool=='qwik-city':
        return qwik()
    else: raise ValueError(tool)
    if entry: files['server.mjs']=BIND+"\nawait import('"+entry+"');\n"
    return files,builds,command

def qwik():
    files={
      'vite.config.ts':"""import {qwikVite} from '@builder.io/qwik/optimizer';
import {qwikCity} from '@builder.io/qwik-city/vite';
import {nodeServerAdapter} from '@builder.io/qwik-city/adapters/node-server/vite';
export default ({isSsrBuild})=>({
 plugins:[qwikCity(),qwikVite(),isSsrBuild&&nodeServerAdapter({ssg:null})],
 build:isSsrBuild?{ssr:true,rollupOptions:{input:['src/entry.node.ts','src/entry.ssr.tsx','@qwik-city-plan']}}:{}
});""",
      'tsconfig.json':json.dumps({'compilerOptions':{'jsx':'react-jsx','jsxImportSource':'@builder.io/qwik',
                                                      'module':'ESNext','target':'ES2022'}}),
      'src/root.tsx':"""import {component$} from '@builder.io/qwik';
import {QwikCityProvider,RouterOutlet} from '@builder.io/qwik-city';
export default component$(()=><QwikCityProvider><head/><body><RouterOutlet/></body></QwikCityProvider>);""",
      'src/entry.ssr.tsx':"""import {renderToStream} from '@builder.io/qwik/server';
import Root from './root';export default opts=>renderToStream(<Root/>,opts);""",
      'src/entry.node.ts':"""import {createQwikCity} from '@builder.io/qwik-city/middleware/node';
import qwikCityPlan from '@qwik-city-plan';
import render from './entry.ssr';
export default createQwikCity({render,qwikCityPlan});""",
      'src/routes/records/[key]/index.ts':RECORD+"""
export function onGet(ev) {
  const [status,data]=record(ev.params.key);
  ev.headers.set('cache-control','no-store, no-transform');
  ev.json(status,data);
}""",
      'server.mjs':HOST+BIND+"""
const {default:app}=await import('./server/entry.node.js');
createServer((req,res)=>{
  const fail=error=>{
    if(error)console.error(error);
    if(!res.headersSent)res.writeHead(error?500:404);
    res.end();
  };
  app.router(req,res,fail).catch(fail);
}).listen(port,host);"""
    }
    return files,[[BIN+'vite','build'],[BIN+'vite','build','--ssr']],['node','server.mjs','__PORT__']

def fresh():
    files={
       'deno.json':json.dumps({'nodeModulesDir':'auto','workspace':[],
        'imports':{'fresh':'jsr:@fresh/core@2.3.3','@fresh/plugin-vite':'jsr:@fresh/plugin-vite@1.1.2',
                    'vite':'npm:vite@7.3.8','preact':'npm:preact@10.29.8','@preact/signals':'npm:@preact/signals@2.12.0'},
        'compilerOptions':{'jsx':'precompile','jsxImportSource':'preact'}}),
       '.browserslistrc':'defaults',
       'tsconfig.json':json.dumps({'compilerOptions':{'jsx':'react-jsx','jsxImportSource':'preact'}}),
       'vite.config.ts':"""import {defineConfig} from 'vite';import {fresh} from '@fresh/plugin-vite';
export default defineConfig({server:{fs:{allow:['.']}},plugins:[fresh()]});""",
       'main.ts':"""import {App} from 'fresh';
export const app=new App();
app.fsRoutes();""",
       'routes/records/[key].ts':ENDPOINT+"""
export const handler={GET(ctx){return respond(ctx.params.key)}};"""
    }
    builds=[['__DENO__','run','--cached-only','--allow-read=.,../.work/fresh',
             '--allow-write=.,../.work/fresh','--allow-env','--allow-sys=osRelease','--allow-ffi=.',
             '--allow-run=__ESBUILD__','npm:vite@7.3.8','build']]
    command=['__DENO__','serve','--cached-only','--host=127.0.0.1','--port=__PORT__',
             '--allow-read=.','--allow-env','--allow-net=127.0.0.1:__PORT__','_fresh/server.js']
    return files,builds,command
