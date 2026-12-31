import {write,check,read,files,build,serve,browser,chunks,types,cli} from './support.mjs';
import {brotliDecompressSync,gunzipSync} from 'node:zlib';
import {readFileSync,unlinkSync} from 'node:fs';
const adapter=name=>`import {sveltekit} from '@sveltejs/kit/vite';
import adapter from '@sveltejs/adapter-${name}';
export default {plugins:[sveltekit({paths:{base:'/market'},alias:{'$produce':'./src/produce.js'},
 adapter:adapter(${name==='node'?'{}':"{pages:'site',assets:'site',precompress:true}"})})]};`;
write('src/app.html','<!doctype html><html><head>%sveltekit.head%</head><body><div>%sveltekit.body%</div></body></html>');
write('src/produce.js',"export const title='Orchard basket';");
write('src/service-worker.js',"self.addEventListener('install',()=>self.skipWaiting());");
write('src/routes/+page.svelte',`<script>
import {resolve} from '$app/paths';
import {beforeNavigate} from '$app/navigation';import {title} from '$produce';
let edited=$state(false);let notice=$state('');
beforeNavigate(ev=>{if(edited){ev.cancel();notice='Draft retained'}})
</script>
<h1>{title}</h1><button onclick={()=>edited=!edited}>Edit</button><a href={resolve('/fruit/[sku]',{sku:'pear'})}>Open</a><p>{notice}</p>`);
write('src/routes/fruit/[sku]/+page.svelte',`<script>let {data}=$props();import {REGION} from '$app/env/public';</script>
<h1>{data.sku}</h1><b>{REGION}</b><i>{data.bay}</i>
{#await data.arrival}<em>Checking arrival</em>{:then result}<strong>{result}</strong>{/await}`);
write('src/routes/fruit/[sku]/+page.server.js',`import {error} from '@sveltejs/kit';
import {BAY} from '$app/env/private';
export function load({params}){
 if(params.sku==='missing')error(404,'Out of season');
 return {sku:params.sku,bay:BAY==='private-bay'?'matched':'unknown',
 arrival:new Promise(resolve=>setTimeout(()=>resolve('Scheduled at noon'),400))};
}`);
write('src/env.js',`import {defineEnvVars} from '@sveltejs/kit/env';
export const variables=defineEnvVars({REGION:{public:true},BAY:{}})`);
write('src/routes/fruit/[sku]/+error.svelte',`<script>import {page} from '$app/state';</script><h2>Missing: {page.error.message}</h2>`);
write('src/routes/fruit/[sku]/+server.js',`import {json} from '@sveltejs/kit';export function GET({params}){return json({sku:params.sku})}`);
write('src/routes/sitemap.xml/+server.js',`export const prerender=true;export function GET(){
return new Response('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://example.org/market/fruit/pear</loc></url></urlset>',{headers:{'content-type':'application/xml'}})}`);
process.env.REGION='East';process.env.BAY='private-bay';
write('src/routes/+layout.js','export const prerender=false;');
write('vite.config.js',adapter('node'));
build('build','vite','build');
const sync=cli('svelte-kit',['sync']);
if(sync.code!==0)throw Error(sync.text);
write('tsconfig.route.json',JSON.stringify({extends:'./node_modules/$app/tsconfig.json',
 compilerOptions:{strict:true},include:['link-case.ts']}));
