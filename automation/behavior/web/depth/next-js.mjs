import {write,check,read,files,serve,build,browser,types,chunks} from './support.mjs';
write('next.config.mjs',`export default {basePath:'/market',typedRoutes:true,productionBrowserSourceMaps:true};`);
write('tsconfig.json',JSON.stringify({compilerOptions:{target:'es2022',module:'esnext',moduleResolution:'bundler',
 paths:{'@stock/*':['./app/lib/*']},allowJs:true,skipLibCheck:true,jsx:'react-jsx',noEmit:true},
 include:['next-env.d.ts','**/*.tsx','.next/types/**/*.ts'],exclude:['node_modules']}));
write('app/layout.jsx',`import Basket from './Basket';
export default function Market({children,offer}){
 return <html><body><Basket/>{offer}{children}</body></html>
}`);
write('app/@offer/default.jsx',"export default function Offer(){return <aside>Free delivery</aside>}");
write('app/@offer/page.jsx',"export default function Offer(){return <aside>Spring discount</aside>}");
write('app/Basket.jsx',`'use client';
import {useState} from 'react';import dynamic from 'next/dynamic';
const Guide=dynamic(()=>import('./Guide'));
export default function Basket(){
 const [n,setN]=useState(1);const [show,setShow]=useState(false);
 return <div><button id="basket" onClick={()=>setN(n+1)}>{n}</button>
 <button id="guide" onClick={()=>setShow(true)}>Guide</button>{show&&<Guide/>}
 <b>{process.env.NEXT_PUBLIC_REGION}</b></div>
}`);
write('app/Guide.jsx',"export default function Guide(){return <article>How to ripen pears</article>}");
write('app/lib/shop.js',"export const title='Fruit basket';");
write('app/shop.module.css','.heading {color:rgb(19,41,58)}');
write('app/page.jsx',`import Link from 'next/link';
import {title} from '@stock/shop';import css from './shop.module.css';
export default function Home(){
 return <main><h1 className={css.heading}>{title}</h1>
 <Link prefetch={false} href="/item/pear">Visit pear</Link></main>
}`);
write('app/item/[sku]/page.tsx',`import {Suspense} from 'react';
import {headers} from 'next/headers';import {notFound} from 'next/navigation';
export const dynamic='force-dynamic';
async function Price(){
 await new Promise(done=>setTimeout(done,350));return <p>Delivery tomorrow</p>
}
export default async function Item({params}){
 const {sku}=await params;if(sku==='missing')notFound();
 if(sku==='broken')throw Error('Fixture product unavailable');
 const shop=(await headers()).get('x-shop')||'local';
 return <main><h1>{sku+' from '+shop}</h1><Suspense fallback={<i>Checking availability</i>}><Price/></Suspense></main>
}`);
write('app/item/[sku]/loading.jsx',"export default function Loading(){return <em>Opening product</em>}");
write('app/item/[sku]/not-found.jsx',"export default function Missing(){return <p>Product missing</p>}");
write('app/item/[sku]/error.jsx',`'use client';export default function Failed(){return <p>Unable to show this product</p>}`);
write('proxy.js',`import {NextResponse} from 'next/server';
export function proxy(req){const response=NextResponse.next();
 if(req.nextUrl.pathname.startsWith('/item/'))response.headers.set('x-checked','market');
 return response}`);
write('app/feed/route.js',`export function GET(){
 const feed=new ReadableStream({start(controller){
  controller.enqueue(new TextEncoder().encode('Stock report'));
  setTimeout(()=>{controller.enqueue(new TextEncoder().encode('Count 13'));controller.close()},350)
 }});
 return new Response(feed,{headers:{'access-control-allow-origin':'https://store.example','content-type':'text/plain'}})
}`);
write('app/text/route.js',`export function GET(){return new Response('Ripe pears. '.repeat(600),{headers:{'content-type':'text/plain'}})}`);
write('link-case.tsx',"import Link from 'next/link';export const item=<Link href='/item/pear'>Item</Link>;");
process.env.NEXT_PUBLIC_REGION='orchard-west';
build('.next','next','build','--webpack');
delete process.env.NEXT_PUBLIC_REGION;
const assets=files('.next/static');
check('t','Webpack integration','Build with the webpack flag and inspect the generated webpack runtime.',true,
 assets.some(p=>p.startsWith('chunks/webpack-')&&p.endsWith('.js')));
