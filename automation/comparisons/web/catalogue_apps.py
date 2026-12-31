"""A single deterministic catalogue, compiled into each tool's own app format."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ITEMS = json.dumps([f'Product {n:03d}' for n in range(100)], separators=(',',':'))
CSS = """*{box-sizing:border-box}
body{margin:0;color:#132334;background:#fff;font:16px/1.5 system-ui,sans-serif}
main{max-width:680px;margin:0 auto;padding:32px 20px}
h1{margin:0 0 16px;font-size:28px;line-height:36px;font-weight:700}
#query{display:block;width:100%;height:40px;padding:7px 12px;font:inherit;color:inherit;background:#fff;border:1px solid #8995a2;border-radius:4px}
#results{padding:0;margin:16px 0 0;list-style:none}
#results li{display:block;height:36px;padding:5px 0 6px;border-bottom:1px solid #e2e7eb}""".replace('\n','')
HEAD = '<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Web catalogue</title>'
INPUT = 'id="query" type="search" aria-label="Search products" placeholder="Search products"'
JS = 'node_modules/.bin/'
REACT = """import React,{useState} from 'react';
const products=__PRODUCTS__;
export default function Catalogue(){
  const [query,setQuery]=useState('');
  const visible=products.filter(name=>name.toLowerCase().includes(query.toLowerCase()));
  return <main><style>{__CSS_STRING__}</style><h1>Web catalogue</h1>
    <input __INPUT__ value={query} onChange={e=>setQuery(e.currentTarget.value)}/>
    <ul id="results" data-round="__ROUND__">{visible.map(name=><li key={name}>{name}</li>)}</ul>
  </main>;
}
"""

def project(tool):
    files={}
    server=[]
    static='dist'
    build=[JS+'vite','build']
    if tool=='krate':
        files['krate.config.ts']="export default {site:{url:'https://example.org'}}"
        files['src/pages/index.tsx']="""import {createSignal} from '@krate/runtime';
const products=__PRODUCTS__;
export default function Catalogue(){
  const [query,setQuery]=createSignal('');
  return <main><style>{__CSS_STRING__}</style><h1>Web catalogue</h1>
    <input __INPUT__ onInput={e=>setQuery(e.currentTarget.value)}/>
    <ul id="results" data-round="__ROUND__">
      {products.filter(name=>name.toLowerCase().includes(query().toLowerCase())).map(name=><li key={name}>{name}</li>)}
    </ul>
  </main>;
}
"""
        build=[JS+'krate','build']
    elif tool=='next-js':
        files['next.config.mjs']="export default {output:'export',trailingSlash:true}"
        files['app/layout.jsx']="""export const metadata={title:'Web catalogue'};
export default function Root({children}){return <html lang="en"><body>{children}</body></html>}"""
        files['app/page.jsx']="'use client';\n"+REACT
        build=[JS+'next','build']
        static='out'
    elif tool=='astro':
        files['src/pages/index.astro']="""---
const products=__PRODUCTS__;
---
<!doctype html><html lang="en"><head>__HEAD__<style is:global>__CSS__</style></head>
<body><main><h1>Web catalogue</h1>
<input __INPUT__/>
<ul id="results" data-round="__ROUND__">{products.map(name=><li>{name}</li>)}</ul>
</main>
<script>
 const field=document.querySelector<HTMLInputElement>('#query')!;
 const list=document.querySelector<HTMLUListElement>('#results')!;
 const rows=Array.from(list.children);
 field.addEventListener('input',()=>{
   const search=field.value.toLowerCase();
   list.replaceChildren(...rows.filter(row=>row.textContent!.toLowerCase().includes(search)));
 });
</script>
</body></html>"""
        build=[JS+'astro','build']
    elif tool=='nuxt':
        files['nuxt.config.ts']="""export default defineNuxtConfig({compatibilityDate:'2026-12-01',telemetry:false,
 devtools:{enabled:false},app:{head:{title:'Web catalogue'}}})"""
        files['app/app.vue']="""<script setup>
const products=__PRODUCTS__;
const query=ref('');
const visible=computed(()=>products.filter(name=>name.toLowerCase().includes(query.value.toLowerCase())));
</script>
<template><main><h1>Web catalogue</h1>
<input __INPUT__ v-model="query"/>
<ul id="results" data-round="__ROUND__"><li v-for="name in visible" :key="name">{{ name }}</li></ul>
</main></template>
<style>__CSS__</style>"""
        build=[JS+'nuxt','generate']
        static='.output/public'
    elif tool=='sveltekit':
        files['vite.config.js']="""import {sveltekit} from '@sveltejs/kit/vite';
import adapter from '@sveltejs/adapter-static';
export default {plugins:[sveltekit({adapter:adapter()})]};"""
        files['src/app.html']='<!doctype html><html lang="en"><head>__HEAD__<style>__CSS__</style>%sveltekit.head%</head><body><div>%sveltekit.body%</div></body></html>'
        files['src/routes/+page.js']='export const prerender=true;'
        files['src/routes/+page.svelte']="""<script>
  const products=__PRODUCTS__;
  let query=$state('');
  let visible=$derived(products.filter(name=>name.toLowerCase().includes(query.toLowerCase())));
</script>
<main><h1>Web catalogue</h1>
<input __INPUT__ bind:value={query}/>
<ul id="results" data-round="__ROUND__">{#each visible as name (name)}<li>{name}</li>{/each}</ul>
</main>"""
        static='build'
    elif tool=='vite-react':
        files['vite.config.mjs']="import react from '@vitejs/plugin-react';export default {plugins:[react()]}"
        files['index.html']='<!doctype html><html lang="en"><head>__HEAD__</head><body><div id="root"></div><script type="module" src="/src/main.jsx"></script></body></html>'
        files['src/main.jsx']="""import React from 'react';import {createRoot} from 'react-dom/client';
import Catalogue from './Catalogue';createRoot(document.getElementById('root')).render(<Catalogue/>);"""
        files['src/Catalogue.jsx']=REACT
    elif tool=='gatsby':
        files['gatsby-config.js']="module.exports={};"
        files['src/pages/index.jsx']=REACT+"\nexport const Head=()=> <title>Web catalogue</title>;"
        build=[JS+'gatsby','build']
        static='public'
    elif tool=='angular':
        files['angular.json']=json.dumps({'version':1,'cli':{'analytics':False},'projects':{'catalogue':{
            'projectType':'application','root':'','sourceRoot':'src','architect':{'build':{
                'builder':'@angular/build:application','options':{'browser':'src/main.ts','index':'src/index.html',
                'tsConfig':'tsconfig.json','outputPath':'dist','optimization':{'scripts':True,'styles':True,'fonts':False}}
            }}}}})
        files['tsconfig.json']=json.dumps({'compilerOptions':{'target':'es2022','module':'preserve',
            'moduleResolution':'bundler','experimentalDecorators':True,'skipLibCheck':True,
            'lib':['es2022','dom']},'files':['src/main.ts']})
        files['src/index.html']='<!doctype html><html lang="en"><head>__HEAD__<base href="/"><style>__CSS__</style></head><body><catalogue-app></catalogue-app></body></html>'
        files['src/main.ts']="""import {Component,signal,computed} from '@angular/core';
import {bootstrapApplication} from '@angular/platform-browser';
const products=__PRODUCTS__;
@Component({selector:'catalogue-app',template:`
 <main><h1>Web catalogue</h1>
 <input __INPUT__ #field (input)="query.set(field.value)"/>
 <ul id="results" data-round="__ROUND__">@for(name of visible(); track name){<li>{{ name }}</li>}</ul>
 </main>`})
class Catalogue {
  query=signal('');
  visible=computed(()=>products.filter(name=>name.toLowerCase().includes(this.query().toLowerCase())));
}
bootstrapApplication(Catalogue);"""
        build=[JS+'ng','build','catalogue']
        static='dist/browser'
    elif tool=='react-router':
        files['vite.config.ts']="""import {reactRouter} from '@react-router/dev/vite';
export default {plugins:[reactRouter()]};"""
        files['react-router.config.ts']="export default {ssr:false,prerender:['/']}"
        files['app/routes.ts']="import {index} from '@react-router/dev/routes';export default [index('catalogue.jsx')];"
        files['app/root.jsx']="""import {Outlet,Links,Scripts} from 'react-router';
export default function Root(){return <html lang="en"><head><title>Web catalogue</title>
<meta name="viewport" content="width=device-width, initial-scale=1"/><Links/></head>
<body><Outlet/><Scripts/></body></html>}"""
        files['app/entry.server.jsx']="""import {ServerRouter} from 'react-router';import {renderToReadableStream} from 'react-dom/server';
export default async function render(req,status,headers,context){
 const html=await renderToReadableStream(<ServerRouter context={context} url={req.url}/>);
 headers.set('Content-Type','text/html');
 return new Response(html,{status,headers});
}"""
        files['app/catalogue.jsx']=REACT
        build=[JS+'react-router','build']
        static='build/client'
    else:
        from catalogue_more import extra
        files,build,static,server=extra(tool,REACT)
    files={p:source.replace('__PRODUCTS__',ITEMS).replace('__CSS_STRING__',json.dumps(CSS))
           .replace('__CSS__',CSS).replace('__INPUT__',INPUT).replace('__HEAD__',HEAD)
           for p,source in files.items()}
    return files,build,static,server
