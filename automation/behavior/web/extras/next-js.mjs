import { check, write, read, build, browser, serve, cli, hosted, files } from './support.mjs';
import { photo } from './photo.mjs';
import { rmSync, copyFileSync } from 'node:fs';
rmSync('app', { force: true, recursive: true });
rmSync('out', { force: true, recursive: true });
const config = (staticBuild) => `import createMDX from '@next/mdx';
const withMDX=createMDX({extension:/\\.mdx?$/});
export default withMDX({pageExtensions:['js','jsx','md','mdx'],trailingSlash:true,devIndicators:false,
 experimental:{cpus:2},${staticBuild ? "output:'export',images:{unoptimized:true}," : ''}
 async rewrites(){return [{source:'/shop/:sku/',destination:'/guide/'}]},
 async redirects(){return [{source:'/old/',destination:'/guide/',permanent:false}]}
});`;
photo('public/pear.png');
write('next.config.mjs', config(false));
write('mdx-components.js', 'export function useMDXComponents(components){return {...components}}');
write(
  'app/layout.jsx',
  `import localFont from 'next/font/local';
const sans=localFont({src:'./inter.woff2'});
export default function Root({children}){return <html><body className={sans.className}>{children}</body></html>}`,
);
copyFileSync('node_modules/@fontsource/inter/files/inter-latin-400-normal.woff2', 'app/inter.woff2');
write(
  'app/offer/page.mdx',
  `export const Price=()=> <strong>Three pounds</strong>

# Pear basket

<Price/>`,
);
write('app/guide/page.md', '# Harvest guide\n\nPick **ripe pears**.\n');
write('app/shop.scss', '$space:17px; h1 { padding-left:$space; }');
write(
  'app/page.jsx',
  `import Image from 'next/image';import './shop.scss';
export default function Page(){return <main><h1>Market</h1>
<Image src="/pear.png" width={600} height={300} sizes="(max-width: 600px) 100vw, 600px" alt="Orchard"/></main>}`,
);
write(
  'app/[lang]/labels.jsx',
  `'use client';
import {NextIntlClientProvider,useTranslations} from 'next-intl';
function Heading(){const t=useTranslations();return <h1>{t('fruit')}</h1>}
export default function Labels({locale,messages}){
 return <NextIntlClientProvider locale={locale} messages={messages} timeZone="UTC"><Heading/></NextIntlClientProvider>
}`,
);
write(
  'app/[lang]/page.jsx',
  `import Labels from './labels';
export function generateStaticParams(){return [{lang:'en'},{lang:'fr'}]}
export default async function Page({params}){const {lang}=await params;
 return <Labels locale={lang} messages={{fruit:lang==='fr'?'Poires':'Pears'}}/>}`,
);
write('prices.json', '{"cost":"7 pounds"}');
write(
  'app/price/page.jsx',
  `import {readFile} from 'node:fs/promises';
export const revalidate=600;
export default async function Page(){const price=JSON.parse(await readFile('prices.json','utf8'));return <h1>{price.cost}</h1>}`,
);
write(
  'app/reset/route.js',
  `import {revalidatePath} from 'next/cache';
export function POST(){revalidatePath('/price');return Response.json({revalidated:true})}`,
);
write(
  'app/reserve/action.js',
  `'use server';
export async function order(previous,form){
 const qty=Number(form.get('count'));await new Promise(resolve=>setTimeout(resolve,450));
 return qty>0?{quantity:qty,message:'Reserved '+qty}:{quantity:0,message:'Choose at least one pear'};
}`,
);
write(
  'app/reserve/page.jsx',
  `'use client';
import {useActionState,useOptimistic} from 'react';import {order} from './action';
export default function Cart(){
 const [state,submit]=useActionState(order,{quantity:0,message:''});
 const [qty,change]=useOptimistic(state.quantity,(prev,value)=>value);
 return <form action={fields=>{change(Number(fields.get('count')));submit(fields)}}>
 <input name="count"/><button>Reserve</button><output>{qty}</output><p>{state.message}</p></form>
}`,
);
build('.next', 'next', 'build', '--webpack');
await serve(
  ['node_modules/next/dist/bin/next', 'start', '-H', '127.0.0.1', '-p', '%PORT%'],
  async (get, origin) => {
    const route = async (path) => {
      const r = await get(path);
      if (!r.ok) throw Error(path + ' returned ' + r.status);
      return r.text();
    };
    const liveRewrite = (await route('/shop/apple/')).includes('Harvest guide');
    const redirect = await get('/old/');
    const liveRedirect = redirect.status === 307 && redirect.headers.get('location')?.endsWith('/guide/');
    const price = async () => (await route('/price/')).match(/<h1>([^<]+)<\/h1>/)?.[1];
    const first = await price();
    write('prices.json', '{"cost":"4 pounds"}');
    const cached = await price();
    const clear = await get('/reset/', { method: 'POST' });
    const updated = await price();
    check(
      's',
      'Page data loading',
      'Read a product price in an asynchronous Server Component from local JSON.',
      '7 pounds',
      first,
    );
    check(
      'ws',
      'Per-route caching',
      'Read the same price before and after a source edit under a ten-minute revalidate setting.',
      '7 pounds/7 pounds',
      first + '/' + cached,
    );
    check(
      'ws',
      'Incremental regeneration',
      'Invalidate the cached price with revalidatePath and fetch the edited price.',
      '7 pounds/4 pounds',
      clear.ok ? cached + '/' + updated : 'failed',
    );
    check(
      't',
      'Production bundling',
      'Serve a generated page through next start using the production webpack output.',
      true,
      liveRewrite && liveRedirect && files('.next/static/chunks').some((x) => x.endsWith('.js')),
    );
    await browser(origin, async (open, log) => {
      const page = await open('/');
      check(
        't',
        'Sass compilation',
        'Install Sass and inspect the computed value of an SCSS variable.',
        '17px',
        await page.locator('h1').evaluate((h) => getComputedStyle(h).paddingLeft),
      );
      check(
        'wt',
        'Font loading',
        'Load a local Inter font through next/font/local and inspect the self-hosted browser request.',
        true,
        log.some(
          (x) => x.status === 200 && x.path.startsWith('/_next/static/media/') && x.path.endsWith('.woff2'),
        ) &&
          (await page.evaluate(async () => {
            await document.fonts.ready;
            return [...document.fonts].some((face) => face.status === 'loaded');
          })),
      );
      check(
        'w',
        'Image component',
        'Inspect lazy loading and decode an optimized local candidate from next/image.',
        true,
        await page.locator('img').evaluate(async (img) => {
          await img.decode();
          return (
            img.loading === 'lazy' &&
            img.srcset.includes('640w') &&
            img.currentSrc.includes('/_next/image') &&
            img.naturalWidth > 0
          );
        }),
      );
      const en = await open('/en/'),
        fr = await open('/fr/');
      check(
        'w',
        'Locale-aware routing',
        'Resolve two language prefixes through a dynamic App Router language segment.',
        'Pears/Poires',
        (await en.locator('h1').innerText()) + '/' + (await fr.locator('h1').innerText()),
      );
      check(
        'w',
        'Internationalization',
        'Render locale-specific translations with next-intl and its useTranslations hook.',
        'Poires',
        await fr.locator('h1').innerText(),
      );
      const form = await open('/reserve/');
      await form.locator('input').fill('0');
      await form.locator('button').click();
      await form.getByText('Choose at least one pear').waitFor();
      check(
        'w',
        'Form handling',
        'Submit a zero quantity and display the field error returned by a Server Action.',
        'Choose at least one pear',
        await form.locator('p').innerText(),
      );
      await form.locator('input').fill('3');
      await form.locator('button').click();
      await form.locator('output').getByText('3').waitFor();
      const pending = await form.locator('p').innerText();
      await form.getByText('Reserved 3').waitFor();
      check(
        'w',
        'Optimistic updates',
        'Observe the useOptimistic quantity before the action replaces the previous message.',
        'Choose at least one pear/Reserved 3',
        pending + '/' + (await form.locator('p').innerText()),
      );
    });
    if (!liveRewrite || !liveRedirect) throw Error('No runtime control for static export');
  },
);
for (const path of ['app/price', 'app/reset', 'app/reserve']) rmSync(path, { force: true, recursive: true });
write('next.config.mjs', config(true));
build('.next', 'next', 'build', '--webpack');
const guide = read('out/guide/index.html'),
  offer = read('out/offer/index.html');
