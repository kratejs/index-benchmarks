import { write, check, read, build, hosted, browser, serve, chunks } from './support.mjs';
import { photo, variants } from './photo.mjs';
photo('public/pear.png');
write(
  'krate.config.ts',
  `import {docs,defineConfig} from '@krate/core';import {baseDocsTheme} from '@krate/base-docs-theme';
export default defineConfig({site:{url:'https://example.org'},images:{breakpoints:[320,640,960],formats:['original']},
 i18n:{defaultLocale:'en',locales:['en','fr'],routing:'prefix'},
 plugins:[docs({title:'Orchard handbook',theme:baseDocsTheme({}),contentDir:'src/content/docs',search:{enabled:true,engine:'json'}})]});`,
);
write('src/content/docs/guide.md', '---\ntitle: Storage\n---\n# Storage\n\nPears ripen in September.\n');
write(
  'src/content/docs/fr/guide.md',
  '---\ntitle: Conservation\n---\n# Conservation\n\nPoires en septembre.\n',
);
write(
  'src/content/docs/tools.md',
  '---\ntitle: Equipment\n---\n# Equipment\n\nBring a wheelbarrow to the orchard.\n',
);
write(
  'src/pages/index.tsx',
  `import {useState} from 'react';export default function Home(){const [qty,setQty]=useState(1);return <main><button onClick={()=>setQty(qty+1)}>{qty}</button><h1>Orchard</h1><small>{process.env.KRATE_PUBLIC_REGION}</small>
 <Image src="/pear.png" width={960} height={480} alt="Orchard"/>
 <Link href="/shop/">Shop</Link></main>}`,
);
write('src/pages/shop.tsx', 'export default function Shop(){return <h1>Fruit shelf</h1>}');
write('.env', 'KRATE_PUBLIC_REGION=Portland\n');
write('src/pages/shop/404.tsx', 'export default function Missing(){return <h1>Out of season</h1>}');
write('stock.json', '{"price":"Four pounds"}');
write(
  'src/pages/price.tsx',
  `import {readFile} from 'node:fs/promises';
export const revalidate=2;
export default async function Price(){const data=JSON.parse(await readFile('stock.json','utf8'));return <h1>{data.price}</h1>}`,
);
write(
  'src/pages/offer.tsx',
  `import {Suspense} from 'react';import {headers} from '@krate/runtime/server';
async function Offer(){await new Promise(r=>setTimeout(r,350));return <b>{process.env.ORCHARD_DEAL+' in '+((await headers()).get('x-market')||'store')}</b>}
export default function Page(){return <main><h1>Offer shelf</h1>
 <Suspense fallback={<i>Checking price</i>}><Offer/></Suspense></main>}`,
);
build('dist', 'krate', 'deploy', '--target', 'node');
const idx = read('dist/docs/data/search-index.json');
check(
  't',
  'Search indexing',
  'Build a JSON search index containing a distinctive word from an equipment guide.',
  true,
  JSON.parse(idx) !== null && idx.includes('wheelbarrow') && idx.includes('/docs/tools'),
);
await hosted({ dir: 'dist' }, (origin) =>
  browser(origin, async (open, log) => {
    const home = await open('/');
    await variants(home, 'the built-in Image component');
    check(
      't',
      'Environment variables',
      'Load KRATE_PUBLIC_REGION from .env at build time and read the rendered value.',
      'Portland',
      await home.locator('small').innerText(),
    );
    await home.evaluate(() => {
      window.fruit = 55;
      window.transitions = 0;
      const start = document.startViewTransition.bind(document);
      document.startViewTransition = (...args) => {
        window.transitions++;
        return start(...args);
      };
    });

    await home.locator('button').click();
    await home.getByText('2', { exact: true }).waitFor();
    await home.waitForFunction(() => !!window.krateRouter);
    const response = home.waitForResponse(
      (r) => new URL(r.url()).pathname === '/shop/' && r.status() === 200,
      { timeout: 4000 },
    );
    await home.locator('a').hover();
    await response;
    check(
      'w',
      'Link prefetch',
      'Hover a product Link and observe a successful prefetch before leaving the page.',
      true,
      new URL(home.url()).pathname === '/',
    );
    await home.locator('a').click();
    await home.getByText('Fruit shelf').waitFor();
    check(
      'w',
      'Client routing',
      'Click the built-in Link and verify the existing browser document survives navigation.',
      '55:/shop/',
      await home.evaluate(() => window.fruit + ':' + location.pathname),
    );
    check(
      'w',
      'View transitions',
      'Observe the browser view transition API during Krate client navigation.',
      true,
      await home.evaluate(() => window.transitions > 0),
    );
    const english = await open('/docs/guide/');
    const french = await open('/fr/docs/guide/');
    check(
      'w',
      'Locale-aware routing',
      'Read the default guide and translated guide using the docs locale prefix.',
      true,
      (await english.locator('body').innerText()).includes('Pears ripen') &&
        (await french.locator('body').innerText()).includes('Poires en septembre'),
    );
    await english.locator('.krate-docs-search-trigger').click();
    await english.getByRole('combobox').fill('wheelbarrow');
    const result = english.locator('[role=option]').first();
    await result.waitFor();
    check(
      'w',
      'Search indexing',
      'Search for a body-only keyword through @krate/base-docs-theme and inspect the first result.',
      true,
      (await result.innerText()).includes('Equipment') &&
        log.some((r) => r.status === 200 && r.path.endsWith('/search-index.json')),
    );
  }),
);

