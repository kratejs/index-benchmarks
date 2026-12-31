import {check,write,read,build,files} from './fixture.mjs';
write('vite.config.js',`import {solidStart} from '@solidjs/start/config';
export default {plugins:[solidStart({middleware:'./src/middleware.js'})]}`);
write('src/middleware.js',`import {createMiddleware} from '@solidjs/start/middleware';import {getRequestEvent} from 'solid-js/web';
export default createMiddleware([async(event,next)=>{
 getRequestEvent().locals.market=event.req.headers.get('x-region') || 'local';
 const reply=await next();event.res.headers.set('x-shop','east');return reply;
}]);`);
write('src/app.jsx',`import {Router} from '@solidjs/router';import {Suspense} from 'solid-js';
import {FileRoutes} from '@solidjs/start/router';
export default function App(){return <Router root={p=><Suspense>{p.children}</Suspense>}><FileRoutes/></Router>}`);
write('src/entry-client.jsx',`import {mount,StartClient} from '@solidjs/start/client';
mount(()=> <StartClient/>,document.getElementById('app'));`);
write('src/entry-server.jsx',`import {createHandler,StartServer} from '@solidjs/start/server';
export default createHandler(()=> <StartServer document={p=><html><head>{p.assets}</head><body><div id="app">{p.children}</div>{p.scripts}</body></html>}/>);`);
import {hosted} from './host.mjs';
import {client} from './client.mjs';
write('src/routes/index.jsx',`import {A} from '@solidjs/router';
export default function Market(){return <main><A href="/order">Reserve pears</A></main>}`);
write('src/routes/api/cart.js',`import {getCookie} from '@solidjs/start/http';
export function GET(){return Response.json({count:getCookie('cart')||'empty'})}`);
write('src/routes/order.jsx',`import {action,query,createAsync,useSubmission} from '@solidjs/router';
import {setCookie} from '@solidjs/start/http';
const stock=query(async()=>{'use server';return {name:'Pear box',count:4}},'stock');
const place=action(async fields=>{
 'use server';
 const n=Number(fields.get('quantity'));
 setCookie('cart',String(n),{path:'/'});
 return 'Reserved '+n;
},'reserve');
export const route={preload:()=>stock()};
export default function Order(){
 const data=createAsync(()=>stock());
 const submission=useSubmission(place);
 return <main><h1>{data()?.name}</h1><p>{data()?.count} in stock</p>
 <form action={place} method="post"><input name="quantity"/><button>Reserve</button></form>
 <output>{submission.result}</output></main>
}`);
build('dist','vite','build');
const {default:app}=await import('./dist/server/entry-server.js');
await hosted({dir:'dist/client',handler:r=>app.fetch(r)},async origin=>client(origin,async (open,log)=>{
 const qty=async page=>(await (await page.request.get(origin+'/api/cart')).json()).count;
 const disabled=await open('/order',{javaScriptEnabled:false});
 check('ws','Page data loading','Supply a stock count from a server-only Solid Router query to createAsync.',
   '4 in stock',await disabled.locator('p').innerText());
 const first=await qty(disabled);
 const post=async (page,amount)=>{
   await page.locator('input').fill(String(amount));
   const sent=page.waitForResponse(r=>r.request().method()==='POST');
   await page.locator('button').click();await sent;
 };
 await post(disabled,3);
 const native=await qty(disabled);
 const page=await open();
 await page.evaluate(()=>window.marketToken=41);
 const before=log.length;
 await page.getByRole('link',{name:'Reserve pears'}).click();
 await page.getByRole('heading',{name:'Pear box'}).waitFor();
 check('w','Client routing','Follow an A link to a file route without replacing the browser context.',
   '41:/order',await page.evaluate(()=>window.marketToken+':'+location.pathname));
 check('wt','Lazy chunks','Load the order route JavaScript only after navigating from the market.',true,
   log.slice(before).some(r=>r.path.includes('/order-')&&r.path.endsWith('.js')&&r.status===200));
 await post(page,2);await page.getByText('Reserved 2',{exact:true}).waitFor();
 const saved=await qty(page);
 check('w','Form handling','Read useSubmission after a named Solid Router action runs.', 'Reserved 2',await page.locator('output').innerText());
 check('ws','Server functions','Post an order to a use server function and read the cookie from a separate API request.', '2',saved);
 check('t','Server function transforms','Execute the generated browser proxy and read the returned value from a production action.',
   true,await page.locator('output').innerText()==='Reserved 2'&&await page.evaluate(()=>window.marketToken===41));
 check('ws','Server-side form submission','Bind a use server action and submit a quantity with scripts disabled.','3',native);
 check('w','Progressive enhancement','Compare a native POST with the hydrated action on a separate browser page.',
   '3/2/41',[native,saved,await page.evaluate(()=>window.marketToken)].join('/'));
 check('ws','API routes','Read stock from a named GET export in src/routes/api.', 'empty/2',first+'/'+saved);
 check('ws','Server route handling','Read JSON for a cart and HTML for the ordering page in the same file route tree.',
   '2/Pear box',saved+'/'+await page.locator('h1').innerText());
 check('ws','Cookie management','Set two cookie values from separate sessions and read both independently with getCookie.',
   '3/2/3',[native,saved,await qty(disabled)].join('/'));
}));
