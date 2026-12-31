import { check, write, build, browser, serve } from './support.mjs';
import { photo, variants } from './photo.mjs';
photo('public/pear.png');
write(
  'nuxt.config.ts',
  `export default defineNuxtConfig({ssr:false,compatibilityDate:'2026-12-01',devtools:{enabled:false},
 modules:['@nuxt/image','@nuxtjs/i18n'],i18n:{locales:['en','fr'],defaultLocale:'en',strategy:'prefix_except_default',detectBrowserLanguage:false},
 image:{screens:{sm:360,md:600,lg:900}},routeRules:{'/api/price':{swr:60}},nitro:{preset:'node-server'}})`,
);
write(
  'i18n/i18n.config.ts',
  `export default defineI18nConfig(()=>({legacy:false,locale:'en',messages:{en:{title:'Pear basket'},fr:{title:'Panier de poires'}}}))`,
);
write('app/app.vue', '<template><NuxtPage/></template>');
write(
  'app/pages/index.vue',
  `<template><main><h1>{{ $t('title') }}</h1>
 <NuxtImg src="/pear.png" sizes="320px md:480px lg:600px" alt="Orchard"/>
</main></template>`,
);
write(
  'server/api/price.ts',
  `import {defineHandler} from 'nuxt/server';let count=0;export default defineHandler(()=>({id:++count}))`,
);
write(
  'server/api/counter.ts',
  `import {defineHandler} from 'nuxt/server';let count=0;export default defineHandler(()=>({id:++count}))`,
);
build('.output', 'nuxt', 'build');
await serve(['.output/server/index.mjs'], async (get, origin) => {
  const header = await (await get('/')).text();
  const id = async (key) => (await (await get('/api/' + key)).json()).id;
  check(
    'ws',
    'Per-route caching',
    'Compare two requests under a Nitro swr route rule with a separate uncached counter.',
    '1/1/1/2',
    [await id('price'), await id('price'), await id('counter'), await id('counter')].join('/'),
  );
  await browser(origin, async (open) => {
    const english = await open('/'),
      french = await open('/fr');
    const title = await english.locator('h1').innerText();
    check(
      'w',
      'Single-page app mode',
      'Compare the empty HTML shell with the page rendered by Chromium under ssr false.',
      true,
      !header.includes('<h1') && title === 'Pear basket',
    );
    check(
      'w',
      'Internationalization',
      'Display strings from the English and French Vue I18n dictionaries with @nuxtjs/i18n.',
      'Pear basket/Panier de poires',
      title + '/' + (await french.locator('h1').innerText()),
    );
    check(
      'w',
      'Locale-aware routing',
      'Open the default page without a prefix and the French page with its module-generated prefix.',
      '/:/fr',
      new URL(english.url()).pathname + ':' + new URL(french.url()).pathname,
    );
    await variants(english, 'NuxtImg from @nuxt/image');
  });
});
