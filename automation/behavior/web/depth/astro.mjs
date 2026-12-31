import {check,write,read,build,serve,browser,chunks,files} from './support.mjs';
process.env.PUBLIC_STORE='Orchard market';
write('astro.config.mjs',`import {defineConfig} from 'astro/config';import node from '@astrojs/node';
import sitemap from '@astrojs/sitemap';import mdx from '@astrojs/mdx';
import vue from '@astrojs/vue';import svelte from '@astrojs/svelte';
export default defineConfig({site:'https://example.org',integrations:[sitemap(),mdx(),vue(),svelte()],prefetch:{defaultStrategy:'hover'},
 adapter:node({mode:'standalone'}),compressHTML:true});`);
write('src/Tip.astro','<strong>{Astro.props.fruit} season</strong>');
write('src/pages/note.mdx',`import Tip from '../Tip.astro';

# Harvest

<Tip fruit="Pear" />
`);
write('src/Pear.vue',`<script setup>import {ref} from 'vue';const n=ref(1)</script><template><button id="pear" @click="n++">Pears {{n}}</button></template>`);
write('src/Plum.svelte',`<script>let n=$state(1)</script><button id="plum" onclick={()=>n++}>Plums {n}</button>`);
write('src/pages/count.astro',`---
import Pear from '../Pear.vue';import Plum from '../Plum.svelte';
---
<html><body><Pear client:load/><Plum client:load/></body></html>`);
write('src/pages/index.astro',`---
import {ClientRouter} from 'astro:transitions';
import Offer from '../Offer.astro';
---
<html><head><ClientRouter/></head><body>
  <h1>Market</h1>
  <a href="/fruit/1/" data-astro-prefetch>Browse</a>
  <small></small>
  <script>document.querySelector('small').textContent=import.meta.env.PUBLIC_STORE;</script>
  <Offer server:defer><i slot="fallback">Checking stock</i></Offer>
</body></html>`);
write('src/pages/fruit/[page].astro',`---
import {ClientRouter} from 'astro:transitions';
export function getStaticPaths({paginate}){return paginate(['pear','plum','apple'],{pageSize:2})}
const {page}=Astro.props;
---
<html><head><ClientRouter/></head><body><h1>Page {Astro.params.page}</h1><ul>{page.data.map(x=><li>{x}</li>)}</ul></body></html>`);
write('src/Offer.astro',`---
await new Promise(resolve=>setTimeout(resolve,350));
const fruit=Astro.request.headers.get('x-fruit')||'pear';
---
<p>Available: {fruit}</p>`);
write('src/pages/menu.astro',`---
export const prerender=false;
import Offer from '../Offer.astro';
---
<html><body><h1>Fresh fruit</h1><Offer/></body></html>`);
write('src/pages/guide.md','# Tips\n\n```ts\nconst pears = 3;\n```\n');
write('src/pages/rss.xml.js',`import rss from '@astrojs/rss';
export const GET=({site})=>rss({title:'Market news',description:'Updates',site,items:[{title:'Pear season',link:'/guide/',pubDate:new Date('2026-05-20')}]});`);
write('src/pages/404.astro','<h1>Missing fruit</h1>');
write('src/pages/old.js',"export const prerender=false;export const GET=ctx=>ctx.redirect('/guide/',303);");
write('src/actions/index.ts',`import {defineAction} from 'astro:actions';import {z} from 'astro/zod';
export const server={order:defineAction({accept:'form',input:z.object({count:z.coerce.number().int().min(1),note:z.instanceof(File)}),
 handler:async({count,note})=>({message:count+' '+await note.text()})})}`);
write('src/pages/order.astro',`---
export const prerender=false;
import {actions} from 'astro:actions';
const result=Astro.getActionResult(actions.order);
---
<html><body><form method="post" action={actions.order} enctype="multipart/form-data">
<input name="count"/><input type="file" name="note"/><button>Send</button></form>
<output>{result?.error?.code||result?.data?.message}</output></body></html>`);
build('dist','astro','build');
const client=p=>read('dist/client/'+p);
check('t','RSS feeds','Generate the RSS endpoint with @astrojs/rss and resolve its item URL.',true,
 client('rss.xml').includes('Pear season')&&client('rss.xml').includes('https://example.org/guide/'));
check('t','Sitemap generation','Find both paginated pages in the XML sitemap.',true,
 files('dist/client').filter(x=>/sitemap-\d+\.xml$/.test(x)).some(x=>client(x).includes('/fruit/1/')&&client(x).includes('/fruit/2/')));
