import {check,write,read,build,serve} from './fixture.mjs';
write('next.config.mjs',`export default {distDir:'market-build',async redirects(){return [{source:'/moved',destination:'/fruit/pear',permanent:false}]},
async rewrites(){return [{source:'/catalog/:sku',destination:'/api/fruit/:sku'}]}};`);
write('app/layout.jsx',`export default function Root({children}){return <html><body><section>Market{children}</section></body></html>}`);
write('app/page.jsx',`export default function Page(){return <h1>Home</h1>}`);
write('app/(market)/fruit/[sku]/page.jsx',`export const metadata={title:'Fresh fruit'};
export default async function Page({params,searchParams}){const {sku}=await params;const {guest}=await searchParams;
return <h2>{guest+' chose '+sku}</h2>}`);
write('app/sitemap.js',`export default function sitemap(){return [{url:'https://example.org/fruit/pear'}]}`);
write('app/api/fruit/[sku]/route.js',`export async function GET(req,{params}){
 const {sku}=await params;
 return Response.json({sku,q:req.nextUrl.searchParams.get('q'),cart:req.cookies.get('cart')?.value},{status:202, headers:{'x-sku':sku}});
}
export function HEAD(){return new Response(null,{status:204,headers:{'x-amount':'8'}})}
export async function POST(req){
 if(req.headers.get('content-type').includes('json'))return Response.json({name:(await req.json()).name});
 const form=await req.formData();
 return Response.json({name:form.get('name'),file:await form.get('file')?.text()});
}
export function OPTIONS(){return new Response(null,{status:204,headers:{'Access-Control-Allow-Methods':'POST','Access-Control-Allow-Origin':'http://localhost:3001'}})}`);
build('market-build','next','build');
check('t','Build CLI','Run next build and inspect its fresh build identifier.',true,read('market-build/BUILD_ID').trim().length>0);
check('t','Custom output directory','Read the root page from the configured distDir.',true,read('market-build/server/app/index.html').includes('Home'));
await serve(['node_modules/next/dist/bin/next','start','-H','127.0.0.1','-p','%PORT%'],async get=>{
  const html=await (await get('/fruit/pear?guest=Mara')).text();
  const other=await (await get('/fruit/plum?guest=Jane')).text();
  check('ws','Server rendering','Request two products with different visitor names and inspect raw HTML.',true,html.includes('<h2>Mara chose pear</h2>')&&other.includes('<h2>Jane chose plum</h2>'));
  check('w','Route groups','Request a grouped page without the parenthesised directory in its URL.',true,html.includes('Mara chose pear'));
  check('w','Nested routes','Check for both the root layout and the product page.',true,html.includes('<section>Market')&&html.includes('<h2>Mara chose pear'));
  check('w','Metadata generation','Render the page metadata as a title.',true,html.includes('<title>Fresh fruit</title>'));
  check('wt','Sitemap generation','Fetch the generated sitemap from the metadata route.',true,(await (await get('/sitemap.xml')).text()).includes('<loc>https://example.org/fruit/pear</loc>'));
  const moved=await get('/moved');
  check('ws','Server-side redirects','Read a configured temporary redirect.', '307:/fruit/pear',moved.status+':'+moved.headers.get('location'));
  const api='/api/fruit/pear';
  const r=await get(api+'?q=a%2Bb+pie',{headers:{cookie:'cart=plum'}});
  const item=await r.json();
  check('s','Route parameters','Read a bracketed route segment from the handler context.','pear',item.sku);
  check('s','Query decoding','Read nextUrl.searchParams for escaped plus and space.','a+b pie',item.q);
  check('s','Request cookies','Read the incoming cart cookie through NextRequest.','plum',item.cart);
  check('s','Custom status codes','Return a 202 status from a GET handler.',202,r.status);
  check('s','Response headers','Read an application header from a route handler.','pear',r.headers.get('x-sku'));
  check('s','JSON response helper','Verify the Response.json content type.','application/json',r.headers.get('content-type').split(';')[0]);
  check('s','URL rewrites','Request the alias and inspect the rewritten dynamic parameter.','cherry',(await (await get('/catalog/cherry')).json()).sku);
  const head=await get(api,{method:'HEAD'});
  check('s','HEAD requests','Use an explicit HEAD export and read its header.','204:8',head.status+':'+head.headers.get('x-amount'));
  const preflight=await get(api,{method:'OPTIONS',headers:{origin:'http://localhost:3001','access-control-request-method':'POST'}});
  check('s','CORS preflight','Request an application-defined OPTIONS policy.','204:POST',preflight.status+':'+preflight.headers.get('access-control-allow-methods'));
  const post=async (body,headers)=>(await get(api,{method:'POST',body,headers})).json();
  check('s','JSON request binding','Parse JSON through a dynamic POST route.','fig',(await post('{"name":"fig"}',{'content-type':'application/json'})).name);
  check('s','URL-encoded forms','Parse an encoded field through request.formData.','red pear',(await post(new URLSearchParams({name:'red pear'}))).name);
  const form=new FormData();form.set('file',new File(['note-2'],'item.txt'));
  check('s','Multipart form parsing','Read file content from a multipart POST.','note-2',(await post(form)).file);
});
