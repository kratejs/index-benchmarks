import {check,write,read,build,files,serve} from './fixture.mjs';
write('vite.config.js',`import {sveltekit} from '@sveltejs/kit/vite';
import adapter from '@sveltejs/adapter-node';
export default {plugins:[sveltekit({adapter:adapter({precompress:false})})]}`);
write('src/app.html','<!doctype html><html lang="en"><head>%sveltekit.head%</head><body><div>%sveltekit.body%</div></body></html>');
write('src/routes/+page.svelte','<h1>Orchard home</h1>');
write('src/routes/+page.js','export const prerender=true;');
write('src/routes/(market)/fruit/+layout.svelte','<script>let {children}=$props();</script><section>Market layout{@render children()}</section>');
write('src/routes/(market)/fruit/[sku]/+page.svelte',`<script>let {data,form}=$props();</script>
<svelte:head><title>Item {data.item}</title></svelte:head>
<h1>{data.item}</h1><form method="POST"><input name="order"/><button>Send</button></form>
{#if form}<b>{form.saved}</b>{/if}`);
write('src/routes/(market)/fruit/[sku]/+page.server.js',`export function load({params,cookies,setHeaders}){
 setHeaders({'x-sku':params.sku}); return {item:params.sku+' for '+(cookies.get('shop')||'guest')};
}
export const actions={default:async ({request})=>({saved:(await request.formData()).get('order')})};`);
write('src/routes/old/+page.server.js',`import {redirect} from '@sveltejs/kit';export function load(){redirect(303,'/fruit/pear')}`);
write('src/routes/api/[id=digits]/+server.js',`import {json} from '@sveltejs/kit';export function GET({params,locals}){return json({id:params.id,region:locals.region},{status:202})}`);
write('src/params.js',`import {defineParams} from '@sveltejs/kit/params';export const params=defineParams({digits:value=>/^[0-9]+$/.test(value)?value:undefined});`);
write('src/hooks.server.js',`export async function handle({event,resolve}){event.locals.region=event.request.headers.get('x-market')||'local';return resolve(event)}`);
build('build','vite','build');
check('t','Vite integration','Use the SvelteKit Vite plugin to build the server entry.',true,files('build').includes('index.js'));
check('t','Page generation','Prerender an explicitly selected home page.',true,read('build/prerendered/index.html').includes('Orchard home'));
await serve(['build/index.js'], async (get,origin)=>{
 const path='/fruit/pear';
 const res=await get(path,{headers:{cookie:'shop=Mara'}});
 const page=await res.text();
 const other=await (await get('/fruit/plum')).text();
 check('s','Request cookies','Read the visitor cookie inside a server loader.',true,page.includes('pear for Mara'));
 check('s','Response headers','Use setHeaders from a page loader.','pear',res.headers.get('x-sku'));
 check('ws','Server rendering','Read distinct HTML responses for different products.',true,page.includes('pear for Mara')&&other.includes('plum for guest'));
 check('ws','Page data loading','Render a loader result combining a path parameter with a cookie.',true,page.includes('<h1>pear for Mara</h1>'));
 check('w','Nested routes','Render the parent layout and child page together.',true,other.includes('Market layout')&&other.includes('plum for guest'));
 check('w','Route groups','Request a grouped page without the parenthesised directory.',200,res.status);
 check('w','Metadata generation','Read the title supplied through svelte:head.',true,page.includes('Item pear for Mara'));
 const form=await get(path,{method:'POST',headers:{origin,accept:'text/html'},body:new URLSearchParams({order:'Jam 3'})});
 const saved=await form.text();
 check('ws','Server-side form submission','Send a native form POST to the default page action.',true,saved.includes('<b>Jam 3</b>'));
 check('w','Form handling','Render an HTML form and show the submitted order without browser JavaScript.',true,page.includes('<form')&&saved.includes('Jam 3'));
 const api=await get('/api/52',{headers:{'x-market':'east'}});
 const item=await api.json();
 check('s','Node deployment adapter','Run the generated Node entry and dispatch a dynamic endpoint.', '52',item.id);
 check('s','Request middleware','Pass a request header through handle and locals.', 'east',item.region);
 check('s','JSON response helper','Inspect the SvelteKit json helper content type.', 'application/json',api.headers.get('content-type').split(';')[0]);
 check('s','Custom status codes','Set an explicit status on a JSON endpoint.',202,api.status);
 check('ws','Route constraints','Accept a numerical path segment and reject letters.', '202/404',api.status+'/'+(await get('/api/no')).status);
 const head=await get('/api/52',{method:'HEAD'});
 check('s','HEAD requests','Dispatch HEAD to an endpoint with a GET export.', '202:0',head.status+':'+(await head.text()).length);
 const moved=await get('/old');
 check('ws','Server-side redirects','Redirect from the page loader with an explicit status.', '303:/fruit/pear',moved.status+':'+moved.headers.get('location'));
});