check('t','Pagination','Split three products into two static pages with the paginate helper.', '2/1',
 [1,2].map(n=>client('fruit/'+n+'/index.html').match(/<li>/g)?.length).join('/'));
check('t','Syntax highlighting','Find highlighted tokens in the Markdown code fence.',true,
 /<pre[^>]*(shiki|astro-code)[^>]*>[\s\S]*?<span[^>]*>const/.test(client('guide/index.html')));
check('t','Minification','Collapse the source indentation between the heading and its link.',true,
 /<h1>Market<\/h1> ?<a/.test(client('index.html')));
await serve(['dist/server/entry.mjs'],async(get,origin)=>{
 const moved=await get('/old');
 check('s','Redirects','Use the endpoint redirect helper and inspect the redirect destination.', '303:/guide/',
 moved.status+':'+new URL(moved.headers.get('location'),origin).pathname);
 const missing=await get('/absent');
 check('w','Custom error pages','Display the custom 404 page on an unknown path.',true,
 missing.status===404&&(await missing.text()).includes('Missing fruit'));
 const stream=await get('/menu',{headers:{'x-fruit':'plum'}});
 check('ws','Streaming HTML','Read the heading before the delayed component in a subsequent response chunk.',true,
 await chunks(stream,'Fresh fruit','Available: plum'));
 check('ws','Page data loading','Use server component frontmatter to read different product headers per request.',true,
 (await (await get('/menu',{headers:{'x-fruit':'apple'}})).text()).includes('Available: apple'));
 await browser(origin,async(open,log)=>{
  const home=await open('/');
  await home.getByText('Available: pear').waitFor();
  check('ws','Server islands','Compare the static fallback with separately rendered product information.',true,
   client('index.html').includes('Checking stock')&&!client('index.html').includes('Available: pear')&&log.some(x=>x.status===200&&x.path.includes('_server-islands')));
  check('t','Environment variables','Read a PUBLIC_ build variable from a browser script.', 'Orchard market',await home.locator('small').innerText());
  await home.evaluate(()=>{window.market=22;window.transitionSeen=0;
   const start=document.startViewTransition.bind(document);document.startViewTransition=(...args)=>{window.transitionSeen++;return start(...args)}});
  const prefetch=home.waitForResponse(r=>new URL(r.url()).pathname==='/fruit/1/'&&r.status()===200,{timeout:5000});
  await home.locator('a').hover();await prefetch;
  const prefetched=log.some(r=>r.status===200&&r.path==='/fruit/1/');
  await home.locator('a').click();await home.getByText('Page 1').waitFor();
  check('w','Route parameters','Read the current page number in a bracketed route.', 'Page 1',await home.locator('h1').innerText());
  check('w','Client routing','Activate a ClientRouter link and check that the same document remains active.',22,await home.evaluate(()=>window.market));
  check('w','View transitions','Observe the ClientRouter invoking the view transition API on navigation.',true,await home.evaluate(()=>window.transitionSeen>0));
  check('w','Link prefetch','Observe a request for the destination before activating the hovered link.',true,prefetched);
  const note=await open('/note/',{javaScriptEnabled:false});
  check('wt','MDX pages','Compile a Markdown heading and an imported Astro component using @astrojs/mdx.', 'Harvest/Pear season',
   await note.locator('h1').innerText()+'/'+await note.locator('strong').innerText());
  const counts=await open('/count/');
  for(const [framework,id] of [['Vue','pear'],['Svelte','plum']]){
   const button=counts.locator('#'+id);
   const before=await button.innerText();await button.click();
   const product=id==='pear'?'Pears':'Plums';
   await counts.getByText(product+' 2').waitFor();
   check('w',framework+' rendering','Render a counter and click it after hydration with @astrojs/'+framework.toLowerCase()+'.',
    product+' 1/'+product+' 2',before+'/'+await button.innerText());
  }
  const form=await open('/order',{javaScriptEnabled:false});
  async function order(qty){
   await form.locator('[name=count]').fill(qty);
   await form.locator('[name=note]').setInputFiles({name:'order.txt',mimeType:'text/plain',buffer:Buffer.from('ripe pears')});
   await Promise.all([form.waitForNavigation(),form.locator('button').click()]);return form.locator('output').innerText();
  }
  const good=await order('2'),bad=await order('0');
  check('ws','File uploads','Upload a text file to a form action and read the server result without JavaScript.', '2 ripe pears',good);
  check('s','Schema validation','Send a valid and invalid quantity to a Zod-validated action.', '2 ripe pears/BAD_REQUEST',good+'/'+bad);
 });
});
