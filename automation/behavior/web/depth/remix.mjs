import {check,write,browser,types,chunks} from './support.mjs';
import {createRouter} from 'remix/router';
import {route} from 'remix/routes';
import {serve} from 'remix/node-fetch-server';
import {staticFiles} from 'remix/middleware/static';
import {csp,getCspNonce} from 'remix/middleware/csp';
import {Accept} from 'remix/headers/accept';
import {Frame,createElement as h} from 'remix/component';
import {jsx} from 'remix/component/jsx-runtime';
import {renderToStream} from 'remix/component/server';
import {createAssetServer} from 'remix/assets';
const destination=key=>"import {route} from 'remix/routes';const routes=route({product:'/fruit/:sku'});routes.product.href({"+key+":'pear'});";
check('w','Typed links','Compile href with the route parameter, then substitute an incorrect key and expect a diagnostic.',true,
 types('destination.ts',destination('sku'),destination('code'),['--noEmit','--skipLibCheck','--module','nodenext','--target','es2022','destination.ts']));
write('public/guide.txt','Keep pears cool.');
write('app/start.js',"import {run} from 'remix/component';run({async loadModule(url,name){return (await import(url))[name]}});");
const assets=createAssetServer({basePath:'/ui',allowPackages:['remix'],allowFiles:['app/**'],watch:false,fingerprint:true});
const entry=await assets.getHref('app/start.js'),map=await assets.getImportMap(['app/start.js']);
const html=(body,status=200)=>new Response(body,{status,headers:{'content-type':'text/html; charset=utf-8'}});
const router=createRouter({middleware:[staticFiles('./public'),
 csp({policy:({nonce})=>({scriptSrc:["'self'","'nonce-"+nonce+"'"]})})],
 defaultHandler:()=>html('<h1>Missing product</h1>',404)});
router.get('/ui/*',ctx=>assets.fetch(ctx.request));
router.get('/',ctx=>{
 const nonce=getCspNonce(ctx);
 return html(renderToStream(h('html',null,h('head',null,jsx('script',{type:'importmap',nonce,children:JSON.stringify(map)})),
  h('body',null,h('h1',null,'Fruit shop'),h('a',{href:'/fruit/plum','data-rmx-target':'product','data-rmx-prefetch':'intent'},'View plum'),
  h(Frame,{name:'product',src:'/fruit/pear',fallback:h('i',null,'Checking shelf')}),jsx('script',{type:'module',src:entry,nonce}))),
  {frameSrc:ctx.request.url,nonce,async resolveFrame(src){
    await new Promise(resolve=>setTimeout(resolve,300));
    return (await router.fetch(new Request(new URL(src,ctx.request.url)))).text();
  }}));
});
router.get('/fruit/:sku',ctx=>html('<p>'+({pear:'Ripe pear',plum:'Ripe plum'}[ctx.params.sku]||'Unknown fruit')+'</p>'));
router.get('/stock',ctx=>{
 const type=Accept.from(ctx.request.headers.get('accept')).getPreferred(['text/plain','application/json']);
 return type==='application/json'?Response.json({name:'pear'}):new Response('pear');
});
const server=await serve({hostname:'127.0.0.1',port:0,fetch:r=>router.fetch(r)});
const origin='http://127.0.0.1:'+server.port;
const get=(path,headers)=>fetch(origin+path,{headers,signal:AbortSignal.timeout(8000)});
try {
 const r=await get('/');
 check('ws','Streaming HTML','Receive the Frame fallback and its delayed product markup in separate response chunks.',true,
  await chunks(r,'Checking shelf','Ripe pear'));
 const next=await get('/');
 const header=x=>x.headers.get('content-security-policy');
 const nextNonce=header(next)?.match(/nonce-([^']+)'/)?.[1];
 check('ws','Content Security Policy','Compare per-request middleware nonces and match a script nonce to its policy.',true,
  !!nextNonce&&header(next)!==header(r)&&(await next.text()).includes('nonce="'+nextNonce+'"'));
 check('s','Node request adapter','Request a product over the Node Fetch server listener.', '<p>Ripe pear</p>',await (await get('/fruit/pear')).text());
 check('s','Static file serving','Read a text file through the staticFiles middleware.', 'Keep pears cool.',await (await get('/guide.txt')).text());
 const plain=await get('/stock',{accept:'text/plain'}),json=await get('/stock',{accept:'application/json, text/plain;q=0.2'});
 check('s','Content negotiation','Use Accept.getPreferred to choose text or JSON in the same endpoint.', 'pear/pear',
  await plain.text()+'/'+(await json.json()).name);
 const missing=await get('/missing');
 check('w','Custom error pages','Render the router defaultHandler for an unknown path.', '404:<h1>Missing product</h1>',missing.status+':'+await missing.text());
 await browser(origin,async(open,log)=>{
  const page=await open('/');await page.getByText('Ripe pear').waitFor();
  await page.evaluate(()=>window.market=51);
  const prefetch=page.waitForResponse(r=>new URL(r.url()).pathname==='/fruit/plum'&&r.status()===200,{timeout:5000});
  await page.locator('a').hover();await prefetch;
  const early=log.some(x=>x.path==='/fruit/plum'&&x.status===200);
  await page.locator('a').click();await page.getByText('Ripe plum').waitFor();
  check('w','Link prefetch','Hover a link with intent prefetch and observe its product request before navigation.',true,early);
  check('w','Route parameters','Load the plum product through a named route parameter.', 'Ripe plum',await page.locator('p').innerText());
  check('w','Client routing','Update the product frame and history while keeping the current document.', '51:/fruit/plum',
   await page.evaluate(()=>window.market+':'+location.pathname));
 });
} finally {await server.stop(true);await assets.close()}
