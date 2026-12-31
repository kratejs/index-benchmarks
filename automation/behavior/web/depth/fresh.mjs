import {check,write,read,port,files,browser} from './support.mjs';
import {execFileSync,spawn} from 'node:child_process';
import {once} from 'node:events';
import {setTimeout as sleep} from 'node:timers/promises';
import {rmSync} from 'node:fs';
const config=JSON.parse(read('deno.json'));config.imports['@/']='./';write('deno.json',JSON.stringify(config));
write('main.ts',`import {App,staticFiles,ipFilter} from 'fresh';
export const app=new App();app.use(staticFiles());
app.ws('/reserve',{message(socket,event){socket.send('reserved '+event.data)}});
app.use('/closed',ipFilter({denyList:['127.0.0.1']}));
app.get('/closed',ctx=>ctx.json({open:true}));app.fsRoutes();`);
write('static/guide.txt','Keep pears cool');
write('inventory.ts',"export const title='Pear orchard'");
write('routes/(market)/shop/_layout.tsx',`export default function Shelf({Component}){return <section><p>Fruit shelf</p><Component/></section>}`);
write('routes/(market)/shop/pear.tsx',`import {title} from '@/inventory.ts';
import Count from '@/islands/Count.tsx';import {Partial} from 'fresh/runtime';
export default function Pear({url}){return <main f-client-nav>
 <h1>{title}</h1><Count/><Partial name="stock">
 <form method="get" action="/shop/pear"><input name="qty"/><button id="reserve">Reserve</button></form>
 <b>{url.searchParams.get('qty')||'empty'}</b></Partial></main>}`);
write('islands/Count.tsx',`import {useSignal} from '@preact/signals';
export default function Count(){const n=useSignal(1);
return <button id="count" onClick={()=>n.value++}>Add fruit {n.value}</button>}`);
rmSync('_fresh',{recursive:true,force:true});
const [bin,...args]=JSON.parse(process.env.DEPTH_BUILD);
execFileSync(bin,args,{timeout:100000,stdio:['ignore','pipe','inherit']});
const list=files('_fresh');
const manifest=JSON.parse(read('_fresh/client/.vite/manifest.json'));
const island=manifest['islands/Count.tsx'];
check('t','Vite integration','Discover an island entry in the Fresh Vite manifest.',true,
 island?.isEntry&&list.includes('client/'+island.file));
check('t','Production bundling','Locate the production client entry and the separate server entry.',true,
 list.includes('client/'+manifest['fresh:client-entry'].file)&&list.includes('server/server-entry.js'));
check('t','Asset fingerprints','Match a fingerprinted island script name in the output manifest.',true,
 /fresh-island__Count-[\w-]{8}\.js$/.test(island.file));
