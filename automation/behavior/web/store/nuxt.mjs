import {check,build,write} from './fixture.mjs';
import {shop} from './browser.mjs';
write('nuxt.config.ts',`export default defineNuxtConfig({
 compatibilityDate:'2026-12-01',telemetry:false,devtools:{enabled:false},
 nitro:{prerender:{routes:['/','/pear/']}}
})`);
write('app/app.vue','<template><NuxtPage/></template>');
write('app/pages/index.vue','<template><article><h1>Pear season</h1>Pick pears before they soften.</article></template>');
write('app/components/AddPear.vue',`<script setup>
const qty=useState('quantity',()=>0)
</script>
<template><button @click="qty++">Add pear</button></template>`);
write('app/pages/pear.vue',`<script setup>
const qty=useState('quantity',()=>1)
</script>
<template><main><h1>Pear box</h1><span id="qty">{{ qty }}</span><AddPear/>
<NuxtLink to="/" prefetch-on="interaction">Season notes</NuxtLink></main></template>`);
build('.output','nuxt','generate');
await shop('.output/public',async ({page,initial,heading,counts,text,report})=>{
  check('w','State management','Share useState across page and button components through SSR and two clicks.', '1,2,3',[initial,...counts].join(','));
  check('wt','Static HTML export','Open both pages from nuxt generate on a static file server.',true,
    text.includes('Pick pears before they soften.')&&heading==='Pear box');
  check('w','Static hosting','Use a prerendered product cart with only .output/public served.', '1,2,3',[initial,...counts].join(','));
  await page.evaluate(()=>window.marketToken=41);
  const link=page.getByRole('link',{name:'Season notes'});
  const requests=[];
  page.on('response',r=>{if(r.ok())requests.push(new URL(r.url()).pathname)});
  const fetched=page.waitForResponse(r=>r.ok()&&r.url().includes('_payload.'));
  await link.hover();await fetched;
  check('w','Link prefetch','Hover an interaction-prefetch NuxtLink and read the target payload before navigation.',
    true,requests.some(r=>r.startsWith('/_payload.'))&&new URL(page.url()).pathname==='/pear/');
  await link.click();
  await page.getByRole('heading',{name:'Pear season'}).waitFor();
  check('w','Client routing','Follow NuxtLink and verify the JavaScript context survives navigation.',41,
    await page.evaluate(()=>window.marketToken));
  const loaded=report.scriptResponses.filter(r=>r.phase==='article').map(r=>r.path);
  check('wt','Code splitting','Identify an article script requested on navigation or hover but absent on initial product load.',
    true,requests.some(path=>loaded.includes(path)&&!report.scriptResponses.some(r=>r.phase==='product'&&r.path===path)));
});
