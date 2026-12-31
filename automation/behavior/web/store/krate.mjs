import {check,build,write,read} from './fixture.mjs';
import {shop} from './browser.mjs';
write('krate.config.ts',"export default {site:{url:'https://example.org'}}");
write('src/pages/index.md','---\ntitle: Orchard notes\n---\n# Pear season\n\nPick pears before they soften.\n');
write('src/pages/pear.tsx',`import {useState} from 'react';
export default function Cart(){
 const [count,setCount]=useState(1);
 return <main><h1>Pear box</h1><span id="qty">{count}</span>
 <button onClick={()=>setCount(n=>n+1)}>Add pear</button></main>
}`);
build('dist','krate','build');
await shop('dist',async ({initial,heading,counts,same,text})=>{
  check('w','File-based pages','Request /pear/ as files with browser JavaScript disabled.','Pear box',heading);
  check('wt','Markdown pages','Check the title and body compiled from Markdown with YAML frontmatter.',true,
    read('dist/index.html').includes('Orchard notes')&&text.includes('Pick pears before they soften.'));
  check('w','State management','Click a useState cart twice and check the product heading keeps the same DOM node.',
    '1,2,3:true',[initial,...counts].join(',')+':'+same);
});
import {changes,app,reserve} from './forms.mjs';
await changes({
 'krate.config.ts':"export default {site:{url:'https://example.org'},content:{blog:{dir:'src/content/blog',schema:{title:'string',draft:'boolean'}}}}",
 'src/content/blog/summer.md':'---\ntitle: Pear season\ndraft: false\n---\nPick pears before they soften.\n',
 'src/content/blog/autumn.md':'---\ntitle: Unpublished apple note\ndraft: true\n---\nStore in a cool place.\n',
 'src/pages/news.tsx':`import {getCollection} from 'krate/content';
export default function News(){const posts=getCollection('blog').filter(p=>!p.data.draft);
 return <ul>{posts.map(p=><li>{p.data.title}</li>)}</ul>}`,
 'src/actions/reserve.ts':`"use server";
export async function order(fields:FormData){
 const count=Number(fields.get('count'));
 return {redirect:'/pear/?count='+count};
}`,
 'src/pages/reserve.tsx':`import {order} from '../actions/reserve';
export default function Reserve(){return <form action={order}><input name="count"/><button>Reserve</button></form>}`,
 'src/api/shop.ts':"export function GET(){return Response.json({stock:4})}"
},async ()=>{
  build('dist','krate','deploy','--target','node');
  const news=read('dist/news/index.html');
  check('wt','Content collections','Filter a draft from getCollection and check generated BlogData types.',true,
    news.includes('Pear season')&&!news.includes('Unpublished apple note')&&read('.krate/types/content.d.ts').includes('BlogData'));
  await app(['dist/.krate/server/server.mjs'],async (visit,get)=>{
    const noJS=await visit('/reserve/');
    const post=await reserve(noJS,3);
    await noJS.waitForURL('**/pear/?count=3');
    const path=new URL(noJS.url());
    check('ws','Server functions','Invoke a use server export and read the redirect it returns for a posted quantity.',
      '/pear/?count=3',path.pathname+path.search);
    check('ws','Server-side form submission','Submit the production form to its generated action URL and inspect the redirect.',
      true,new URL(post.url()).pathname.startsWith('/__krate/action/')&&post.status()===303);
    check('w','Form handling','Bind an imported action and forward a posted quantity to the destination.', '3',path.searchParams.get('count'));
    check('w','Progressive enhancement','Submit to a server action with JavaScript disabled and read the destination page.',
      '303:Pear box',post.status()+':'+await noJS.locator('h1').innerText());
    check('ws','API routes','Fetch a TypeScript GET endpoint from the Node deployment.',4,(await (await get('/api/shop')).json()).stock);
  });
});
