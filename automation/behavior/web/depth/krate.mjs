import {check,write,read,build,files,serve,browser,types,cli,chunks} from './support.mjs';
const config=maps=>`export default {site:{url:'https://example.org'},outDir:'shop',sourcemap:${maps},minify:true,
 tsBaseDir:'.',pathAliases:{'@shop/*':['./src/lib/*']}}`;
write('krate.config.ts',config(true));
write('src/lib/fruit.ts',"export const label='Orchard shelf';");
write('src/pages/index.tsx',`import {label} from '@shop/fruit';import {useState} from 'react';
import styles from './shop.module.css';
export default function Page(){const [count,setCount]=useState(1);
return <main><input type="text"/><h1 className={styles.title}>{label}</h1><button onClick={()=>setCount(n=>n+1)}>{count}</button><a href="/tips/">Guide</a></main>}`);
write('src/pages/shop.module.css',`.title {
   padding-left: 18px;
   color: navy;
 }
 .unreferenced { margin-left: 5678px; }`);
write('src/pages/tips.md','# Orchard notes\n\n```ts\nconst pears = 4;\n```\n\n'+'Pear tips '.repeat(500));
write('src/pages/demo.mdx','# Fruit sales\n\n<strong>Seasonal offer</strong>\n');
write('src/pages/item/[sku].tsx',`import {cookies} from '@krate/runtime/server';
export const dynamic='force-dynamic';
export default async function Product({params}){const {sku}=await params;
const shop=(await cookies()).get('shop')?.value;return <h1>{sku+' at '+shop}</h1>}`);
write('src/api/current.ts',`export function GET(req){return Response.json({shop:req.cookies.get('shop')?.value,q:req.nextUrl.searchParams.get('q')})}`);
write('src/api/feed.ts',`export function GET(){const enc=new TextEncoder();
return new Response(new ReadableStream({start(c){c.enqueue(enc.encode('data: pear\\n\\n'));
 setTimeout(()=>{c.enqueue(enc.encode('data: plum\\n\\n'));c.close()},350)}}),{headers:{'content-type':'text/event-stream'}})}`);
write('src/api/large.ts',`export function GET(){return new Response('Fruit '.repeat(2000),{headers:{'content-type':'text/plain'}})}`);
build('shop','krate','deploy','--target','node');
const output=files('shop'),home=read('shop/index.html'),tips=read('shop/tips/index.html');
const css=output.filter(x=>x.endsWith('.css')).map(x=>read('shop/'+x)).join('');
const maps=output.filter(x=>x.endsWith('.js.map'));
check('t','Source maps','Find the original page and component code in the emitted page map.',true,maps.some(path=>{
 if(!path.startsWith('index.'))return false;
 const map=JSON.parse(read('shop/'+path));
 return map.sources.some(s=>s.endsWith('src/pages/index.tsx'))&&map.sourcesContent.some(s=>s.includes('function Page()'));
}));
check('t','Syntax highlighting','Inspect separate keyword and identifier spans in a compiled fenced code block.',true,
 /<span class=kr>const<\/span> <span class=nx>pears<\/span>/.test(tips));
const script=output.find(x=>/^index\.[a-z0-9]+\.js$/.test(x));
check('t','Asset fingerprints','Match the hashed page script to a manifest entry and the generated page.',true,
 !!script&&home.includes(script)&&read('shop/.krate/manifest.json').includes(script));
check('t','Minification','Compare the compressed CSS declaration and HTML attribute against their source.',true,
 /\{padding-left:18px;color:navy\}/.test(css)&&home.includes('type=text'));
check('t','Custom output directory','Generate HTML in the configured shop directory.',true,home.includes('<h1'));
check('t','Path aliases','Resolve a project alias to an imported catalogue label.',true,home.includes('Orchard shelf'));
check('t','CSS compilation','Import a CSS module and locate the compiled declaration in the output stylesheet.',true,/padding-left:\s?18px/.test(css));
check('t','Tree shaking','Retain a referenced CSS module declaration and omit an unused rule.',true,css.includes('18px')&&!css.includes('5678px'));
check('wt','MDX pages','Compile a Markdown heading and inline JSX together.',true,read('shop/demo/index.html').includes('Fruit sales')&&read('shop/demo/index.html').includes('<strong>Seasonal offer</strong>'));
const destination=path=>"import type {Route} from './.krate/types/routes'; const destination:Route='"+path+"';";
check('wt','Typed links','Type-check a generated dynamic Route and verify rejection of an unknown destination.',true,
 types('destination.ts',destination('/item/apple'),destination('/unknown'),['--noEmit','--skipLibCheck','destination.ts']));