check('t','Source maps','Find the cart component source in a production browser source map.',true,
 assets.filter(x=>x.endsWith('.js.map')).some(x=>read('.next/static/'+x).includes('Basket.jsx')));
const links=href=>"import Link from 'next/link';export const item=<Link href='"+href+"'>Item</Link>;";
check('wt','Typed links','Type-check a known dynamic destination and reject a missing route with typedRoutes.',true,
 types('link-case.tsx',links('/item/pear'),links('/unlisted')));
await serve(['node_modules/next/dist/bin/next','start','-H','127.0.0.1','-p','%PORT%'],async(get,origin)=>{
 const html=await get('/market/item/plum',{headers:{'x-shop':'North','accept-encoding':'identity'}});
 check('s','Request middleware','Read a Proxy header set specifically for product paths.', 'market',html.headers.get('x-checked'));
 check('ws','Streaming HTML','Read a rendered product and its Suspense fallback before the later delivery section.',true,
   await chunks(html,'Checking availability','Delivery tomorrow'));
 const feed=await get('/market/feed',{headers:{origin:'https://store.example','accept-encoding':'identity'}});
 check('s','Cross-origin requests','Inspect the allowed origin on the GET handler.', 'https://store.example',feed.headers.get('access-control-allow-origin'));
 check('s','Streaming responses','Read the stock header before its delayed count from a route ReadableStream.',true,await chunks(feed,'Stock report','Count 13'));
 const text=await get('/market/text',{headers:{'accept-encoding':'gzip'}});
 check('s','Response compression','Request gzip on a long text response and verify the decoded body.',true,
   text.headers.get('content-encoding')==='gzip'&&await text.text()==='Ripe pears. '.repeat(600));
 await browser(origin,async(open,log)=>{
  const page=await open('/market/');
  check('wt','Routing base path','Open the prefixed root and inspect the base path on the internal Link.', '/market/item/pear',
    await page.locator('a').getAttribute('href'));
  check('t','Path aliases','Import the title through a tsconfig paths mapping.', 'Fruit basket',await page.locator('h1').innerText());
  check('t','Environment variables','Read a NEXT_PUBLIC_ value baked into the client before the runtime value was removed.', 'orchard-west',await page.locator('b').innerText());
  check('w','Parallel routes','Render the named offer slot alongside the main product page.', 'Spring discount/Fruit basket',
    await page.locator('aside').innerText()+'/'+await page.locator('h1').innerText());
  check('wt','CSS modules','Verify the imported class is scoped and applies the expected colour.',true,
    await page.locator('h1').evaluate(el=>el.className!=='heading'&&getComputedStyle(el).color==='rgb(19, 41, 58)'));
  const before=log.length;
  await page.locator('#guide').click();await page.locator('article').waitFor();
  check('t','Dynamic imports','Render a client component loaded with next/dynamic on demand.', 'How to ripen pears',await page.locator('article').innerText());
  check('t','Code splitting','Observe a separate JavaScript response when the guide is first requested.',true,
    log.slice(before).some(r=>r.path.endsWith('.js')&&r.status===200&&!log.slice(0,before).some(b=>b.path===r.path)));
  await page.locator('#basket').click();
  await page.locator('a').click();await page.getByRole('heading',{name:'pear from local'}).waitFor();
  check('w','Layout persistence','Increment the basket in a shared layout and navigate to a product.', '2',await page.locator('#basket').innerText());
  const missing=await open('/market/item/missing');
  check('w','Custom error pages','Render the segment not-found component for a missing product.', 'Product missing',await missing.locator('p').innerText());
  const broken=await open('/market/item/broken');
  check('w','Error boundaries','Trigger a page exception and display its segment boundary.', 'Unable to show this product',await broken.locator('p').innerText());
 });
});
