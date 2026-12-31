import { check, write, build, hosted, browser } from './support.mjs';
import { photo, variants } from './photo.mjs';
photo('src/photo.png');
write(
  'vite.config.ts',
  `import {qwikVite} from '@builder.io/qwik/optimizer';
import {qwikCity} from '@builder.io/qwik-city/vite';
import {staticAdapter} from '@builder.io/qwik-city/adapters/static/vite';
export default ({isSsrBuild})=>({
 plugins:[qwikCity(),qwikVite(),isSsrBuild&&staticAdapter({origin:'https://example.org',maxWorkers:1})],
 build:isSsrBuild?{ssr:true,rollupOptions:{input:['src/entry.ssr.tsx','@qwik-city-plan']}}:{}
});`,
);
write(
  'tsconfig.json',
  '{"compilerOptions":{"jsx":"react-jsx","jsxImportSource":"@builder.io/qwik","module":"ESNext","target":"ES2022"}}',
);
write(
  'src/entry.ssr.tsx',
  `import {renderToStream} from '@builder.io/qwik/server';
import Root from './root';export default opts=>renderToStream(<Root/>,opts);`,
);
write(
  'src/root.tsx',
  `import {component$} from '@builder.io/qwik';
import {QwikCityProvider,RouterOutlet} from '@builder.io/qwik-city';
export default component$(()=><QwikCityProvider><head/><body><RouterOutlet/></body></QwikCityProvider>);`,
);
write(
  'src/routes/index.tsx',
  `import {component$} from '@builder.io/qwik';import {Link} from '@builder.io/qwik-city';
import Card from '../photo.png?jsx&w=320;640;960';
export default component$(()=><main><Card alt="Orchard"/><div style={{height:'1600px'}}/>
 <Link href="/offer/">Discount</Link></main>);`,
);
write(
  'src/routes/offer/index.tsx',
  `import {component$} from '@builder.io/qwik';
export default component$(()=><h1>Three for two</h1>);`,
);
build('dist', 'vite', 'build');
build('server', 'vite', 'build', '--ssr');
await hosted({ dir: 'dist' }, (origin) =>
  browser(origin, async (open, log) => {
    const page = await open('/');
    await variants(page, 'a Qwik City image import with the jsx query', { processed: true });
    await page.evaluate(() => {
      const start = document.startViewTransition.bind(document);
      window.transitions = 0;
      document.startViewTransition = (...args) => {
        window.transitions++;
        return start(...args);
      };
    });
    const link = page.locator('a');
    await link.scrollIntoViewIfNeeded();
    const before = await page.evaluate(() => scrollY);
    const request = page.waitForResponse(
      (r) => r.status() === 200 && new URL(r.url()).pathname.includes('/offer/q-data.json'),
      { timeout: 5000 },
    );
    await link.hover();
    await request;
    const prefetch = log.some((x) => x.status === 200 && x.path.includes('/offer/q-data.json'));
    await link.click();
    await page.getByText('Three for two').waitFor();
    check(
      'w',
      'Link prefetch',
      'Hover a Qwik City Link and inspect the product data request before activating it.',
      true,
      prefetch,
    );
    check(
      'w',
      'View transitions',
      'Observe the view transition API during a Link navigation.',
      true,
      await page.evaluate(() => window.transitions > 0),
    );
    await page.goBack();
    await page.locator('a').waitFor();
    await page.waitForFunction(() => scrollY > 0);
    check(
      'w',
      'Scroll restoration',
      'Record a lower-page position, follow the offer link and return through browser history.',
      true,
      before > 0 && (await page.evaluate(() => scrollY)) === before,
    );
  }),
);