await serve(['shop/.krate/server/server.mjs'],async (get,origin)=>{
 const order=async(sku,shop)=>{const r=await get('/item/'+sku+'/',{headers:{cookie:'shop='+shop}});const text=await r.text();if(!r.ok)throw Error('product '+r.status);return text.match(/<h1>(.*?)<\/h1>/)?.[1]};
 const first=await order('pear','east'),second=await order('pear','west'),third=await order('plum','west');
 check('w','Route parameters','Render two product keys from the same bracketed page.', 'pear at west/plum at west',second+'/'+third);
 check('ws','Server components','Await params and the shop cookie in an asynchronous page component.', 'pear at east',first);
 check('ws','Server rendering','Request the same page with two shop cookies and check each HTML response.', 'pear at east/pear at west',first+'/'+second);
 const current=await get('/api/current?q=plum%2Bpear+box',{headers:{cookie:'shop=west'}});
 const data=current.ok?await current.json():{};
 check('s','Request cookies','Read a shop cookie from an API request.', 'west',data.shop);
 check('s','Query decoding','Decode a literal plus sign and an encoded space with nextUrl.searchParams.', 'plum+pear box',data.q);
 check('s','Build CLI','Generate a Node deployment with the CLI and request its compiled API.',true,current.ok&&data.shop==='west');
 const feed=await get('/api/feed');
 check('s','Streaming responses','Observe two messages in distinct chunks of a ReadableStream.',true,await chunks(feed,'data: pear\n\n','data: plum\n\n'));
 check('s','Server-sent events','Read both messages as event-stream records in Chromium.', 'pear/plum',await (async()=>{let value;
 await browser(origin,async open=>{const page=await open('/');value=await page.evaluate(()=>new Promise(resolve=>{
 const es=new EventSource('/api/feed');const values=[];
 es.onmessage=e=>{values.push(e.data);if(values.length===2){es.close();resolve(values.join('/'))}};
 es.onerror=()=>{es.close();resolve('error')};setTimeout(()=>{es.close();resolve('timeout')},3000);
 }))});return value})());
 const negotiated=[];
 for(const enc of ['br','gzip','identity']) {
   const r=await get('/tips/',{headers:{'accept-encoding':enc}});
   negotiated.push((await r.text())===tips?r.headers.get('content-encoding')||'identity':'invalid');
 }
 check('s','Compression negotiation','Verify decoded static content when requesting Brotli, gzip and identity.', 'br/gzip/identity',negotiated.join('/'));
 const dynamic=await get('/api/large',{headers:{'accept-encoding':'gzip'}});
 check('s','Response compression','Compare a dynamically gzip-compressed API response with its original text.',true,
 dynamic.headers.get('content-encoding')==='gzip'&&(await dynamic.text())==='Fruit '.repeat(2000));
});
write('krate.config.ts',config(false));
build('shop','krate','build');
const repeat=cli('krate',['build','--profile']);
check('t','Build cache','Build again with unchanged inputs and inspect cache hits.',true,
 repeat.code===0&&/build cache: [1-9]\d* hit \/ 0 miss/.test(repeat.text));
check('t','Build profiling','Ask for a build profile and find page output and bundling details.',true,
 repeat.code===0&&repeat.text.includes('page:output')&&repeat.text.includes('esbuild calls'));
write('src/pages/demo.mdx','# Fruit sales\n\n<strong>New offer</strong>\n');
const partial=cli('krate',['build','--profile']);
check('t','Incremental builds','Edit one page, rebuild, find the changed output and verify cache hits for other pages.',true,
 partial.code===0&&/build cache: [1-9]\d* hit \/ 1 miss/.test(partial.text)&&read('shop/demo/index.html').includes('New offer'));
write('krate.config.ts',config(false).replace('outDir:',"checks:{a11y:'error'},outDir:"));
const quality=cli('krate',['check']);
check('wt','Accessibility diagnostics','Locate an unlabeled form input in the compiler accessibility report.',true,
 quality.text.includes('a11y/form-label')&&quality.text.includes('has no associated label'));
check('t','Build quality checks','Configure accessibility errors and confirm that krate check rejects the fixture.',true,
 quality.code===1&&quality.text.includes('Quality checks failed')&&quality.text.includes('a11y/form-label'));
