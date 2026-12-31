import {check,build,write,read} from './fixture.mjs';
import {shop} from './browser.mjs';
write('vite.config.js',`import {sveltekit} from '@sveltejs/kit/vite';
import adapter from '@sveltejs/adapter-static';
export default {plugins:[sveltekit({adapter:adapter()})]}`);
write('src/app.html','<!doctype html><html lang="en"><head>%sveltekit.head%</head><body><div>%sveltekit.body%</div></body></html>');
write('src/routes/+layout.js',"export const prerender=true;export const trailingSlash='always';");
write('src/routes/+page.svelte',`<script>let {data}=$props()</script><article><h1>Pear season</h1>{data.tip}<a href="/pear/">Buy pears</a></article>`);
write('src/routes/+page.server.js',"export function load(){return {tip:'Pick pears before they soften.'}}");
write('src/routes/pear/+page.svelte',`<script>let n=$state(1)</script>
<main><h1>Pear box</h1><span id="qty">{n}</span>
<button onclick={()=>n++}>Add pear</button>
<a href="/" data-sveltekit-preload-data="hover">Season notes</a></main>`);
build('build','vite','build');
await shop('build',async ({page,initial,heading,counts,text,report})=>{
  check('w','File-based pages','Request /pear/ from the +page.svelte directory on a file host.','Pear box',heading);
  check('wt','Static HTML export','Use compiled adapter-static output with a server-loaded article and interactive product.',
    true,text.includes('Pick pears before they soften.')&&[initial,...counts].join(',')==='1,2,3');
  await page.evaluate(()=>window.marketToken=41);
  const link=page.getByRole('link',{name:'Season notes'});
  const requests=[];
  page.on('response',r=>{if(r.ok())requests.push(new URL(r.url()).pathname)});
  const fetched=page.waitForResponse(r=>r.ok()&&r.url().includes('__data.json'));
  await link.hover();
  const data=await (await fetched).text();
  check('w','Link prefetch','Hover a data-sveltekit-preload-data link and inspect the request before navigation.',
    true,requests.some(r=>r.startsWith('/__data.json'))&&new URL(page.url()).pathname==='/pear/');
  check('w','Route preloading','Check the preloaded server data for the requested article body.',
    true,data.includes('Pick pears before they soften.'));
  await link.click();
  await page.getByRole('heading',{name:'Pear season'}).waitFor();
  check('w','Client routing','Follow the internal article link and check that the browser retained its JavaScript context.',
    41,await page.evaluate(()=>window.marketToken));
  const loaded=report.scriptResponses.filter(r=>r.phase==='article').map(r=>r.path);
  check('wt','Code splitting','Confirm a separate article module arrives only after hovering or following its link.',
    true,requests.some(path=>loaded.includes(path)&&!report.scriptResponses.some(r=>r.phase==='product'&&r.path===path)));
});
import {changes,app,reserve} from './forms.mjs';
await changes({
 'vite.config.js':`import {sveltekit} from '@sveltejs/kit/vite';
import adapter from '@sveltejs/adapter-node';
export default {plugins:[sveltekit({adapter:adapter({precompress:false})})]}`,
 'src/routes/reserve/+page.server.js':`export const prerender=false;
export const actions={default:async ({request})=>({quantity:(await request.formData()).get('count')})};`,
 'src/routes/reserve/+page.svelte':`<script>import {enhance} from '$app/forms';let {form}=$props();</script>
 <form {@attach enhance()} method="POST"><input name="count"/><button>Reserve</button></form>
 {#if form}<p role="status">Reserved {form.quantity}</p>{/if}`,
 'src/routes/api/stock/+server.js':"export const prerender=false;export function GET(){return Response.json({stock:4})}",
},async ()=>{
  build('build','vite','build');
  await app(['build/index.js'],async (visit,get)=>{
    const noJS=await visit('/reserve/');
    await reserve(noJS,3);
    const enhanced=await visit('/reserve/',true);
    await enhanced.evaluate(()=>window.marketToken=41);
    await reserve(enhanced,2);
    await enhanced.getByRole('status').waitFor();
    check('w','Progressive enhancement','Post the same enhanced form without scripts and with scripts while retaining the active page.',
      'Reserved 3/Reserved 2/41',[await noJS.getByRole('status').innerText(),await enhanced.getByRole('status').innerText(),await enhanced.evaluate(()=>window.marketToken)].join('/'));
    check('ws','API routes','Request live stock data from a +server.js route on the Node adapter.',
      4,(await (await get('/api/stock')).json()).stock);
  });
});
