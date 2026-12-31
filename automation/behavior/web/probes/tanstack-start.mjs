import {check,write,read,build,files} from './fixture.mjs';
write('vite.config.js',`import {tanstackStart} from '@tanstack/react-start/plugin/vite';
import react from '@vitejs/plugin-react';export default {plugins:[tanstackStart(),react()]}`);
write('src/router.tsx',`import {createRouter} from '@tanstack/react-router';import {routeTree} from './routeTree.gen';
export const getRouter=()=>createRouter({routeTree});`);
write('src/routes/__root.tsx',`import {createRootRoute,Outlet,HeadContent,Scripts} from '@tanstack/react-router';
export const Route=createRootRoute({component:()=> <html><head><HeadContent/></head><body><main>Market layout<Outlet/></main><Scripts/></body></html>});`);
write('src/routes/index.tsx',`import {createFileRoute} from '@tanstack/react-router';export const Route=createFileRoute('/')({component:()=> <h1>Home</h1>});`);
write('src/routes/fruit.$sku.tsx',`import {createFileRoute} from '@tanstack/react-router';
import styles from '../item.module.css';
export const Route=createFileRoute('/fruit/$sku')({
 head:({params})=>({meta:[{title:'Stock '+params.sku}]}),
 validateSearch:(search)=>({count:Number(search.count)||1}),
 loader:({params})=>({product:'Orchard '+params.sku}),
 component:()=> <h1 className={styles.fruit}>{Route.useLoaderData().product+' x'+Route.useSearch().count}</h1>
});`);
write('src/item.module.css','.fruit{color:navy}');
write('src/routes/api.$sku.ts',`import {createFileRoute} from '@tanstack/react-router';
export const Route=createFileRoute('/api/$sku')({server:{handlers:{
 GET:({params})=>Response.json({id:params.sku},{status:202}),
 POST:async({request})=>{const body=request.headers.get('content-type').includes('json')?
 await request.json():Object.fromEntries(await request.formData());return Response.json({name:body.name})}
}}});`);
build('dist','vite','build');
const {default:app}=await import('./dist/server/server.js');
const get=(path,init={})=>app.fetch(new Request('http://localhost'+path,init));
const page=async path=> (await get(path,{headers:{accept:'text/html'}})).text();
const invalid=await get('/fruit/plum?count=wrong',{headers:{accept:'text/html'}});
const pear=await page('/fruit/pear?count=3'), plum=await page('/fruit/plum?count=1');
check('t','Route generation','Generate the dynamic product entry in routeTree.gen.',true,read('src/routeTree.gen.ts').includes('/fruit/$sku'));
check('t','Vite integration','Build TanStack Start through its Vite plugin and inspect the generated browser assets.',true,files('dist/client').some(x=>x.endsWith('.js')));
check('t','Server-side build','Invoke a generated server entry with a local request.',true,pear.includes('Orchard pear'));
check('ws','Server rendering','Read two independently rendered product pages from the production handler.',true,pear.includes('Orchard pear x3')&&plum.includes('Orchard plum x1'));
check('w','Nested routes','Read root layout content and a child route together.',true,pear.includes('Market layout')&&pear.includes('Orchard pear'));
check('w','File-based pages','Resolve both index.tsx and a dynamic product route.',true,(await page('/')).includes('<h1>Home</h1>')&&pear.includes('Orchard pear'));
check('w','Page data loading','Read a product name from useLoaderData.',true,pear.includes('Orchard pear'));
check('w','Query parameter validation','Parse a valid count and replace invalid input with a default.','307:/fruit/plum?count=1',invalid.status+':'+invalid.headers.get('location'));
check('w','Metadata generation','Read a dynamic title from the document head.',true,/<title[^>]*>Stock pear<\/title>/.test(pear));
const cls=pear.match(/<h1[^>]*class="([^"]+)"/)?.[1];
const css=files('dist/client').filter(x=>x.endsWith('.css')).map(x=>read('dist/client/'+x)).join('');
check('wt','CSS modules','Match the locally scoped class to its stylesheet.',true,Boolean(cls&&cls!=='fruit'&&css.includes('.'+cls)));
const r=await get('/api/kiwi');
const data=await r.json();
check('ws','Route parameters','Use file route parameters in a product page and an API endpoint.',true,pear.includes('Orchard pear')&&data.id==='kiwi');
check('s','Custom status codes','Return an explicit API response status.',202,r.status);
check('s','JSON response helper','Read the media type of a JSON endpoint.','application/json',r.headers.get('content-type').split(';')[0]);
const post=async (body,headers={})=>(await get('/api/kiwi',{method:'POST',body,headers:{origin:'http://localhost',...headers}})).json();
check('s','JSON request binding','Parse JSON inside a file route POST handler.', 'pear',(await post('{"name":"pear"}',{'content-type':'application/json'})).name);
const f=new FormData();f.set('name','plum');
check('s','Multipart form parsing','Parse a multipart text field in an API handler.','plum',(await post(f)).name);