check('t','Build CLI','Generate Fresh output using the Vite build command.',true,list.includes('server.js'));
const server=JSON.parse(process.env.DEPTH_SERVE);
const p=await port(),origin='http://127.0.0.1:'+p;
const deno=spawn('node_modules/deno/deno',server.slice(1).map(x=>x.replaceAll('__PORT__',String(p))),{stdio:['ignore','inherit','inherit']});
const get=path=>fetch(origin+path,{signal:AbortSignal.timeout(6000)});
try{
 for(let i=0;i<100;i++){
  if(deno.exitCode!==null)throw Error('Deno exited '+deno.exitCode);
  try{const r=await get('/');if(r.ok)break;throw Error('HTTP '+r.status)}
  catch(error){if(i===99)throw error;await sleep(100)}
 }
 const r=await get('/guide.txt');
 check('s','Static file serving','Fetch a static text asset and inspect its ETag.',true,(await r.text())==='Keep pears cool'&&!!r.headers.get('etag'));
 check('s','IP filtering','Apply a route-scoped deny list for the local test client.', '403/200',(await get('/closed')).status+'/'+(await get('/')).status);
 const sock=new WebSocket('ws://127.0.0.1:'+p+'/reserve');
 const reply=await new Promise((resolve,reject)=>{
   const timer=setTimeout(()=>reject(Error('websocket timeout')),4000);
   sock.onopen=()=>sock.send('pear');
   sock.onmessage=e=>{clearTimeout(timer);resolve(e.data)};
   sock.onerror=()=>{clearTimeout(timer);reject(Error('WebSocket error'))};
 }).finally(()=>sock.close());
 check('s','WebSocket upgrade','Send a product key over a local app.ws route running under deno serve.', 'reserved pear',reply);
 const body=await (await get('/shop/pear?qty=3')).text();
 check('ts','Server-side build','Serve request-dependent HTML from _fresh/server.js using deno serve.',true,
  body.includes('Pear orchard')&&body.includes('<b>3</b>'));
 check('w','Route groups','Access the product without adding its parenthesized folder to the path.',true,body.includes('Pear orchard')&&(await get('/market/shop/pear')).status===404);
 await browser(origin,async(open,log)=>{
   const noJS=await open('/shop/pear',{javaScriptEnabled:false});
   check('w','File-based pages','Read the product page from the fsRoutes directory with JavaScript off.', 'Pear orchard',await noJS.locator('h1').innerText());
   check('w','Nested routes','Check the nested product inside its shelf layout.', 'Fruit shelf/Pear orchard',
    await noJS.locator('section p').innerText()+'/'+await noJS.locator('section main h1').innerText());
   check('wt','Path aliases','Import a label and an island through the configured @/ Deno alias.', 'Pear orchard/Add fruit 1',
    await noJS.locator('h1').innerText()+'/'+await noJS.locator('#count').innerText());
   await noJS.locator('input').fill('4');await noJS.locator('#reserve').click();await noJS.waitForURL('**?qty=4');
   check('w','Progressive enhancement','Submit a native HTML form with JavaScript disabled and read the rendered quantity.', '4',await noJS.locator('b').innerText());
   const page=await open('/shop/pear');
   await page.evaluate(()=>window.heading=document.querySelector('h1'));
   await page.locator('#count').click();await page.getByText('Add fruit 2').waitFor();
   check('w','Islands','Activate an island discovered in islands/ and update the server-rendered button.', 'Add fruit 2',await page.locator('#count').innerText());
   check('w','Partial hydration','Activate the counter and preserve its surrounding static heading.',true,await page.evaluate(()=>window.heading===document.querySelector('h1')));
   await page.locator('input').fill('6');await page.locator('#reserve').click();
   await page.locator('b').getByText('6').waitFor();
   check('w','Partial page updates','Submit an f-client-nav form and keep a counter outside the named Partial.', '6/Add fruit 2',
    await page.locator('b').innerText()+'/'+await page.locator('#count').innerText());
   const scripts=()=>log.filter(x=>x.status===200&&x.path.endsWith('.js')).map(x=>x.path);
   const pearScripts=scripts();log.length=0;
   const main=await open('/');await main.locator('#query').fill('Product 042');
   await main.waitForFunction(()=>document.querySelectorAll('#results li').length===1);
   check('w','Reactive state','Filter a hundred catalogue products through a Preact signal.', 'Product 042',await main.locator('#results li').innerText());
   const homeScripts=scripts();
   check('t','JSX transforms','Render the Preact TSX component on the server and activate it from its built JavaScript.',
    true,body.includes('Add fruit')&&pearScripts.includes('/'+island.file)&&await page.locator('#count').innerText()==='Add fruit 2');
   check('wt','Code splitting','Compare client scripts requested by two different interactive islands.',true,
    homeScripts.some(x=>!pearScripts.includes(x))&&pearScripts.some(x=>!homeScripts.includes(x)));
 });
}finally{
 if(deno.exitCode===null&&!deno.signalCode){
  const done=once(deno,'exit');deno.kill('SIGTERM');
  const timer=setTimeout(()=>deno.kill('SIGKILL'),4000);await done;clearTimeout(timer);
 }
}
