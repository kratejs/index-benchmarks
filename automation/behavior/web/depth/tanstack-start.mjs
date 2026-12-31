import {check,write,read,build,files,browser,hosted,types,chunks} from './support.mjs';
const config=opts=>`import {tanstackStart} from '@tanstack/react-start/plugin/vite';import react from '@vitejs/plugin-react';
export default {resolve:{tsconfigPaths:true},plugins:[tanstackStart(${JSON.stringify(opts)}),react()]}`;
write('vite.config.js',config({}));
write('tsconfig.json',JSON.stringify({compilerOptions:{target:'es2022',strict:true,module:'esnext',moduleResolution:'bundler',skipLibCheck:true,
 jsx:'react-jsx',paths:{'@stock/*':['./src/stock/*']}},include:['src','destination.ts']}));
write('src/env.d.ts','/// <reference types="vite/client" />');
write('src/router.tsx',`import {createRouter} from '@tanstack/react-router';import {routeTree} from './routeTree.gen';
export const getRouter=()=>createRouter({routeTree,scrollRestoration:true,defaultPendingMs:0,defaultPendingMinMs:50});
declare module '@tanstack/react-router'{interface Register {router:ReturnType<typeof getRouter>}}`);
write('src/routes/__root.tsx',`import {createRootRoute,Outlet,HeadContent,Scripts} from '@tanstack/react-router';
export const Route=createRootRoute({component:()=> <html><head><HeadContent/></head><body><Outlet/><Scripts/></body></html>});`);
write('src/routes/index.tsx',`import {createFileRoute,Link,linkOptions} from '@tanstack/react-router';
const options=linkOptions({to:'/item/$sku',params:{sku:'pear'}});
export const Route=createFileRoute('/')({component:()=> <main><h1>Orchard</h1><div style={{height:1800}}/>
 <Link {...options}>View pear</Link><Link to="/closed">Unavailable</Link><Link to="/browse">Shop</Link></main>});`);
write('src/stock/fruit.ts',"export const label='Market price';");
write('src/routes/fruit.css','h1{color:rgb(24,46,58)}');
write('src/routes/item.$sku.tsx',`import {createFileRoute} from '@tanstack/react-router';
import {label} from '@stock/fruit';import './fruit.css';
export const Route=createFileRoute('/item/$sku')({
 staleTime:60000,loader:async({params})=>{await new Promise(r=>setTimeout(r,400));return params.sku},
 pendingComponent:()=> <i>Checking shelf</i>,component:()=> <main><h1>{label} {Route.useLoaderData()}</h1></main>});`);
write('src/routes/browse.tsx',`import {createFileRoute} from '@tanstack/react-router';
export const Route=createFileRoute('/browse')({ssr:false,component:()=> <h1>Browser shelf</h1>});`);
write('src/routes/closed.tsx',`import {createFileRoute} from '@tanstack/react-router';
export const Route=createFileRoute('/closed')({loader:()=>{throw new Error('Item expired')},
 errorComponent:()=> <h1>Product unavailable</h1>,component:()=> <p>Order here</p>});`);
write('src/routes/old.tsx',`import {createFileRoute,redirect} from '@tanstack/react-router';
import {createServerFn} from '@tanstack/react-start';
const move=createServerFn().handler(()=>{throw redirect({to:'/'})});
export const Route=createFileRoute('/old')({loader:()=>move(),component:()=> <p>Old product</p>});`);
write('src/routes/stream.tsx',`import {createFileRoute,Await} from '@tanstack/react-router';import {Suspense} from 'react';
export const Route=createFileRoute('/stream')({loader:()=>({price:new Promise<string>(resolve=>setTimeout(()=>resolve('Three pounds'),350))}),
 component:()=> <main><h1>Market product</h1><Suspense fallback={<p>Waiting</p>}><Await promise={Route.useLoaderData().price}>{price=><b>{price}</b>}</Await></Suspense></main>});`);
