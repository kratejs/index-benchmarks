import {check,write,read,files,build,port} from './fixture.mjs';
import {chromium} from 'playwright';
import {preview} from 'vite';
write('vite.config.mjs',`import {fileURLToPath} from 'node:url';
import react from '@vitejs/plugin-react';
export default {
  base:'/shop/',
  resolve:{alias:{'@market':fileURLToPath(new URL('./src',import.meta.url))}},
  plugins:[react(),{name:'market-name',transformIndexHtml:html=>html.replace('MARKET_TITLE','Orchard kiosk')}],
  build:{outDir:'store',sourcemap:true,assetsInlineLimit:0}
}`);
write('.env.production','VITE_REGION=west\n');
write('index.html','<!doctype html><html><head><title>MARKET_TITLE</title></head><body><div id="root"></div><script type="module" src="/src/main.tsx"></script></body></html>');
write('src/menu.json','{"label":"Cherry"}');
write('src/item.module.css','.fruit {color:rgb(11, 52, 71);}');
write('src/mark.svg','<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12"><circle cx="6" cy="6" r="5" fill="red"/></svg>');
write('src/note.ts','export const note: string="order received";');
write('src/main.tsx',`import React,{useState} from 'react';
import {createRoot} from 'react-dom/client';
import menu from '@market/menu.json';
import css from './item.module.css';
import mark from './mark.svg';
function Fruit({label}:{label:string}){
  const [n,setN]=useState(1);
  const [note,setNote]=useState('');
  return <main><img src={mark} alt="fruit"/><h1 className={css.fruit}>{label}</h1>
    <button onClick={()=>setN(n+1)}>{n}</button>
    <button onClick={async()=>setNote((await import('./note')).note)}>Buy</button>
    <p>{note}</p><b>{import.meta.env.VITE_REGION}</b></main>;
}
createRoot(document.getElementById('root')!).render(<Fruit label={menu.label}/>);`);
write('src/server.jsx',`import React from 'react';import {renderToString,renderToReadableStream} from 'react-dom/server';
export const render=name=>renderToString(<h1>{name}</h1>);
export const stream=name=>renderToReadableStream(<h1>{name}</h1>);`);
build('store','vite','build');
const index=read('store/index.html');
const items=files('store');
const main=items.find(p=>/^assets\/index-.*\.js$/.test(p));
const css=items.filter(p=>p.endsWith('.css')).map(p=>read('store/'+p)).join('');
check('t','Build CLI','Run vite build and locate its generated browser entry.',true,Boolean(main&&index.includes(main)));
check('t','Custom output directory','Inspect the index in the configured store folder.',true,items.includes('index.html'));
check('t','Source maps','Find the original TSX entry in the generated source map.',true,JSON.parse(read('store/'+main+'.map')).sources.some(x=>x.endsWith('src/main.tsx')));
check('t','Production bundling','Read a bundled entry containing the imported data.',true,read('store/'+main).includes('Cherry'));
check('t','Public path configuration','Check asset URLs for the configured base path.',true,index.includes('/shop/'+main));
check('t','Asset fingerprints','Find a hashed image filename in the built assets.',true,items.some(x=>/^assets\/mark-[\w-]+\.svg$/.test(x)));
check('t','TypeScript compilation','Verify the typed function was transformed for the browser.',true,!read('store/'+main).includes('label:string')&&read('store/'+main).includes('Cherry'));
const server=await preview({preview:{host:'127.0.0.1',port:await port(),strictPort:true}});
try {
  const browser=await chromium.launch({args:['--disable-background-networking']});
  try {
    const page=await browser.newPage();
    const origin=new URL(server.resolvedUrls.local[0]).origin;
    await page.route('**/*',route=>new URL(route.request().url()).origin===origin?route.continue():route.abort());
    page.setDefaultTimeout(5000);
    const modules=new Set();
    page.on('response',r=>{if(/\.js$/.test(r.url())&&r.ok())modules.add(new URL(r.url()).pathname)});
    await page.goto(origin+'/shop/');
    const title=await page.locator('h1').innerText();
    check('t','Plugin API','Read the title inserted by a transformIndexHtml hook.', 'Orchard kiosk',await page.title());
    check('wt','Path aliases','Read a JSON file imported via a configured alias.', 'Cherry',title);
    check('t','Data files','Render a field imported from JSON on the page.', 'Cherry',title);
    check('w','Function components','Pass a product label prop to a React function component.', 'Cherry',title);
    check('t','JSX transforms','Render the compiled TSX tree in Chromium.',2,await page.locator('main button').count());
    check('t','Environment variables','Read the VITE_REGION value from the production env file.','west',await page.locator('b').innerText());
    const className=await page.locator('h1').getAttribute('class');
    check('wt','CSS modules','Match the scoped heading class to an emitted CSS rule.',true,className!=='fruit'&&css.includes('.'+className));
    check('t','CSS compilation','Read the computed colour from the CSS bundle.', 'rgb(11, 52, 71)',await page.locator('h1').evaluate(e=>getComputedStyle(e).color));
    check('t','Asset pipeline','Verify that the imported SVG loads and decodes.',12,await page.locator('img').evaluate(async e=>{await e.decode();return e.naturalWidth}));
    const counter=page.locator('button').first();await counter.click();await counter.click();
    check('w','State management','Increment component state twice through click handlers.', '3',await counter.innerText());
    const before=modules.size;
    await page.getByText('Buy',{exact:true}).click();
    await page.getByText('order received',{exact:true}).waitFor();
    check('t','Dynamic imports','Load the order message through an async import on button click.', 'order received',await page.locator('p').innerText());
    check('wt','Code splitting','Check for an additional JavaScript response only after clicking Buy.',true,modules.size>before&&[...modules].some(p=>p.includes('/note-')));
  } finally {await browser.close();}
} finally {await server.close();}
build('server','vite','build','--ssr','src/server.jsx','--outDir','server');
const ssr=await import('./server/server.js');
check('t','Server-side build','Execute the generated Vite SSR entry in Node.', '<h1>Pear</h1>',ssr.render('Pear'));
check('w','Server rendering','Render an escaped argument with React DOM server.', '<h1>A &amp; B</h1>',ssr.render('A & B'));
check('w','Streaming HTML','Read the full stream returned by React DOM server.', '<h1>Fig</h1>',await new Response(await ssr.stream('Fig')).text());