process.env.ORCHARD_DEAL = 'Second pear half price';
const shell = read('dist/offer/index.html');
await serve(['dist/.krate/server/server.mjs'], async (get, origin) => {
  const price = async () => {
    const r = await get('/price/');
    const body = await r.text();
    if (!r.ok) throw Error('Price page returned ' + r.status);
    return { policy: r.headers.get('cache-control'), value: body.match(/<h1>(.*?)<\/h1>/)?.[1] };
  };
  const first = await price();
  write('stock.json', '{"price":"Two pounds"}');
  const cached = await price();
  check(
    'ws',
    'Per-route caching',
    'Edit a local price and verify the old value and s-maxage remain during the configured cache interval.',
    true,
    first.value === 'Four pounds' && cached.value === first.value && cached.policy?.includes('s-maxage=2'),
  );
  await new Promise((r) => setTimeout(r, 2100));
  let updated = await price();
  for (let i = 0; i < 25 && updated.value !== 'Two pounds'; i++) {
    await new Promise((r) => setTimeout(r, 125));
    updated = await price();
  }
  check(
    'ws',
    'Incremental regeneration',
    'Request the cached page after its revalidation interval and observe the updated price.',
    'Four pounds/Two pounds',
    cached.value + '/' + updated.value,
  );
  const missing = await get('/shop/absent/');
  check(
    'w',
    'Custom error pages',
    'Serve a custom 404 from the product directory for an unknown product.',
    true,
    missing.status === 404 && (await missing.text()).includes('Out of season'),
  );
  await browser(origin, async (open) => {
    const offer = await open('/offer/');
    await offer.getByText('Second pear half price in store').waitFor();
    const west = await get('/offer/', { headers: { 'x-market': 'west' } });
    check(
      'ws',
      'Page data loading',
      'Read a market header from an async child and replace the product fallback in Chromium.',
      true,
      (await west.text()).includes('Second pear half price in west') &&
        !(await offer.locator('main').innerText()).includes('Checking price'),
    );
  });
  const response = await get('/offer/', { headers: { 'accept-encoding': 'identity' } });
  const streamed = await chunks(response, 'Offer shelf', 'Second pear half price');
  check(
    'ws',
    'Streaming HTML',
    'Observe the page heading before an asynchronous child arrives in another response fragment.',
    true,
    streamed,
  );
  check(
    'ws',
    'Partial prerendering',
    'Find the product fallback in the baked shell and the late price in a live response.',
    true,
    shell.includes('Offer shelf') &&
      shell.includes('Checking price') &&
      !shell.includes('Second pear half price') &&
      streamed,
  );
  check(
    's',
    'Environment variables',
    'Read a separately supplied runtime environment variable on the generated Node server.',
    true,
    (await (await get('/offer/')).text()).includes('Second pear half price'),
  );
});
