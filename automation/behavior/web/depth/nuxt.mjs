import {write,read,check,files,build,serve,browser} from './support.mjs';
write('nuxt.config.ts',`import {fileURLToPath} from 'node:url';
export default defineNuxtConfig({
 compatibilityDate:'2026-12-01',telemetry:false,devtools:{enabled:false},
 runtimeConfig:{store:'main',public:{region:'default'}},
 alias:{'@catalogue':fileURLToPath(new URL('./catalogue.js',import.meta.url))},
 app:{baseURL:'/market/'},sourcemap:{client:true,server:false},
 vite:{define:{__FRUIT__:'"Orchard shelf"'}},
 modules:[function stock(_,nuxt){nuxt.hook('vite:extendConfig',config=>{config.define={...config.define,__FARM__:'"Valley farm"'}})}],
 nitro:{preset:'node-server'}
})`);
write('catalogue.js',"export const orchard='Pear shop';");
write('app/app.vue','<template><NuxtPage/></template>');
write('app/components/Notice.vue','<template><small>{{ useFruit() }}</small></template>');
write('app/composables/useFruit.js','export function useFruit(){return "Pears available"}');
write('app/pages/index.vue','<template><h1>Orchard</h1></template>');
write('app/pages/shop.vue','<template><main><p>Product shelf</p><NuxtPage/></main></template>');
write('app/pages/shop/[sku].vue',`<script setup>
import {orchard} from '@catalogue';
const route=useRoute();const config=useRuntimeConfig();const hint=ref('');
const farm=__FARM__;const label=__FRUIT__;const show=async()=>{hint.value=(await import('../../notes/care.js')).tip};
</script><template><div>
<h1 :class="$style.head">{{ orchard }} {{ route.params.sku }}</h1>
<b>{{ config.public.region }}</b><aside>{{farm}}</aside>
<Notice/><i>{{label}}</i><button @click="show">Details</button><em>{{hint}}</em>
</div></template><style module>.head{color:rgb(22, 32, 45)}</style>`);
write('app/notes/care.js',"export const tip='Store pears in a cool place';");
write('app/pages/closed.vue',`<script setup>definePageMeta({middleware:()=>navigateTo('/')})</script><template>Closed</template>`);
write('app/error.vue','<template><h1>Orchard unavailable</h1></template>');
write('public/catalogue.txt','pear-44');
write('server/api/shop/[sku].ts',`import {defineHandler,getRouterParam} from 'nuxt/server';
import {useRuntimeConfig} from '#imports';
export default defineHandler(event=>{event.res.headers.set('x-supplier','Valley');
 return {sku:getRouterParam(event,'sku'),store:useRuntimeConfig(event).store}});`);
write('server/api/save.post.ts',`import {defineHandler} from 'nuxt/server';
import {readMultipartFormData} from 'h3';
export default defineHandler(async event=>{const parts=await readMultipartFormData(event);return {note:parts[0].data.toString()}});`);
build('.output','nuxt','build');
process.env.NUXT_STORE='south';process.env.NUXT_PUBLIC_REGION='Coast';
const pub='.output/public/',all=files(pub);
check('t','Source maps','Find a page component path inside an emitted client source map.',true,
 all.filter(x=>x.endsWith('.js.map')).some(x=>read(pub+x).includes('shop/[sku].vue')));
await serve(['.output/server/index.mjs'],async(get,origin)=>{
 const res=await get('/market/api/shop/pear');const data=await res.json();
 check('ts','Node deployment adapter','Serve a dynamic API through Nitro’s Node entry.', 'pear',data.sku);
 check('ws','API routes','Request two products from the server/api endpoint.', 'pear/plum',data.sku+'/'+(await (await get('/market/api/shop/plum')).json()).sku);
 check('s','Response headers','Set an API response header through event.res.headers.', 'Valley',res.headers.get('x-supplier'));
 const form=new FormData();form.set('note',new File(['red pear'],'note.txt'));
 const posted=await get('/market/api/save',{method:'POST',body:form});
 check('s','Multipart form parsing','Parse a multipart file with the Nitro h3 helper.', 'red pear',(await posted.json()).note);
 check('t','Asset pipeline','Read an unchanged file under the public assets directory.', 'pear-44',await (await get('/market/catalogue.txt')).text());
 const redirect=await get('/market/closed');
 check('w','Route guards','Redirect from a closed page using route middleware.',true,redirect.status>=300&&redirect.status<400&&redirect.headers.get('location').endsWith('/market/'));
 const missing=await get('/market/no-product',{headers:{accept:'text/html'}});
 check('w','Custom error pages','Render the application error.vue component for an unmatched path.',true,
 missing.status===404&&(await missing.text()).includes('Orchard unavailable'));
 await browser(origin,async(open,log)=>{
  const page=await open('/market/shop/pear');
  const heading=await page.locator('h1').innerText();
  check('w','Route parameters','Read the bracketed page parameter and the matching endpoint parameter.', 'Pear shop pear:pear',heading+':'+data.sku);
  check('w','Nested routes','Show the product from a child NuxtPage together with its parent shelf.', 'Product shelf/Pear shop pear',
   await page.locator('main p').innerText()+'/'+await page.locator('main h1').innerText());
  check('t','Path aliases','Use a custom alias in both the compiled page and generated TypeScript paths.',
   true,heading.includes('Pear shop')&&read('.nuxt/tsconfig.app.json').includes('@catalogue')&&read('.nuxt/tsconfig.server.json').includes('@catalogue'));
  check('t','Public path configuration','Inspect emitted application asset requests under app.baseURL.',true,
   log.some(x=>x.status===200&&x.path.startsWith('/market/_nuxt/')));
  check('t','Auto-imports','Use a discovered component and composable without import statements.', 'Pears available',await page.locator('small').innerText());
  check('t','Vite builder','Inject a string through the Nuxt vite.define build option.', 'Orchard shelf',await page.locator('i').innerText());
  check('t','Plugin API','Set the supplier through a vite:extendConfig module hook.', 'Valley farm',await page.locator('aside').innerText());
  check('wt','CSS modules','Apply a locally generated class from a module style block.',true,await page.locator('h1').evaluate(h=>h.className!=='head'&&getComputedStyle(h).color==='rgb(22, 32, 45)'));
  check('ts','Environment variables','Provide NUXT_ variable overrides to the built server and read the public value on the page.', 'Coast/south',await page.locator('b').innerText()+'/'+data.store);
  const count=log.length;
  await page.locator('button').click();await page.getByText('Store pears in a cool place').waitFor();
  check('t','Dynamic imports','Load a separate care guide module only when the visitor requests it.',true,
   log.slice(count).some(r=>r.status===200&&r.path.endsWith('.js')));
 });
});
