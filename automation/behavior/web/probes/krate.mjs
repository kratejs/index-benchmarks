import {check,write,read,build,files,serve} from './fixture.mjs';
import {readFileSync} from 'node:fs';
import {gunzipSync,brotliDecompressSync} from 'node:zlib';
write('krate.config.ts',`export default {
 site:{url:'https://example.org'},sourcemap:true,minify:true,
 redirects:[{source:'/old',destination:'/fruit/pear',statusCode:303}],
 rewrites:[{source:'/inventory/:sku',destination:'/api/stock/:sku'}]
};`);
write('src/pages/index.tsx',`export const metadata={title:'Fresh Market'};
export default function Page(){return <h1>Orchard homepage</h1>}`);
write('src/pages/fruit/_layout.tsx',`export default function Layout({children}){return <section>Fruit aisle{children}</section>}`);
write('src/pages/fruit/[sku].tsx',`export function generateStaticParams(){return [{sku:'pear'},{sku:'plum'}]}
export default function Page({params}){return <h1>{params.sku}</h1>}`);
write('src/pages/(info)/guide.tsx',`import styles from './Fruit.module.css';
export default function Guide(){return <div className={styles.fruit}>Guide: ${'pears are fruit '.repeat(185)}</div>}`);
write('src/pages/(info)/Fruit.module.css','.fruit { color: navy; }');
write('src/pages/sitemap.ts',`export default function sitemap(){return [{url:'https://example.org/fruit/pear'}]}`);
write('public/receipt.txt','order-007');
write('middleware.ts',`export function middleware(request) {
 if(new URL(request.url).pathname==='/about-store') return new Response('East Store',{headers:{'x-region':'east'}});
}`);
write('src/api/stock/[sku].ts',`export async function GET(request,context) {
 return Response.json({sku:context.params.sku,q:new URL(request.url).searchParams.get('q')},{status:202});
}
export async function POST(request){
 if(request.headers.get('content-type').includes('application/json'))return Response.json({name:(await request.json()).name});
 const form=await request.formData();return Response.json({name:form.get('name')});
}`);
build('dist','krate','deploy','--target','node');
const page=path=>read('dist/'+path+'/index.html');
const home=read('dist/index.html');
check('t','Build CLI','Produce a home page through the Node deployment build.',true,home.includes('Orchard homepage'));
check('t','JSX transforms','Inspect the HTML produced from an exported TSX function.',true,home.includes('<h1>Orchard homepage</h1>'));
check('w','Metadata generation','Inspect the title generated from the metadata export.',true,home.includes('<title>Fresh Market</title>'));
const guide=page('guide');
check('w','Route groups','Resolve the grouped info page without a URL prefix.',true,guide.includes('Guide:'));
check('wt','Static HTML export','Read generated HTML for two products directly from disk.',true,page('fruit/pear').includes('pear')&&page('fruit/plum').includes('plum'));
check('w','Nested routes','Check the nested layout marker on the product page.',true,page('fruit/pear').includes('Fruit aisle'));
check('t','Page generation','Check that generateStaticParams created a separate file for each key.',2,files('dist/fruit').filter(x=>/^(pear|plum)\/index.html$/.test(x)).length);
check('wt','Sitemap generation','Read the generated sitemap XML.',true,read('dist/sitemap.xml').includes('https://example.org/fruit/pear'));
check('t','Asset compression','Decode Brotli and gzip copies and compare with the original HTML.',true,
  gunzipSync(readFileSync('dist/guide/index.html.gz')).toString()===guide &&
  brotliDecompressSync(readFileSync('dist/guide/index.html.br')).toString()===guide);
const cls=guide.match(/class="?([^" >]+)"?/)?.[1];
const css=files('dist').filter(x=>x.endsWith('.css')).map(x=>read('dist/'+x)).join('');
check('wt','CSS modules','Look up a rewritten component class in the emitted CSS.',true,Boolean(cls&&cls!=='fruit'&&css.includes('.'+cls)));
await serve(['dist/.krate/server/server.mjs'],async get=>{
 const path='/api/stock/pear';
 const res=await get(path+'?q=a%2Bb+jam');
 const data=await res.json();
 check('s','Node request adapter','Read the API through the generated Node entry.', 'pear',data.sku);
 check('s','Custom status codes','Return a configured 202 status.',202,res.status);
 check('s','JSON response helper','Read the media type of a Response.json result.', 'application/json',res.headers.get('content-type').split(';')[0]);
 check('s','Route parameters','Compare two bracketed API route parameters.', 'pear/plum',data.sku+'/'+(await (await get('/api/stock/plum')).json()).sku);
 check('s','Static file serving','Fetch a text file copied from public.', 'order-007',await (await get('/receipt.txt')).text());
 const head=await get(path,{method:'HEAD'});
 check('s','HEAD requests','Request the GET-only route with HEAD.', '202:0',head.status+':'+(await head.text()).length);
 const post=async (body,headers)=>(await get(path,{method:'POST',body,headers})).json();
 check('s','JSON request binding','Decode a JSON POST body.', 'orange',(await post('{"name":"orange"}',{'content-type':'application/json'})).name);
 check('s','URL-encoded forms','Read a form field with spaces.', 'red pear',(await post(new URLSearchParams({name:'red pear'}))).name);
 const multipart=new FormData();multipart.set('name','plum');
 check('s','Multipart form parsing','Parse a text field in a multipart request.', 'plum',(await post(multipart)).name);
 const about=await get('/about-store');
 check('s','Request middleware','Return a response before the page handler.', 'East Store',await about.text());
 check('s','Response headers','Set an application-defined header from middleware.', 'east',about.headers.get('x-region'));
 const moved=await get('/old');
 check('ws','Server-side redirects','Request an explicit redirect rule with a custom status.',303,moved.status);
 check('s','URL rewrites','Resolve a dynamic product ID through an alias to the API.', 'fig',(await (await get('/inventory/fig')).json()).sku);
});
