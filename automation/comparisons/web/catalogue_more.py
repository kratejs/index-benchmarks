"""Production app entries that need an adapter or a second build stage."""
from pathlib import Path
import json
HERE=Path(__file__).resolve().parent
JS='node_modules/.bin/'

def extra(tool,react):
    files={}
    static=None
    server=[]
    build=[JS+'vite','build']
    if tool=='fresh':
        deno=JS+'deno'
        files['.browserslistrc']='defaults'
        files['tsconfig.json']=json.dumps({'compilerOptions':{'jsx':'react-jsx','jsxImportSource':'preact'}})
        files['deno.json']=json.dumps({
          'nodeModulesDir':'auto','workspace':[],
          'imports':{'fresh':'jsr:@fresh/core@2.3.3','@fresh/plugin-vite':'jsr:@fresh/plugin-vite@1.1.2',
                     'vite':'npm:vite@7.3.8','preact':'npm:preact@10.29.8','@preact/signals':'npm:@preact/signals@2.12.0'},
          'compilerOptions':{'jsx':'precompile','jsxImportSource':'preact',
               'jsxPrecompileSkipElements':['a','img','source','body','html','head','title','meta',
                       'script','link','style','base','noscript','template']}
        })
        files['vite.config.ts']="""import {defineConfig} from 'vite';
import {fresh} from '@fresh/plugin-vite';
export default defineConfig({server:{fs:{allow:['.']}},plugins:[fresh()]});"""
        files['main.ts']="""import {App,staticFiles} from 'fresh';
export const app=new App();app.use(staticFiles());app.fsRoutes();"""
        files['routes/_app.tsx']="""export default function Root({Component}){
 return <html lang="en"><head><title>Web catalogue</title>
 <meta name="viewport" content="width=device-width, initial-scale=1"/><style>{__CSS_STRING__}</style>
 </head><body><Component/></body></html>
}"""
        files['routes/index.tsx']="""import Catalogue from '../islands/Catalogue.tsx';
export default function Page(){return <main><h1>Web catalogue</h1><Catalogue/></main>}"""
        files['islands/Catalogue.tsx']="""import {useSignal} from '@preact/signals';
const products=__PRODUCTS__;
export default function Catalogue(){
 const query=useSignal('');
 const visible=products.filter(name=>name.toLowerCase().includes(query.value.toLowerCase()));
 return <div><input __INPUT__ onInput={e=>query.value=e.currentTarget.value}/>
 <ul id="results" data-round="__ROUND__">{visible.map(name=><li key={name}>{name}</li>)}</ul></div>
}"""
        build=[deno,'run','--cached-only','--allow-read=.,../.work/fresh','--allow-write=.,../.work/fresh','--allow-env',
            '--allow-sys=osRelease','--allow-ffi=.','--allow-run=__BUILD_TOOLS__',
            'npm:vite@7.3.8','build']
        server=[deno,'serve','--cached-only','--host=127.0.0.1','--port=__PORT__','--allow-read=.',
                 '--allow-env','--allow-net=127.0.0.1:__PORT__','_fresh/server.js']
    elif tool=='qwik-city':
        files['vite.config.ts']="""import {qwikVite} from '@builder.io/qwik/optimizer';
import {qwikCity} from '@builder.io/qwik-city/vite';
import {staticAdapter} from '@builder.io/qwik-city/adapters/static/vite';
export default ({isSsrBuild})=>({
 plugins:[qwikCity(),qwikVite(),isSsrBuild&&staticAdapter({origin:'https://example.org',maxWorkers:1})],
 build:isSsrBuild?{ssr:true,rollupOptions:{input:['src/entry.ssr.tsx','@qwik-city-plan']}}:{}
});"""
        files['tsconfig.json']=json.dumps({'compilerOptions':{'jsx':'react-jsx','jsxImportSource':'@builder.io/qwik',
                                                             'module':'ESNext','target':'ES2022'}})
        files['src/entry.ssr.tsx']="""import {renderToStream} from '@builder.io/qwik/server';
import Root from './root';export default opts=>renderToStream(<Root/>,opts);"""
        files['src/root.tsx']="""import {component$} from '@builder.io/qwik';
import {QwikCityProvider,RouterOutlet} from '@builder.io/qwik-city';
export default component$(()=><QwikCityProvider><head><title>Web catalogue</title>
<meta name="viewport" content="width=device-width, initial-scale=1"/><style>{__CSS_STRING__}</style>
</head><body><RouterOutlet/></body></QwikCityProvider>);"""
        files['src/routes/index.tsx']="""import {component$,useSignal} from '@builder.io/qwik';
const products=__PRODUCTS__;
export default component$(()=>{
 const query=useSignal('');
 const visible=products.filter(name=>name.toLowerCase().includes(query.value.toLowerCase()));
 return <main><h1>Web catalogue</h1>
   <input __INPUT__ onInput$={(_,el)=>query.value=el.value}/>
   <ul id="results" data-round="__ROUND__">{visible.map(name=><li key={name}>{name}</li>)}</ul>
 </main>
});"""
        build=['/bin/sh','-ec','node_modules/.bin/vite build && exec node_modules/.bin/vite build --ssr']
        static='dist'
    elif tool=='solidstart':
        files['vite.config.js']="""import {solidStart} from '@solidjs/start/config';
export default {plugins:[solidStart()]}"""
        files['src/app.jsx']="""import {Router} from '@solidjs/router';import {Suspense} from 'solid-js';
import {FileRoutes} from '@solidjs/start/router';
export default function App(){return <Router root={p=><Suspense>{p.children}</Suspense>}><FileRoutes/></Router>}"""
        files['src/entry-client.jsx']="""import {mount,StartClient} from '@solidjs/start/client';
mount(()=> <StartClient/>,document.getElementById('app'));"""
        files['src/entry-server.jsx']="""import {createHandler,StartServer} from '@solidjs/start/server';
export default createHandler(()=> <StartServer document={p=><html lang="en"><head><title>Web catalogue</title>
<meta name="viewport" content="width=device-width, initial-scale=1"/><style>{__CSS_STRING__}</style>
{p.assets}</head><body><div id="app">{p.children}</div>{p.scripts}</body></html>}/>);"""
        files['src/routes/index.jsx']="""import {createSignal,For} from 'solid-js';
const products=__PRODUCTS__;
export default function Catalogue(){
 const [query,setQuery]=createSignal('');
 const visible=()=>products.filter(name=>name.toLowerCase().includes(query().toLowerCase()));
 return <main><h1>Web catalogue</h1>
  <input __INPUT__ onInput={e=>setQuery(e.currentTarget.value)}/>
  <ul id="results" data-round="__ROUND__"><For each={visible()}>{name=><li>{name}</li>}</For></ul>
 </main>
}"""
        files['start.mjs']=(HERE/'fetch-host.mjs').read_text().replace('__APP__','./dist/server/entry-server.js')
        server=['node','start.mjs','__PORT__']
    elif tool=='tanstack-start':
        files['vite.config.js']="""import {tanstackStart} from '@tanstack/react-start/plugin/vite';
import react from '@vitejs/plugin-react';export default {plugins:[tanstackStart(),react()]}"""
        files['src/router.tsx']="""import {createRouter} from '@tanstack/react-router';import {routeTree} from './routeTree.gen';
export const getRouter=()=>createRouter({routeTree});"""
        files['src/routes/__root.tsx']="""import {createRootRoute,Outlet,HeadContent,Scripts} from '@tanstack/react-router';
export const Route=createRootRoute({component:()=> <html lang="en"><head><title>Web catalogue</title>
<meta name="viewport" content="width=device-width, initial-scale=1"/><HeadContent/>
</head><body><Outlet/><Scripts/></body></html>});"""
        files['src/Catalogue.tsx']=react
        files['src/routes/index.tsx']="""import {createFileRoute} from '@tanstack/react-router';
import Catalogue from '../Catalogue';export const Route=createFileRoute('/')({component:Catalogue});"""
        files['start.mjs']=(HERE/'fetch-host.mjs').read_text().replace('__APP__','./dist/server/server.js')
        server=['node','start.mjs','__PORT__']
    elif tool=='remix':
        from catalogue_remix import app
        return app()
    else:
        raise ValueError(tool)
    return files,build,static,server
