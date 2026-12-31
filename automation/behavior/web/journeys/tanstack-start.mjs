import {check,write,read,build,files} from './fixture.mjs';
write('vite.config.js',`import {tanstackStart} from '@tanstack/react-start/plugin/vite';
import react from '@vitejs/plugin-react';export default {plugins:[tanstackStart(),react()]}`);
write('src/router.tsx',`import {createRouter} from '@tanstack/react-router';import {routeTree} from './routeTree.gen';
export const getRouter=()=>createRouter({routeTree});`);
write('src/routes/__root.tsx',`import {createRootRoute,Outlet,HeadContent,Scripts} from '@tanstack/react-router';
export const Route=createRootRoute({component:()=> <html><head><HeadContent/></head><body><main>Market layout<Outlet/></main><Scripts/></body></html>});`);
import {hosted} from './host.mjs';
import {client} from './client.mjs';
write('src/routes/index.tsx',`import {createFileRoute,Link} from '@tanstack/react-router';
export const Route=createFileRoute('/')({component:()=> <Link to="/order" preload="intent">Reserve pears</Link>});`);
write('src/routes/cart.ts',`import {createFileRoute} from '@tanstack/react-router';
import {getCookie,deleteCookie} from '@tanstack/react-start/server';
export const Route=createFileRoute('/cart')({server:{handlers:{
 GET:()=>Response.json({qty:getCookie('reserve')||'empty'}),
 DELETE:()=>{deleteCookie('reserve',{path:'/'});return new Response(null,{status:204})}
}}});`);
write('src/routes/closed.tsx',`import {createFileRoute,redirect} from '@tanstack/react-router';
export const Route=createFileRoute('/closed')({beforeLoad:()=>{throw redirect({to:'/'})},component:()=> <p>Not available</p>});`);
write('src/routes/order.tsx',`import {createFileRoute} from '@tanstack/react-router';
import {useState} from 'react';
import {z} from 'zod';
import {createServerFn,createIsomorphicFn} from '@tanstack/react-start';
import {setCookie} from '@tanstack/react-start/server';
const side=createIsomorphicFn().server(()=>'kitchen').client(()=>'shop');
const stock=createServerFn().handler(()=>({name:'Pear box',side:side()}));
const orderSchema=z.preprocess((fields:FormData)=>({qty:fields.get('quantity')}),
 z.object({qty:z.coerce.number().int().min(1).max(4)}));
const order=createServerFn({method:'POST'}).validator(orderSchema).handler(({data})=>{ setCookie('reserve',String(data.qty),{path:'/'});
 return 'Reserved '+data.qty+' at '+side();
});
export const Route=createFileRoute('/order')({loader:()=>stock(),component:Order});
function Order(){
 const [msg,setMsg]=useState('');const item=Route.useLoaderData();
 return <main><h1>{item.name}</h1><b>{item.side}</b>
 <form onSubmit={async e=>{e.preventDefault();
  try{setMsg(await order({data:new FormData(e.currentTarget)})+' from '+side())}
  catch {setMsg('Order declined')}
 }}><input name="quantity"/><button>Order</button></form><p>{msg}</p></main>
}`);
build('dist','vite','build');
const {default:app}=await import('./dist/server/server.js');
await hosted({dir:'dist/client',handler:r=>app.fetch(r)},async origin=>client(origin,async (open,log)=>{
 const closed=await fetch(origin+'/closed',{headers:{accept:'text/html'},redirect:'manual'});
 check('w','Route guards','Redirect a closed route through beforeLoad.',true,
   closed.status>=300&&closed.status<400&&new URL(closed.headers.get('location'),origin).pathname==='/');
 const page=await open();
 await page.evaluate(()=>window.marketToken=31);
 const link=page.getByRole('link',{name:'Reserve pears'});
 const before=log.length;
 const ready=page.waitForResponse(r=>r.url().includes('/order-')&&r.url().endsWith('.js'));
 await link.hover();await ready;
 check('w','Route preloading','Observe the order module on link intent before changing pages.',true,new URL(page.url()).pathname==='/');
 await link.click();
 await page.getByText('Pear box').waitFor();
 check('w','Client routing','Follow an internal Link and preserve the current browser context.', '31:/order',
   await page.evaluate(()=>window.marketToken+':'+location.pathname));
 check('wt','Code splitting','Match a successful lazy browser response to a generated order route module.',
   true,log.slice(before).some(r=>r.path.includes('/order-')&&r.path.endsWith('.js')&&r.status===200));
 const place=async (n,text)=>{
   await page.locator('input').fill(String(n));
   await page.locator('button').click();await page.getByText(text,{exact:true}).waitFor();
 };
 const quantity=async()=> (await (await page.request.get(origin+'/cart')).json()).qty;
 await place(0,'Order declined');const rejected=await quantity();
 await place(3,'Reserved 3 at kitchen from shop');const saved=await quantity();
 check('ws','Schema validation','Use a Zod schema to reject zero items and accept three through the same form.',
   'empty/3',rejected+'/'+saved);
 check('ws','Server functions','Run the order handler through a browser call to createServerFn and read its response.',
   'Reserved 3 at kitchen from shop',await page.locator('p').innerText());
 check('ws','Server-side form submission','POST FormData to a server function and read its stored quantity.', '3',saved);
 check('wt','Environment functions','Compare createIsomorphicFn in a server loader and a browser submission.',
   'kitchen/shop',await page.locator('b').innerText()+'/'+(await page.locator('p').innerText()).split(' ').at(-1));
 const result=await page.request.delete(origin+'/cart');
 const cleared=await quantity();
 check('ws','API routes','Invoke method-specific GET and DELETE route handlers.',
   '3/204/empty',saved+'/'+result.status()+'/'+cleared);
 check('ws','Cookie management','Read a cookie set by a server function, delete it and check an independent request.',
   'empty/3/empty',[rejected,saved,cleared].join('/'));
}));