const route=key=>"import {resolve} from '$app/paths';resolve('/fruit/[sku]',{"+key+":'orange'});";
const typed=types('link-case.ts',route('sku'),route('wrong'),['-p','tsconfig.route.json','--noEmit','--pretty','false']);
await serve(['build/index.js'],async(get,origin)=>{
  const path='/market/fruit/pear';
  const html=await get(path,{headers:{accept:'text/html','accept-encoding':'identity'}});
  check('ws','Streaming responses','Read the pending block before the deferred value from a server load promise.',true,
    await chunks(html,'Checking arrival','Scheduled at noon'));
  const json=await (await get(path,{headers:{accept:'application/json'}})).json();
  const other=await (await get('/market/fruit/plum',{headers:{accept:'text/html'}})).text();
  check('s','Content negotiation','Request the same route as application/json and text/html.', 'pear:text/html',
    json.sku+':'+html.headers.get('content-type').split(';')[0]);
  check('ws','Route parameters','Read the bracketed SKU from an endpoint and a server-loaded page.',true,
    json.sku==='pear'&&other.includes('plum'));
  check('t','Node deployment adapter','Serve the product HTML through the built adapter-node entry.',true,
    files('build').includes('index.js')&&other.includes('plum'));
  check('ts','Environment variables','Export a public region and use a private variable on the server without shipping its value.',true,
    other.includes('East')&&other.includes('matched')&&!other.includes('private-bay')&&
    !files('build/client').filter(x=>x.endsWith('.js')).some(x=>read('build/client/'+x).includes('private-bay')));
  const missing=await get('/market/fruit/missing',{headers:{accept:'text/html'}});
  check('w','Error boundaries','Render the segment’s custom +error component after a page load error.',true,
    missing.status===404&&/Missing:[\s\S]*Out of season/.test(await missing.text()));
  const xml=await (await get('/market/sitemap.xml')).text();
  check('wt','Sitemap generation','Prerender and serve a sitemap.xml endpoint containing a product URL.',true,
    xml.includes('<loc>https://example.org/market/fruit/pear</loc>')&&files('build/prerendered').some(x=>x.endsWith('sitemap.xml')));
  await browser(origin,async open=>{
    const page=await open('/market',{serviceWorkers:'allow'});
    check('t','Production bundling','Run the built browser and Node entries together.',true,files('build/client').some(x=>x.endsWith('.js'))&&await page.locator('h1').innerText()==='Orchard basket');
    check('t','Path aliases','Resolve a plugin-defined $produce import in the compiled page.', 'Orchard basket',await page.locator('h1').innerText());
    const path=await page.locator('a').evaluate(e=>new URL(e.href).pathname);
    check('wt','Routing base path','Use the configured base in a resolved product link.', '/market/fruit/pear',path);
    const sw=await page.evaluate(async()=>{const reg=await Promise.race([navigator.serviceWorker.ready,new Promise(r=>setTimeout(()=>r(null),4500))]);return reg?.active?.scriptURL||''});
    check('wt','Service workers','Check that the compiled service worker reaches the active state in Chromium.',true,sw.endsWith('/market/service-worker.js'));
    const before=page.url();await page.locator('button').click();await page.locator('a').click();await page.getByText('Draft retained').waitFor();
    check('w','Navigation cancellation','Cancel a product navigation from an edited draft with beforeNavigate.', true,page.url()===before);
    await page.locator('button').click();await page.locator('a').click();
    await page.getByRole('heading',{name:'pear'}).waitFor();
    check('w','Typed links','Use tsc to reject an incorrect parameter name and follow a valid $app/paths link in Chromium.',
      true,typed&&await page.locator('h1').innerText()==='pear');
  });
});
write('vite.config.js',adapter('static'));
write('src/routes/+layout.js',"export const prerender=true;");
write('src/routes/fruit/[sku]/+page.server.js',"export function load({params}){return {sku:params.sku,bay:'Harbour',arrival:'Today'}}");
unlinkSync('src/routes/fruit/[sku]/+server.js');
build('site','vite','build');
const file=files('site').find(x=>x.endsWith('index.html'));
check('t','Custom output directory','Read the prerendered home page from the custom adapter-static output folder.',true,
 Boolean(file&&read('site/'+file).includes('Orchard basket')));
const js=files('site').find(x=>x.endsWith('.js')&&files('site').includes(x+'.br')&&files('site').includes(x+'.gz'));
check('t','Asset compression','Compare decoded gzip and Brotli script copies with the original static file.',true,
 Boolean(js&&gunzipSync(readFileSync('site/'+js+'.gz')).equals(readFileSync('site/'+js))&&
 brotliDecompressSync(readFileSync('site/'+js+'.br')).equals(readFileSync('site/'+js))));
