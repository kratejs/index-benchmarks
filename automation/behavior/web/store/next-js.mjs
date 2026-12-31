import {check,build,write,read} from './fixture.mjs';
import {shop} from './browser.mjs';
write('next.config.mjs',"export default {output:'export',trailingSlash:true}");
write('app/layout.jsx',`export default function Root({children}){return <html><body>{children}</body></html>}`);
write('app/page.jsx',`export default function Article(){return <article><h1>Pear season</h1>Pick pears before they soften.</article>}`);
write('app/cart.jsx',`'use client';
import {useState} from 'react';
export default function Cart(){const [n,setN]=useState(1);
 return <div><span id="qty">{n}</span><button onClick={()=>setN(n+1)}>Add pear</button></div>}`);
write('app/[item]/page.jsx',`import Cart from '../cart';
import Link from 'next/link';
import {readFile} from 'node:fs/promises';
export function generateStaticParams(){return [{item:'pear'},{item:'plum'}]}
export default async function Product({params}){
 const {item}=await params;
 const catalog=JSON.parse(await readFile('fruit.json','utf8'));
 return <main><h1>{catalog[item]}</h1><Cart/><Link href="/" prefetch={false}>Season notes</Link></main>
}`);
write('fruit.json','{"pear":"Pear box","plum":"Plum box"}');
build('out','next','build');
await shop('out',async ({initial,heading,counts,text,page})=>{
  const plum=read('out/plum/index.html');
  check('w','File-based pages','Request /pear/ from the App Router directory using a static file host.','Pear box',heading);
  check('w','Server components','Render a Node file read in an async Server Component beside an interactive client cart.',
    'Pear box:3',heading+':'+counts.at(-1));
  check('w','Page data loading','Read a local JSON catalog during prerendering and resolve two different products.',
    true,heading==='Pear box'&&plum.includes('Plum box'));
  check('w','Route parameters','Await the [item] parameter to select pear and plum from the same catalog.',
    true,heading==='Pear box'&&plum.includes('Plum box')&&!plum.includes('Pear box'));
  check('t','Page generation','Enumerate two product URLs with generateStaticParams and inspect the output files.',
    true,read('out/pear/index.html').includes('Pear box')&&plum.includes('Plum box'));
  check('wt','Static HTML export','Open an article and a dynamic product page from output: export.',true,
    text.includes('Pick pears before they soften.')&&heading==='Pear box');
  check('w','Static hosting','Use the exported product cart on a static host.', '1,2,3',[initial,...counts].join(','));
  await page.evaluate(()=>window.marketToken=41);
  await page.getByRole('link',{name:'Season notes'}).click();
  await page.getByRole('heading',{name:'Pear season'}).waitFor();
  check('w','Client routing','Navigate via next/link and check whether the browser retained the document.',41,
    await page.evaluate(()=>window.marketToken));
});
import {changes,app,reserve} from './forms.mjs';
import {spawnSync} from 'node:child_process';
await changes({
 'app/reserve/page.jsx':`import {redirect} from 'next/navigation';
export default function Reserve(){
 async function order(fields){
  'use server';
  const n=Number(fields.get('count'));
  if(!Number.isInteger(n)||n<1||n>4)redirect('/reserve/error/');
  redirect('/pear/?count='+n);
 }
 return <form action={order}><input name="count"/><button>Reserve</button></form>
}`,
 'app/reserve/error/page.jsx':'export default function ErrorPage(){return <p role="alert">Choose 1 to 4 pears</p>}',
 'app/api/stock/route.js':"export const dynamic='force-static';export function GET(){return Response.json({stock:4})}"
},async ()=>{
  const result=spawnSync('node_modules/.bin/next',['build'],{encoding:'utf8',timeout:120000});
  if(result.error)throw result.error;
  const detail=result.stdout+result.stderr;
  const limitation=result.status!==0&&detail.includes('Server Actions are not supported with static export');
  if(!limitation)console.error(detail.slice(-2200));
  check('wt','Server Actions in static export','Add a server-bound order form to the working static site and inspect the specific build error.',
    'Server Actions are not supported with static export',limitation?'Server Actions are not supported with static export':'unexpected build result: '+result.status);
  await changes({'next.config.mjs':"export default {trailingSlash:true}"},async ()=>{
    build('.next','next','build');
    await app(['node_modules/next/dist/bin/next','start','-H','127.0.0.1','-p','%PORT%'],async (visit,get)=>{
      const noJS=await visit('/reserve/');
      const post=await reserve(noJS,3);
      await noJS.waitForURL('**/pear/?count=3');
      const path=new URL(noJS.url());
      check('ws','Server functions','Run a use server order handler with a submitted quantity and read its redirect.',
        '/pear/?count=3',path.pathname+path.search);
      check('ws','Server-side form submission','Submit a browser POST directly to a Server Action and inspect the redirect response.',
        '303:3',post.status()+':'+path.searchParams.get('count'));
      check('w','Progressive enhancement','Submit a Server Component form with JavaScript disabled and verify the destination product.',
        'Pear box',await noJS.locator('h1').innerText());
      check('ws','API routes','Call an App Router GET handler serving stock as a standard JSON Response.',
        4,(await (await get('/api/stock/')).json()).stock);
    });
  });
});
