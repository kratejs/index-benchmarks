import {check,write,read,files,build,serve,browser,chunks} from './support.mjs';
write('vite.config.ts',`import {qwikVite} from '@builder.io/qwik/optimizer';
import {qwikCity} from '@builder.io/qwik-city/vite';
import {nodeServerAdapter} from '@builder.io/qwik-city/adapters/node-server/vite';
export default ({isSsrBuild})=>({
 plugins:[qwikCity(),qwikVite(),isSsrBuild&&nodeServerAdapter({ssg:null})],
 build:isSsrBuild?{ssr:true,rollupOptions:{input:['src/entry.node.ts','src/entry.ssr.tsx','@qwik-city-plan']}}:{}
});`);
write('tsconfig.json','{"compilerOptions":{"jsx":"react-jsx","jsxImportSource":"@builder.io/qwik","module":"ESNext","target":"ES2022"}}');
write('src/root.tsx',`import {component$} from '@builder.io/qwik';
import {QwikCityProvider,RouterOutlet,useDocumentHead} from '@builder.io/qwik-city';
const Title=component$(()=>{const head=useDocumentHead();return <title>{head.title}</title>});
export default component$(()=><QwikCityProvider><head><Title/></head><body><RouterOutlet/></body></QwikCityProvider>);`);
write('src/entry.ssr.tsx',`import {renderToStream} from '@builder.io/qwik/server';
import Root from './root';export default opts=>renderToStream(<Root/>,opts);`);
write('src/entry.node.ts',`import {createQwikCity} from '@builder.io/qwik-city/middleware/node';
import qwikCityPlan from '@qwik-city-plan';
import render from './entry.ssr';
export default createQwikCity({render,qwikCityPlan});`);
write('server.mjs',`import {createServer} from 'node:http';import app from './server/entry.node.js';
createServer((req,res)=>{
 const fail=error=>{if(error)console.error(error);if(!res.headersSent)res.writeHead(error?500:404);res.end()};
 app.staticFile(req,res,()=>app.router(req,res,()=>app.notFound(req,res,fail).catch(fail)).catch(fail)).catch(fail)
}).listen(Number(process.env.PORT),'127.0.0.1');`);
write('src/routes/index.tsx',`import {component$} from '@builder.io/qwik';import {Link} from '@builder.io/qwik-city';
export default component$(()=><Link href="/shop/pear/">Shop now</Link>);`);
write('src/routes/guide/index.mdx','# Seasonal stock\n\n<strong>Ripe pears</strong>');
write('src/routes/shop/layout.tsx',`import {component$,Slot} from '@builder.io/qwik';
export default component$(()=><section><p>Fruit shelf</p><Slot/></section>);`);
write('src/routes/shop/[sku]/fruit.module.css','.fruit{color:rgb(31,41,51)}');
write('src/routes/shop/[sku]/index.tsx',`import {component$,useSignal} from '@builder.io/qwik';
import {routeLoader$,routeAction$,zod$,Form,server$} from '@builder.io/qwik-city';
import styles from './fruit.module.css';
export const head={title:'Product stock'};
export const useProduct=routeLoader$(({params,query})=>({sku:params.sku,shop:query.get('shop')||'east'}));
export const useReserve=routeAction$(async({count})=>{await new Promise(resolve=>setTimeout(resolve,300));return {message:'Reserved '+count}},
 zod$(z=>({count:z.coerce.number().int().min(1)})));
const stock=server$(function(){return 'stock: '+this.env.get('ORCHARD_COUNT')});
export default component$(()=>{
 const item=useProduct();const reserve=useReserve();const message=useSignal('');
 return <main><h1 class={styles.fruit}>{item.value.sku}</h1><b>{item.value.shop}</b>
 <Form action={reserve}><input name="count"/><button>Reserve</button></Form>
 <output>{reserve.isRunning?'Pending':reserve.value?.failed?'Invalid':reserve.value?.message}</output>
 <button id="stock" onClick$={async()=>{message.value=await stock()}}>Check stock</button><aside>{message.value}</aside>
 </main>
});`);
write('src/routes/api/[sku]/index.ts',`export function onGet(ev){ev.cacheControl({public:true,maxAge:90});ev.json(200,{sku:ev.params.sku})}`);
build('dist','vite','build');
build('server','vite','build','--ssr');
process.env.ORCHARD_COUNT='14';
await serve(['server.mjs'],async(get,origin)=>{
 const api=await get('/api/pear/');
 check('ws','API routes','Fetch two product keys from a compiled Qwik City endpoint.', 'pear/plum',
  (await api.json()).sku+'/'+(await (await get('/api/plum/')).json()).sku);
 check('ws','Per-route caching','Set a cache duration on the API without applying it to the home page.',true,
  api.headers.get('cache-control')?.includes('max-age=90')&&!(await get('/')).headers.get('cache-control')?.includes('max-age=90'));
 const page=async shop=>(await (await get('/shop/pear/?shop='+shop)).text());
 const east=await page('east'),west=await page('west');
 check('s','Node request adapter','Issue requests through createQwikCity from the Node production adapter.',true,
  api.ok&&west.includes('west'));
 check('t','Server-side build','Render an application page with the compiled Qwik City server entry.',true,
  files('server').includes('entry.node.js')&&west.includes('Product stock'));
 check('ws','Server rendering','Render different shop names for the same product path.',true,
  east.includes('east')&&west.includes('west'));
 await browser(origin,async(open,log)=>{
  const guide=await open('/guide/',{javaScriptEnabled:false});
  check('wt','MDX pages','Render a Markdown heading and JSX element from a Qwik City index.mdx route.',
   'Seasonal stock/Ripe pears',await guide.locator('h1').innerText()+'/'+await guide.locator('strong').innerText());
  const noJS=await open('/shop/plum/?shop=west',{javaScriptEnabled:false});
  check('w','Route parameters','Read the bracketed SKU in a product page.', 'plum',await noJS.locator('h1').innerText());
  check('s','Page data loading','Read the shop value from the routeLoader$ result without client JavaScript.', 'west',await noJS.locator('b').innerText());
  check('w','Nested routes','Display a product inside the shared shelf layout.', 'Fruit shelf/plum',
   await noJS.locator('section p').innerText()+'/'+await noJS.locator('section h1').innerText());
  check('w','Metadata generation','Read the document title derived from the page head export.', 'Product stock',await noJS.title());
  check('wt','CSS modules','Check the scoped class and computed color on the product heading.',true,
   await noJS.locator('h1').evaluate(h=>h.className!=='fruit'&&getComputedStyle(h).color==='rgb(31, 41, 51)'));
  const submit=async(page,n)=>{
   await page.locator('input').fill(n);
   await Promise.all([page.waitForNavigation(),page.getByText('Reserve',{exact:true}).click()]);
   return page.locator('output').innerText();
  };
  const good=await submit(noJS,'3'),invalid=await submit(noJS,'0');
  check('w','Progressive enhancement','Submit a native Qwik City form with JavaScript disabled.', 'Reserved 3',good);
  check('ws','Server-side form submission','Observe the native POST and server-rendered action result.',true,
   good==='Reserved 3'&&log.some(r=>r.method==='POST'&&r.status===200));
  check('ws','Schema validation','Compare a valid quantity with a zero quantity rejected by zod$.', 'Reserved 3/Invalid',good+'/'+invalid);
  const page=await open('/');await page.evaluate(()=>window.market=43);
  await page.locator('a').click();await page.locator('h1').waitFor();
  check('w','Client routing','Click a Link and preserve the JavaScript document.', '43:pear',await page.evaluate(()=>window.market+':'+document.querySelector('h1').textContent));
  await page.locator('input').fill('7');await page.getByText('Reserve',{exact:true}).click();
  await page.getByText('Pending').waitFor();
  await page.getByText('Reserved 7').waitFor();
  check('w','Loading states','Observe pending feedback until the action completes.', 'Reserved 7',await page.locator('output').innerText());
  check('w','Form handling','Update the connected action result with a submitted quantity.', 'Reserved 7',await page.locator('output').innerText());
  check('s','Server actions','Submit two quantities with native and enhanced forms to the same routeAction$.',
   'Reserved 3/Reserved 7',good+'/'+await page.locator('output').innerText());
  await page.locator('#stock').click();await page.getByText('stock: 14').waitFor();
  check('ws','Server functions','Read a server-only runtime stock value from a browser-triggered server$ call.', 'stock: 14',await page.locator('aside').innerText());
 });
});
