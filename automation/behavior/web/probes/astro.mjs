import {check,write,read,build,serve} from './fixture.mjs';
write('astro.config.mjs', `import {defineConfig} from 'astro/config';
import node from '@astrojs/node';
export default defineConfig({outDir:'./market',adapter:node({mode:'standalone'})});`);
write('src/pages/index.astro', '<html><body><h1>Market Fresh</h1></body></html>');
write('src/pages/guide.md','# Orchard guide\n\nA ripe pear.');
write('src/pages/fruits/[sku].astro',`---
export function getStaticPaths(){return [{params:{sku:'pear'}},{params:{sku:'plum'}}]}
const {sku}=Astro.params;
---
<h2>{sku.toUpperCase()}</h2>
<style>h2 {color:navy}</style>`);
write('src/pages/catalog.json.js', 'export const GET=()=>Response.json({fruit:"apple"})');
write('src/middleware.js',`export async function onRequest(ctx,next){
  ctx.locals.market=ctx.request.headers.get('x-market') || 'local';
  const reply=await next();reply.headers.set('x-shop','orchard');return reply;
}`);
write('src/pages/stock/[sku].js',`export const prerender=false;
export const GET=ctx=>Response.json({sku:ctx.params.sku,region:ctx.locals.market,cart:ctx.cookies.get('cart')?.value},{status:202,headers:{'x-product':ctx.params.sku}});
export const POST=async ctx=>Response.json({value:(await ctx.request.json()).name});`);
write('src/pages/visitor.astro',`---
export const prerender=false;
const guest=Astro.url.searchParams.get('guest');
---
<h1>{guest}</h1>`);
build('market','astro','build');
const index=read('market/client/index.html');
check('t','Build CLI','Run astro build and inspect the home page.',true,index.includes('Market Fresh'));
check('t','Custom output directory','Build to market and read the client document at that destination.',true,index.includes('<h1>Market Fresh</h1>'));
check('wt','Markdown pages','Compile a Markdown document into a heading and paragraph.',true,read('market/client/guide/index.html').includes('<p>A ripe pear.</p>'));
const pear=read('market/client/fruits/pear/index.html');
check('wt','Static HTML export','Read both prerendered product pages from the client output.',true,pear.includes('PEAR')&&read('market/client/fruits/plum/index.html').includes('PLUM'));
check('t','Page generation','Enumerate two dynamic page paths using getStaticPaths.',true,pear.includes('PEAR')&&!pear.includes('PLUM'));
check('w','File-based pages','Check that a guide file gets its own route.',true,read('market/client/guide/index.html').includes('Orchard guide'));
check('w','Scoped styles','Check the component heading for an Astro scoping attribute.',true,/<h2[^>]*data-astro-cid-/.test(pear));
check('t','Static file generation','Build a JSON endpoint into a file.', 'apple',JSON.parse(read('market/client/catalog.json')).fruit);
await serve(['market/server/entry.mjs'],async get=>{
  const guest=async name=>(await (await get('/visitor?guest='+name)).text()).includes('<h1>'+name+'</h1>');
  check('ws','Server rendering','Request the same on-demand page with two different names.',true,await guest('Mara')&&await guest('Jane'));
  const r=await get('/stock/pear',{headers:{cookie:'cart=apple','x-market':'west'}});
  const stock=await r.json();
  check('s','Node deployment adapter','Serve an on-demand endpoint with the generated Node entry.', 'pear',stock.sku);
  check('s','Request middleware','Modify the response after calling next.', 'orchard',r.headers.get('x-shop'));
  check('s','Request-scoped data','Read the region passed from middleware through locals.', 'west',stock.region);
  check('s','Request cookies','Read a request cookie with the Astro cookie helper.', 'apple',stock.cart);
  check('s','Custom status codes','Return a custom endpoint status.',202,r.status);
  check('s','Response headers','Read a custom response header set on the endpoint.', 'pear',r.headers.get('x-product'));
  check('s','Route parameters','Read the dynamic product name from two endpoint requests.', 'pear/plum',stock.sku+'/'+(await (await get('/stock/plum')).json()).sku);
  const head=await get('/stock/pear',{method:'HEAD'});
  check('s','HEAD requests','Dispatch HEAD to the GET handler and read the body.', '202/0',head.status+'/'+(await head.text()).length);
  const post=await get('/stock/pear',{method:'POST',body:'{"name":"fig"}',headers:{'content-type':'application/json'}});
  check('s','JSON request binding','Decode a posted JSON name from an endpoint.', 'fig',(await post.json()).value);
});