build('dist','vite','build');
check('t','Build CLI','Run the configured Vite build and locate the generated Start server.',true,files('dist/server').includes('server.js'));
const dest=key=>"import {linkOptions} from '@tanstack/react-router';linkOptions({to:'/item/$sku',params:{"+key+":'pear'}});";
check('w','Typed links','Use generated route types to accept a product link and reject the wrong parameter name.',true,types('destination.ts',dest('sku'),dest('other')));
const {default:app}=await import('./dist/server/server.js');
await hosted({dir:'dist/client',handler:r=>app.fetch(r,{ssr:{streaming:{render:true}}})},async origin=>{
 const get=path=>fetch(origin+path,{headers:{accept:'text/html'},redirect:'manual'});
 const full=await (await get('/item/plum')).text(),spa=await (await get('/browse')).text();
 const moved=await get('/old');
 check('ws','Server-side redirects','Render a route that calls a redirecting server function and inspect the HTTP redirect.',true,
 moved.status>=300&&moved.status<400&&new URL(moved.headers.get('location'),origin).pathname==='/');
 check('ws','Streaming HTML','Enable render streaming and read a product heading before its deferred price arrives.',true,
 await chunks(await get('/stream'),'Market product','Three pounds'));
 await browser(origin,async(open,log)=>{
  const client=await open('/browse');
  check('ws','Selective rendering','Compare a product rendered in HTML with a browser-only route from the same build.',true,
   full.includes('Market price')&&!spa.includes('Browser shelf')&&await client.locator('h1').innerText()==='Browser shelf');
  const page=await open('/');
  const link=page.getByText('View pear');
  await link.scrollIntoViewIfNeeded();const bottom=await page.evaluate(()=>scrollY);
  await link.click();await page.getByText('Checking shelf').waitFor();await page.getByText('Market price pear').waitFor();
  check('w','Loading states','Observe the product pending component before the loader returns.', 'Market price pear',await page.locator('h1').innerText());
  check('t','Path aliases','Read a product label imported through Vite resolve.tsconfigPaths.',true,
   full.includes('Market price')&&(await page.locator('h1').innerText()).includes('Market price'));
  check('wt','Route stylesheets','Check a product stylesheet in server HTML and its computed browser color.',true,
   full.includes('stylesheet')&&await page.locator('h1').evaluate(h=>getComputedStyle(h).color==='rgb(24, 46, 58)'));
  check('t','Production bundling','Load a split production page bundle from the Start client build.',true,
   log.some(x=>x.status===200&&x.path.endsWith('.js')&&files('dist/client').includes(x.path.slice(1))));
  await page.goBack();await page.waitForFunction(()=>scrollY>0);
  check('w','Scroll restoration','Restore the home page scroll position after visiting a product.',true,bottom>0&&await page.evaluate(()=>scrollY)===bottom);
  await page.getByText('Unavailable').click();await page.getByText('Product unavailable').waitFor();
  check('w','Error boundaries','Activate a route whose loader fails and render its route-specific error component.', 'Product unavailable',await page.locator('h1').innerText());
 });
});
write('vite.config.js',config({prerender:{enabled:true,crawlLinks:true,autoStaticPathsDiscovery:false,failOnError:true},
 pages:[{path:'/'}],sitemap:{enabled:true,host:'https://example.org'}}));
write('src/routes/index.tsx',`import {createFileRoute,Link} from '@tanstack/react-router';
export const Route=createFileRoute('/')({component:()=> <main><h1>Orchard</h1><Link to="/item/$sku" params={{sku:'pear'}}>View pear</Link></main>});`);
build('dist','vite','build');
check('wt','Static HTML export','Prerender the home page and linked product into HTML files.',true,
 read('dist/client/index.html').includes('Orchard')&&read('dist/client/item/pear/index.html').includes('Market price'));
check('wt','Sitemap generation','Find the linked product path in the generated sitemap XML.',true,
 read('dist/client/sitemap.xml').includes('https://example.org/item/pear'));
