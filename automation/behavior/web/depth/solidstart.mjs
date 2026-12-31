import {check,write,read,build,files,browser,hosted,chunks} from './support.mjs';
write('vite.config.js',`import {solidStart} from '@solidjs/start/config';export default {plugins:[solidStart()]}`);
write('src/app.jsx',`import {Router} from '@solidjs/router';import {Suspense} from 'solid-js';
import {MetaProvider} from '@solidjs/meta';import {FileRoutes} from '@solidjs/start/router';
export default function App(){return <Router root={p=><MetaProvider><Suspense>{p.children}</Suspense></MetaProvider>}><FileRoutes/></Router>}`);
write('src/entry-client.jsx',`import {mount,StartClient} from '@solidjs/start/client';
mount(()=> <StartClient/>,document.getElementById('app'));`);
write('src/entry-server.jsx',`import {createHandler,StartServer} from '@solidjs/start/server';
export default createHandler(()=> <StartServer document={p=><html><head>{p.assets}</head><body><div id="app">{p.children}</div>{p.scripts}</body></html>}/>);`);
write('public/guide.txt','Keep pears cool.');
write('src/fruit.svg','<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><circle cx="10" cy="10" r="8"/><!--'+'pear'.repeat(1500)+'--></svg>');
write('src/routes/index.jsx',`import {A} from '@solidjs/router';import fruit from '../fruit.svg';
export default function Home(){return <main><img src={fruit}/><A href="/shop/pear">Browse</A></main>}`);
write('src/routes/stock.js',`import {useSession,setResponseHeader} from '@solidjs/start/http';
export async function GET(){const session=await useSession({name:'cart',password:'example-only-cookie-session-secret-123456',cookie:{secure:false}});
 const qty=Number(session.data.qty||0)+1;await session.update({qty});setResponseHeader('x-market','west');return Response.json({qty})}`);
write('src/routes/shop.jsx',`export default function Shelf(props){return <section><p>Fruit shelf</p>{props.children}</section>}`);
write('src/routes/shop/pear.jsx',`import {Title} from '@solidjs/meta';
import {ErrorBoundary,Suspense,createSignal} from 'solid-js';
import {query,createAsync} from '@solidjs/router';
const stock=query(async()=>{'use server';await new Promise(r=>setTimeout(r,350));return 'Fresh pears'},'pear-stock');
export const route={preload:()=>{if(typeof window!=='undefined')performance.mark('stock-preload');return stock()}};
function Offer(){const value=createAsync(()=>stock());return <b>{value()}</b>}
function Details(){throw new Error('Offer unavailable')}
export default function Pear(){
 const [failed,setFailed]=createSignal(false);
 return <main><Title>Pear price</Title><h1>Ripe pear</h1>
 <Suspense fallback={<i>Checking stock</i>}><Offer/></Suspense>
 <button onClick={()=>setFailed(true)}>Details</button>
 <ErrorBoundary fallback={<aside>Try again later</aside>}>{failed()&&<Details/>}</ErrorBoundary></main>
}`);
write('src/routes/private.jsx',`import {query,redirect,createAsync} from '@solidjs/router';import {getCookie} from '@solidjs/start/http';
const gate=query(async()=>{'use server';if(getCookie('member')!=='active')throw redirect('/');return 'Member prices'},'members');
export default function Private(){const value=createAsync(()=>gate(),{deferStream:true});return <h1>{value()}</h1>}`);
build('dist','vite','build');
const {default:app}=await import('./dist/server/entry-server.js');
await hosted({dir:'dist/client',handler:r=>app.fetch(r)},async origin=>{
 const get=(path,headers={})=>fetch(origin+path,{headers,redirect:'manual',signal:AbortSignal.timeout(9000)});
 const stock=await get('/stock');
 check('s','Response headers','Read a custom header set by the server HTTP helper.', 'west',stock.headers.get('x-market'));
 const cookie=stock.headers.get('set-cookie')?.split(';')[0];
 const counts=[(await stock.json()).qty,(await (await get('/stock',{cookie})).json()).qty,(await (await get('/stock')).json()).qty].join('/');
 check('ws','Session management','Update a cart with useSession, continue the cart and compare a new visitor.', '1/2/1',counts);
 check('s','Cookie sessions','Restore a cart from its response cookie and compare with a request without it.',true,!!cookie&&cookie.startsWith('cart=')&&counts==='1/2/1');
 const closed=await get('/private',{accept:'text/html'});
 const permitted=await get('/private',{accept:'text/html',cookie:'member=active'});
 const moved=closed.status>=300&&closed.status<400&&new URL(closed.headers.get('location'),origin).pathname==='/';
 check('ws','Server-side redirects','Return an HTTP redirect from a guarded query before the page starts streaming.',true,moved);
 check('w','Route guards','Compare a redirected request with an allowed request on a members page.',true,
  moved&&permitted.ok&&(await permitted.text()).includes('Member prices'));
 check('t','Asset pipeline','Read an unmodified public asset from the Vite browser output.', 'Keep pears cool.',await (await get('/guide.txt')).text());
 const streamed=await get('/shop/pear',{accept:'text/html'});
 check('ws','Streaming HTML','Observe a Suspense fallback before the delayed query result in the HTML stream.',true,
  await chunks(streamed,'Checking stock','Fresh pears'));
 await browser(origin,async(open,log)=>{
  const page=await open('/');
  const asset=await page.locator('img').getAttribute('src');
  check('t','Asset fingerprints','Match an imported image to a hashed file fetched by the browser.',true,
   /fruit-[\w-]+\.svg$/.test(asset)&&log.some(r=>r.path===asset&&r.status===200));
  const link=page.locator('a');const start=log.length;
  await link.hover();await page.waitForFunction(()=>performance.getEntriesByName('stock-preload').length>0);
  const warm=log.slice(start);
  check('w','Link prefetch','Observe the lazy product module requested when hovering its link before a click.',true,
   warm.some(x=>x.status===200&&x.path.includes('pear-')&&x.path.endsWith('.js')));
  check('w','Route preloading','Observe the stock preload callback before opening the product route.',true,
   new URL(page.url()).pathname==='/'&&await page.evaluate(()=>performance.getEntriesByName('stock-preload').length>0));
  await link.click();await page.getByText('Fresh pears').waitFor();
  check('w','Nested routes','Render a product inside its parent shelf route.', 'Fruit shelf/Ripe pear',
   await page.locator('section p').innerText()+'/'+await page.locator('section h1').innerText());
  check('w','Metadata generation','Read the page title set by @solidjs/meta.', 'Pear price',await page.title());
  await page.locator('button').click();await page.getByText('Try again later').waitFor();
  check('w','Error boundaries','Keep the product heading visible when a failed details component invokes ErrorBoundary.', 'Ripe pear/Try again later',
   await page.locator('h1').innerText()+'/'+await page.locator('aside').innerText());
 });
});
