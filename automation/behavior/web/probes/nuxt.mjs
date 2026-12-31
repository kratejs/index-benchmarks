import {check,write,read,build,files,serve} from './fixture.mjs';
write('nuxt.config.ts',`export default defineNuxtConfig({
 compatibilityDate:'2026-12-01',telemetry:false,devtools:{enabled:false},
 routeRules:{'/old':{redirect:'/fruit/pear'}},nitro:{prerender:{crawlLinks:false,routes:['/']}}
});`);
write('app/app.vue','<template><NuxtLayout><NuxtPage/></NuxtLayout></template>');
write('app/layouts/default.vue','<template><main>Orchard layout<slot /></main></template>');
write('app/pages/index.vue','<template><h1>Orchard entrance</h1></template>');
write('app/pages/fruit/[sku].vue',`<script setup>
const route=useRoute()
const selected=useState('selection',()=>route.params.sku)
const {data}=await useFetch('/api/stock/'+selected.value)
useHead({title:'Market '+selected.value})
</script>
<template><h2 :class="$style.product">{{ data?.sku }}</h2></template>
<style scoped>h2{font-weight:bold}</style><style module>.product{color:navy}</style>`);
write('server/middleware/region.ts',`import {defineHandler} from 'nuxt/server';
export default defineHandler(event=>{event.context.market=event.req.headers.get('x-shop') || 'local'})`);
write('server/api/stock/[sku].ts',`import {defineHandler,getRouterParam,getQuery,getCookie,setResponseStatus,readBody} from 'nuxt/server';
export default defineHandler(async event=>{
 event.res.headers.set('x-market',event.context.market);
 if(event.req.method==='POST'){setResponseStatus(event,201);return await readBody(event)}
 return {sku:getRouterParam(event,'sku'),cart:getCookie(event,'cart'),q:getQuery(event).q}
})`);
write('server/routes/status.ts',`import {defineHandler} from 'nuxt/server';export default defineHandler(()=>({stock:9}))`);
build('.output','nuxt','build');
const index=read('.output/public/index.html');
check('t','Build CLI','Run nuxt build with a prerendered home page.',true,index.includes('Orchard entrance'));
check('t','Page generation','Inspect the explicitly prerendered index document.',true,index.includes('<h1>Orchard entrance</h1>'));
check('t','Server-side build','Check that production output contains the server entry and chunks.',true,files('.output/server').includes('index.mjs')&&files('.output/server').some(p=>p.startsWith('chunks/')));
await serve(['.output/server/index.mjs'],async get=>{
 const page=async key=>(await get('/fruit/'+key)).text();
 const first=await page('pear'), second=await page('plum');
 check('ws','Server rendering','Inspect two request-specific server-rendered pages.',true,first.includes('>pear</h2>')&&second.includes('>plum</h2>'));
 check('w','Page data loading','Read the product name fetched by useFetch during page rendering.',true,first.includes('>pear</h2>'));
 check('w','File-based pages','Resolve the dynamic page under app/pages/fruit.',true,first.includes('<h2'));
 check('w','Shared layouts','Check the shared layout on home and product pages.',true,index.includes('Orchard layout')&&first.includes('Orchard layout'));
 check('w','Metadata generation','Render the dynamic useHead title.',true,first.includes('<title>Market pear</title>'));
 check('w','Scoped styles','Inspect the product heading for a scoped style marker.',true,/<h2[^>]*data-v-/.test(first));
 check('w','Auto-imports','Run a page that uses useRoute and useHead without imports.',true,second.includes('<title>Market plum</title>'));
 const r=await get('/api/stock/fig?q=a%2Bb+jam',{headers:{'x-shop':'west',cookie:'cart=plum'}});
 const item=await r.json();
 check('s','Request cookies','Read a cart cookie through getCookie.', 'plum',item.cart);
 check('s','Query decoding','Decode an escaped plus sign and space with getQuery.', 'a+b jam',item.q);
 check('s','Route parameters','Read the dynamic segment through getRouterParam.', 'fig',item.sku);
 check('s','Request middleware','Propagate a header through server middleware.', 'west',r.headers.get('x-market'));
 check('s','Request context','Compare context values between separate requests.', 'west/local',r.headers.get('x-market')+'/'+(await get('/api/stock/kiwi')).headers.get('x-market'));
 check('s','JSON response helper','Read the JSON media type when a server handler returns an object.', 'application/json',r.headers.get('content-type').split(';')[0]);
 check('s','Server route handling','Serve a JSON route outside the API prefix.',9,(await (await get('/status')).json()).stock);
 const moved=await get('/old');
 check('ws','Server-side redirects','Read the location supplied by a redirect rule.','/fruit/pear',moved.headers.get('location'));
 const post=(body,headers)=>get('/api/stock/fig',{body,method:'POST',headers});
 const saved=await post('{"name":"plum"}',{'content-type':'application/json'});
 check('s','Custom status codes','Set a POST response status with setResponseStatus.',201,saved.status);
 check('s','JSON request binding','Read a JSON name using readBody.', 'plum',(await saved.json()).name);
 const form=await post(new URLSearchParams({name:'red pear'}));
 check('s','URL-encoded forms','Read an encoded field with readBody.', 'red pear',(await form.json()).name);
});
