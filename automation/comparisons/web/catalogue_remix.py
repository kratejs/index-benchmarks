"""Capture Remix's production HTML and on-demand asset graph as static files."""
def app():
    return {
      'app/Catalogue.js':"""import {clientEntry,createElement as h,on} from 'remix/component';
const products=__PRODUCTS__;
export const Catalogue=clientEntry(import.meta.url,function Catalogue(handle){
  let query='';
  return ()=>{
    const visible=products.filter(name=>name.toLowerCase().includes(query.toLowerCase()));
    return h('main',null,h('h1',null,'Web catalogue'),
      h('input',{id:'query',type:'search',placeholder:'Search products','aria-label':'Search products',
        mix:on('input',e=>{query=e.currentTarget.value;handle.update()})}),
      h('ul',{id:'results','data-round':'__ROUND__'},visible.map(name=>h('li',{key:name},name))));
  };
});""",
      'app/start.js':"""import {run} from 'remix/component';
run({async loadModule(url,name){return (await import(url))[name]}});""",
      'publish.mjs':"""import {createAssetServer} from 'remix/assets';
import {createElement as h} from 'remix/component';
import {jsx} from 'remix/component/jsx-runtime';
import {renderToStream} from 'remix/component/server';
import {Catalogue} from './app/Catalogue.js';
import {mkdir,writeFile,rm} from 'node:fs/promises';
import {dirname,resolve} from 'node:path';

const assets=createAssetServer({basePath:'/ui',allowFiles:['app/**'],allowPackages:['remix'],
 watch:false,fingerprint:true,minify:true});
try {
  await rm('dist',{recursive:true,force:true});
  await mkdir('dist');
  const start=await assets.getScriptEntry('app/start.js');
  const view=await assets.getScriptEntry('app/Catalogue.js');
  const map=await assets.getImportMap(['app/start.js','app/Catalogue.js']);
  const html=renderToStream(h('html',{lang:'en'},
    h('head',null,h('title',null,'Web catalogue'),h('meta',{charset:'utf-8'}),
      h('meta',{name:'viewport',content:'width=device-width, initial-scale=1'}),
      jsx('style',{children:__CSS_STRING__}),
      jsx('script',{type:'importmap',children:JSON.stringify(map)})),
    h('body',null,h(Catalogue,null),jsx('script',{type:'module',src:start.href}))),
    {resolveClientEntry:()=>({href:view.href,exportName:'Catalogue'})});
  await writeFile('dist/index.html',await new Response(html).text());
  const scripts=new Set([start.href,view.href,...start.preloads,...view.preloads]);
  for(const href of scripts){
    const url=new URL(href,'http://localhost');
    const path=resolve('dist','.'+decodeURIComponent(url.pathname));
    if(!path.startsWith(resolve('dist')+'/'))throw Error(href);
    const response=await assets.fetch(new Request(url));
    if(!response?.ok)throw Error('Unable to build '+href);
    await mkdir(dirname(path),{recursive:true});
    await writeFile(path,new Uint8Array(await response.arrayBuffer()));
  }
} finally {await assets.close()}
"""
    }, ['node','publish.mjs'], 'dist', []