check(
  'wt',
  'MDX pages',
  'Compile a JSX price component and a Markdown heading with @next/mdx.',
  true,
  offer.includes('Pear basket') && offer.includes('<strong>Three pounds</strong>'),
);
check(
  'wt',
  'Markdown pages',
  'Compile a plain .md page with @next/mdx, its extension rule and webpack.',
  true,
  guide.includes('Harvest guide') && guide.includes('<strong>ripe pears</strong>'),
);
await hosted({ dir: 'out' }, async (origin) => {
  const status = async (path) => (await fetch(origin + path, { redirect: 'manual' })).status;
  const guide = await status('/guide/');
  check(
    't',
    'Dynamic rewrites in static export',
    'Compare a working runtime rewrite with the exported files on an unconfigured static host.',
    '200/404',
    guide + '/' + (await status('/shop/apple/')),
  );
  check(
    't',
    'Server redirects in static export',
    'Compare a working server redirect with its absence on the static host.',
    '200/404',
    guide + '/' + (await status('/old/')),
  );
});
write(
  'app/visitor/page.jsx',
  `import {cookies} from 'next/headers';
export default async function Page(){return <h1>{(await cookies()).get('shop')?.value}</h1>}`,
);
const error = cli('next', ['build', '--webpack']);
const diagnostic = error.code !== 0 && error.text.includes('/visitor') && error.text.includes('cookies');
if (!diagnostic) console.error('Cookie export diagnostic', error.text.slice(-950));
check(
  't',
  'Request cookies in static export',
  'Add a page that reads request cookies to a working export and inspect the page-specific build error.',
  true,
  diagnostic,
);
