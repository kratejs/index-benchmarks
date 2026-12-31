import {check,build,write,read} from './fixture.mjs';
import {shop} from './browser.mjs';
write('astro.config.mjs',`import {defineConfig} from 'astro/config';import react from '@astrojs/react';
export default defineConfig({integrations:[react()],vite:{define:{__MARKET__:'"Orchard"'}}})`);
write('src/content.config.ts',`import {defineCollection} from 'astro:content';
import {glob} from 'astro/loaders';
export const collections={tips:defineCollection({loader:glob({pattern:'*.md',base:'./src/tips'})})};`);
write('src/tips/pears.md','---\ntitle: Pear season\n---\nPick pears before they soften.');
write('src/pages/index.astro',`---
import {getCollection,render} from 'astro:content';
const [post]=await getCollection('tips');
const {Content}=await render(post);
---
<html><body><article><h1>{post.data.title}</h1><Content/></article></body></html>`);
write('src/Cart.jsx',`import {useState} from 'react';
export default function Cart(){const [n,setN]=useState(1);return <div><span id="qty">{n}</span>
 <button onClick={()=>setN(n+1)}>Add pear</button></div>}`);
write('src/pages/pear.astro',`---
import Cart from '../Cart.jsx';
const market=__MARKET__;
---
<html><body><main><h1>Pear box</h1><p style="height:1800px">{market}</p><Cart client:visible/></main></body></html>`);
build('dist','astro','build');
await shop('dist',async ({initial,heading,counts,same,text,report})=>{
  check('wt','Content collections','Render both the title and body from a Markdown entry loaded via getCollection.',true,
    text.includes('Pear season')&&text.includes('Pick pears before they soften.'));
  check('t','Vite integration','Pass a compile-time value into component frontmatter with vite.define.',true,read('dist/pear/index.html').includes('Orchard'));
  check('w','Static hosting','Use a hydrated button from the static output without an application server.', '1,2,3',[initial,...counts].join(','));
  check('w','React rendering','Read the React counter before scripts and click it twice with @astrojs/react.', '1,2,3',[initial,...counts].join(','));
  const before=report.scriptResponses.filter(r=>r.phase==='product').length;
  const revealed=report.scriptResponses.filter(r=>r.phase==='reveal').length;
  check('w','Islands','Reveal a client:visible cart below the fold and interact without replacing the article heading.',
    'Pear box:true:3',heading+':'+same+':'+counts.at(-1));
  check('w','Partial hydration','Check for external cart code after scrolling into view and no external JS on the plain article.',
    true,before===0&&revealed>0&&report.scriptResponses.every(r=>r.phase!=='article'));
},{reveal:true});
import {changes,app,reserve} from './forms.mjs';
await changes({
 'astro.config.mjs':`import {defineConfig} from 'astro/config';
import react from '@astrojs/react';
import node from '@astrojs/node';
export default defineConfig({integrations:[react()],vite:{define:{__MARKET__:'"Orchard"'}},adapter:node({mode:'standalone'})})`,
 'src/actions/index.ts':`import {defineAction} from 'astro:actions';
import {z} from 'astro/zod';
export const server={reserve:defineAction({accept:'form',input:z.object({count:z.coerce.number().int().min(1)}),
 handler:({count})=>({message:'Reserved '+count})})}`,
 'src/pages/reserve.astro':`---
export const prerender=false;
import {actions} from 'astro:actions';
const result=Astro.getActionResult(actions.reserve);
---
<html><body><form method="POST" action={actions.reserve}><input name="count"/><button>Reserve</button></form>
<p role="status">{result?.data?.message}</p>
<script>
 import {actions} from 'astro:actions';
 const form=document.querySelector('form');
 form.addEventListener('submit',async e=>{
  e.preventDefault();const {data}=await actions.reserve(new FormData(form));
  document.querySelector('[role=status]').textContent=data.message;
 });
</script></body></html>`,
 'src/pages/api/stock.ts':"export const prerender=false;export function GET(){return Response.json({stock:4})}"
},async ()=>{
  build('dist','astro','build');
  await app(['dist/server/entry.mjs'],async (visit,get)=>{
    const noJS=await visit('/reserve');
    const post=await reserve(noJS,3);
    const message=await noJS.getByRole('status').innerText();
    check('ws','Server functions','Invoke an Astro defineAction order with a typed quantity.','Reserved 3',message);
    check('ws','Server-side form submission','Send a native browser POST to the on-demand order page.', '200:Reserved 3',post.status()+':'+message);
    check('w','Form handling','Render the posted result through Astro.getActionResult.', 'Reserved 3',message);
    const enabled=await visit('/reserve',true);
    await enabled.evaluate(()=>window.marketToken=41);
    await reserve(enabled,2);
    await enabled.getByText('Reserved 2',{exact:true}).waitFor();
    check('w','Progressive enhancement','Submit the same form without scripts and through a client action in the current page.',
      'Reserved 3/Reserved 2/41',[message,await enabled.getByRole('status').innerText(),await enabled.evaluate(()=>window.marketToken)].join('/'));
    check('ws','API routes','Request stock data through an on-demand TypeScript endpoint.',4,(await (await get('/api/stock')).json()).stock);
  });
});
