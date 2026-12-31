import { check, write, build, files, read, hosted, browser, cli } from './support.mjs';
import { rmSync } from 'node:fs';
write(
  'vite.config.js',
  `import {tanstackStart} from '@tanstack/react-start/plugin/vite';import react from '@vitejs/plugin-react';
export default {plugins:[tanstackStart({spa:{enabled:true},importProtection:{behavior:'error'}}),react()]}`,
);
write(
  'src/router.tsx',
  `import {createRouter} from '@tanstack/react-router';import {routeTree} from './routeTree.gen';
export const getRouter=()=>createRouter({routeTree});`,
);
write(
  'src/routes/__root.tsx',
  `import {createRootRoute,Outlet,HeadContent,Scripts} from '@tanstack/react-router';
export const Route=createRootRoute({component:()=> <html><head><HeadContent/></head><body><Outlet/><Scripts/></body></html>});`,
);
write(
  'src/routes/index.tsx',
  `import {createFileRoute,Link} from '@tanstack/react-router';
export const Route=createFileRoute('/')({component:()=> <Link to="/pear">Product</Link>});`,
);
const product = `import {createFileRoute,Link} from '@tanstack/react-router';
let calls=0;
export const Route=createFileRoute('/pear')({loader:()=>++calls,staleTime:60000,
 component:()=> <main><h1>Ripe pear</h1><b>{Route.useLoaderData()}</b><Link to="/">Home</Link></main>});`;
write('src/routes/pear.tsx', product);
rmSync('src/label.server.ts', { force: true });
build('dist', 'vite', 'build');
const dir = 'dist/client',
  shell = files(dir).find((x) => x.includes('_shell') && x.endsWith('.html'));
if (!shell)
  throw Error(
    'No SPA shell generated: ' +
      files(dir)
        .filter((x) => x.endsWith('.html'))
        .join(','),
  );
await hosted({ dir, fallback: shell }, (origin) =>
  browser(origin, async (open) => {
    const page = await open('/pear');
    check(
      'wt',
      'Single-page app mode',
      'Open a deep product URL from the generated SPA shell on a static host.',
      true,
      !read(dir + '/' + shell).includes('Ripe pear') &&
        (await page.locator('h1').innerText()) === 'Ripe pear',
    );
    const before = await page.locator('b').innerText();
    await page.getByText('Home').click();
    await page.getByText('Product').click();
    await page.locator('b').waitFor();
    check(
      'w',
      'Per-route caching',
      'Revisit a product within its configured staleTime and inspect browser loader invocations.',
      '1/1',
      before + '/' + (await page.locator('b').innerText()),
    );
  }),
);
write('src/label.server.ts', "export const label='Server shelf';");
write(
  'src/routes/pear.tsx',
  "import {label} from '../label.server';" + product.replace('Ripe pear', '{label}'),
);
const invalid = cli('vite', ['build']);
check(
  'wt',
  'Import protection',
  'Import a server-only label into a page component and require a client-build denial for that module.',
  true,
  invalid.code !== 0 &&
    invalid.text.includes('Import denied in client environment') &&
    invalid.text.includes('label.server.ts'),
);
