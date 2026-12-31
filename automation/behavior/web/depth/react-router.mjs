import {check,write,read,build,files,browser,hosted,types,cli,chunks} from './support.mjs';
import {createRequestHandler} from 'react-router';
write('vite.config.ts',`import {reactRouter} from '@react-router/dev/vite';export default {plugins:[reactRouter()]}`);
write('react-router.config.ts',`export default {serverBundles:({branch})=>branch.at(-1).id==='upload'?'orders':'pages'}`);
write('tsconfig.json',JSON.stringify({compilerOptions:{target:'es2022',module:'esnext',moduleResolution:'bundler',jsx:'react-jsx',strict:true,
 skipLibCheck:true,allowJs:true,rootDirs:['.','./.react-router/types']},include:['.react-router/types/**/*','destination.ts']}));
write('app/routes.ts',`import {index,route} from '@react-router/dev/routes';
export default [index('home.jsx'),route('fruit/:sku','product.jsx'),route('upload','upload.js')];`);
write('app/entry.server.jsx',`import {ServerRouter} from 'react-router';import {renderToReadableStream} from 'react-dom/server';
export default async function render(req,status,headers,context){
 const stream=await renderToReadableStream(<ServerRouter context={context} url={req.url}/>);
 headers.set('content-type','text/html');return new Response(stream,{status,headers});
}`);
write('app/root.jsx',`import {Outlet,Scripts,ScrollRestoration} from 'react-router';
export default function Root(){return <html><head><title>Fruit shop</title></head><body>
 <Outlet/><ScrollRestoration/><Scripts/></body></html>}`);
write('app/home.jsx',`import {Link,href} from 'react-router';
export default function Home(){return <main><h1>Shop home</h1><div style={{height:2000}}/><Link to={href('/fruit/:sku',{sku:'pear'})}>Open pear</Link></main>}`);
write('app/product.jsx',`import {Await,useLoaderData} from 'react-router';import {Suspense} from 'react';
export const middleware=[async(_,next)=>{const r=await next();r.headers.set('x-aisle','orchard');return r}];
export const headers=()=>({'cache-control':'private, max-age=10'});
export const loader=({params})=>({sku:params.sku,stock:new Promise(resolve=>setTimeout(()=>resolve('In stock'),350))});
export default function Product(){const {sku,stock}=useLoaderData();
 return <main><h1>{sku}</h1><Suspense fallback={<i>Checking availability</i>}><Await resolve={stock}>{label=><p>{label}</p>}</Await></Suspense></main>}`);
write('app/upload.js',`import {parseFormData} from '@remix-run/form-data-parser';
export async function action({request}){
 const form=await parseFormData(request,async file=>{const text=await file.text();return file.fieldName+':'+text});
 return Response.json({sku:form.get('sku'),note:form.get('note')});
}`);
const typed=cli('react-router',['typegen']);if(typed.code!==0)throw Error(typed.text);
const destination=param=>"import {href} from 'react-router';href('/fruit/:sku',{"+param+":'plum'});";
check('w','Typed links','Compare href with the expected SKU parameter and an incorrect parameter after route type generation.',true,
 types('destination.ts',destination('sku'),destination('other')));
build('build','react-router','build','--sourcemapClient','--sourcemapServer');
const server=files('build/server'),client=files('build/client');
check('t','Source maps','Generate both client and server maps and match the product route source.',true,
 [server,client].every((set,i)=>set.some(x=>x.endsWith('.js.map')&&read('build/'+(i?'client/':'server/')+x).includes('product.jsx'))));
const request=id=>import('./build/server/'+id+'/index.js').then(mod=>createRequestHandler(mod,'production'));
const pages=await request('pages'),orders=await request('orders');
const res=await pages(new Request('http://localhost/fruit/pear',{headers:{accept:'text/html'}}));
check('s','Request middleware','Add a shelf header after route processing in server middleware.', 'orchard',res.headers.get('x-aisle'));
check('s','Response headers','Read Cache-Control from the product route headers export.', 'private, max-age=10',res.headers.get('cache-control'));
check('ws','Streaming HTML','Observe the pending state in the first response fragment and the resolved loader value later.',true,
 await chunks(res,'Checking availability','In stock'));
const form=new FormData();form.set('sku','pear');form.set('note',new File(['ripe pears'],'order.txt'));
const upload=await orders(new Request('http://localhost/upload',{method:'POST',body:form}));
const data=await upload.json();
check('t','Server-side build','Dispatch a product route and an order route from separate serverBundles outputs.',true,
 res.ok&&upload.ok&&data.sku==='pear'&&server.includes('orders/index.js')&&server.includes('pages/index.js'));
check('w','File uploads','Pass file content through a route action using @remix-run/form-data-parser.', 'note:ripe pears',data.note);
check('s','Multipart form parsing','Parse a text field alongside the uploaded order file with @remix-run/form-data-parser.', 'pear/note:ripe pears',data.sku+'/'+data.note);
write('react-router.config.ts','export default {ssr:false}');
write('app/routes.ts',`import {index,route} from '@react-router/dev/routes';export default [index('home.jsx'),route('fruit/:sku','product.jsx')];`);
write('app/product.jsx',`import {useParams} from 'react-router';export default function Product(){return <h1>{useParams().sku}</h1>}`);
build('build','react-router','build');
await hosted({dir:'build/client',fallback:'index.html'},origin=>browser(origin,async open=>{
 const deep=await open('/fruit/plum');
 check('wt','Static hosting','Open a direct product URL on a file-only server with an index fallback.', 'plum',await deep.locator('h1').innerText());
 check('wt','Single-page app mode','Build with ssr disabled and load a product route from its browser shell.',true,
  read('build/client/index.html').includes('"isSpaMode":true')&&!read('build/client/index.html').includes('plum')&&await deep.locator('h1').innerText()==='plum');
 const page=await open('/');
 const before=await page.evaluate(()=>{window.shop=77;scrollTo(0,document.body.scrollHeight);return scrollY});
 await page.locator('a').click();await page.getByText('pear',{exact:true}).waitFor();
 check('w','Client routing','Activate a product link and preserve the same JavaScript document.', '77:/fruit/pear',await page.evaluate(()=>window.shop+':'+location.pathname));
 const top=await page.evaluate(()=>scrollY);await page.goBack();await page.locator('a').waitFor();
 await page.waitForFunction(()=>scrollY>0);
 check('w','Scroll restoration','Navigate from the bottom of a long page and restore the previous position on back.',true,
 before>0&&top===0&&await page.evaluate(()=>scrollY)===before);
}));
