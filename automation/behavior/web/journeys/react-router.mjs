import {check,build,write,files,read} from './fixture.mjs';
import {createRequestHandler} from 'react-router';
import {hosted} from './host.mjs';
import {client} from './client.mjs';
write('vite.config.ts',`import {reactRouter} from '@react-router/dev/vite';
export default {plugins:[reactRouter()]}`);
write('react-router.config.ts',"export default {prerender:['/','/guide']}");
write('app/routes.ts',`import {flatRoutes} from '@react-router/fs-routes';
export default flatRoutes();`);
write('app/entry.server.jsx',`import {ServerRouter} from 'react-router';import {renderToReadableStream} from 'react-dom/server';
export default async function order(req,status,headers,context){
 const body=await renderToReadableStream(<ServerRouter context={context} url={req.url}/>);
 headers.set('Content-Type','text/html');
 return new Response(body,{status,headers});
}`);
write('app/root.jsx',`import {Outlet,Links,Meta,Scripts} from 'react-router';
export default function Root(){return <html><head><Meta/><Links/></head><body><Outlet/><Scripts/></body></html>}`);
write('app/routes/_index.jsx',`import {Link} from 'react-router';
export default function Market(){return <main><h1>Market</h1><Link to="/order" prefetch="intent">Order</Link></main>}`);
write('app/routes/guide.jsx',`import {useLoaderData} from 'react-router';
export function loader(){return {title:'Pear season'}}
export default function Guide(){return <h1>{useLoaderData().title}</h1>}`);
write('app/routes/stock.jsx',"export function loader(){return {quantity:4}}");
write('app/routes/broken.jsx',`export function loader(){throw new Response('missing',{status:404})}
export default function Missing(){return null}
export function ErrorBoundary(){return <h1>Product unavailable</h1>}`);
write('app/routes/order.jsx',`import {Form,useActionData,useFetcher,useNavigation,useBlocker,Link} from 'react-router';
import {useState} from 'react';
export function meta(){return [{title:'Order pears'}]}
export async function action({request}){return {count:(await request.formData()).get('count')}}
export default function Order(){
 const saved=useActionData();const nav=useNavigation();const stock=useFetcher();
 const [dirty,setDirty]=useState(false);const blocker=useBlocker(dirty);
 return <main><h1>Order pears</h1>
 <Form method="post"><input name="count"/><button>Reserve</button></Form>
 <p role="status">{saved?'Reserved '+saved.count:''}</p>
 <span>{nav.state}</span><b>{nav.formData?'Pending '+nav.formData.get('count'):''}</b>
 <button onClick={()=>stock.load('/stock')}>Check stock</button>
 <output id="stock">{stock.data?.quantity}</output>
 <button onClick={()=>setDirty(true)}>Edit draft</button>
 <Link to="/guide">Guide</Link>{blocker.state==='blocked'&&<strong>Save draft first</strong>}
 </main>
}`);
build('build','react-router','build');
const index=read('build/client/index.html');
const guide=read('build/client/guide/index.html');
check('t','Build CLI','Generate both the client HTML and a server entry using react-router build.',true,
 index.includes('Market')&&files('build/server').includes('index.js'));
check('wt','Static HTML export','Inspect prerendered HTML and navigation data for the selected guide.',
 true,guide.includes('Pear season')&&files('build/client').includes('guide.data'));
check('t','Page generation','Prerender an explicit list containing both the home page and article.',true,
 index.includes('Market')&&guide.includes('Pear season'));
check('t','Vite integration','Produce Vite browser bundles for file-system routes.',true,files('build/client/assets').some(s=>s.endsWith('.js')));
const app=createRequestHandler(await import('./build/server/index.js'),'production');
await hosted({dir:'build/client',handler:app},async origin=>client(origin,async (open,log)=>{
  const broken=await fetch(origin+'/broken',{headers:{accept:'text/html'}});
  check('w','Error boundaries','Render a custom boundary for a loader that throws a 404 response.',
    true,broken.status===404&&(await broken.text()).includes('Product unavailable'));
  const disabled=await open('/order',{javaScriptEnabled:false});
  check('wt','File-based pages','Route /order to the order.jsx file via flatRoutes without a browser script.','Order pears',
    await disabled.locator('h1').innerText());
  check('w','Metadata generation','Read a title from route meta and the root Meta component.','Order pears',await disabled.title());
  await disabled.locator('input').fill('2');
  await disabled.getByRole('button',{name:'Reserve'}).click();
  const submitted=await disabled.locator('p').innerText();
  const page=await open();
  await page.evaluate(()=>window.marketToken=9);
  const link=page.getByRole('link',{name:'Order'});
  const before=log.length;
  await link.hover();
  await page.locator('link[rel="modulepreload"][href*="/order-"]').first().waitFor({state:'attached'});
  check('w','Link prefetch','Hover Link prefetch intent and look for the target module link before clicking.',
    true,new URL(page.url()).pathname==='/'&&await page.locator('link[rel="modulepreload"][href*="/order-"]').count()>0);
  await link.click();await page.locator('input').waitFor();
  check('wt','Code splitting','Inspect the separate browser module for the order route during hover or navigation.',
    true,log.slice(before).some(r=>r.path.includes('/order-')&&r.path.endsWith('.js')&&r.status===200));
  let release;const held=new Promise(resolve=>release=resolve);
  await page.route('**/order.data*',async route=>{if(route.request().method()==='POST')await held;await route.continue()});
  await page.locator('input').fill('3');
  try {
    await page.getByRole('button',{name:'Reserve'}).click();
    await page.getByText('Pending 3',{exact:true}).waitFor();
    check('w','Loading states','Hold a form POST and read useNavigation while it is pending.', 'submitting',await page.locator('span').innerText());
    check('w','Optimistic updates','Read the proposed quantity from pending form data before the action receives it.', 'Pending 3',await page.locator('b').innerText());
  } finally {release();}
  await page.getByText('Reserved 3',{exact:true}).waitFor();
  check('w','Form handling','Submit Form to the order action and display the posted quantity.', 'Reserved 3',await page.locator('p').innerText());
  check('w','Progressive enhancement','Compare native and hydrated form submissions and check that the hydrated document persists.',
    'Reserved 2/Reserved 3/9',[submitted,await page.locator('p').innerText(),await page.evaluate(()=>window.marketToken)].join('/'));
  await page.getByRole('button',{name:'Check stock'}).click();await page.getByText('4',{exact:true}).waitFor();
  check('w','Background data loading','Load a second route through useFetcher and stay on the order page.',
    '4:/order',await page.locator('#stock').innerText()+':'+new URL(page.url()).pathname);
  await page.getByRole('button',{name:'Edit draft'}).click();await page.getByRole('link',{name:'Guide'}).click();
  await page.getByText('Save draft first').waitFor();
  check('w','Navigation cancellation','Block navigation away from an edited order with useBlocker.', '/order',new URL(page.url()).pathname);
}));
