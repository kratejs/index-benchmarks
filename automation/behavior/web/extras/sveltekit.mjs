import { check, read, write, build, hosted, browser } from './support.mjs';
import { photo, variants } from './photo.mjs';
photo('src/routes/photo.png');
write(
  'vite.config.js',
  `import {sveltekit} from '@sveltejs/kit/vite';import {enhancedImages} from '@sveltejs/enhanced-img';
import adapter from '@sveltejs/adapter-static';
export default {plugins:[enhancedImages(),sveltekit({adapter:adapter({fallback:'shell.html'})})]}`,
);
write(
  'src/app.html',
  '<!doctype html><html><head>%sveltekit.head%</head><body>%sveltekit.body%</body></html>',
);
write('src/routes/+layout.js', 'export const ssr=false;');
write(
  'src/routes/+page.svelte',
  '<h1>Orchard</h1><enhanced:img src="./photo.png?w=320;640;960" sizes="100vw" alt="Orchard"/>',
);
write(
  'src/routes/[sku]/+page.svelte',
  `<script>import {page} from '$app/state';</script><h1>{page.params.sku}</h1>`,
);
build('build', 'vite', 'build');
await hosted({ dir: 'build', fallback: 'shell.html' }, (origin) =>
  browser(origin, async (open) => {
    const page = await open('/');
    await variants(page, '@sveltejs/enhanced-img', { processed: true });
    const item = await open('/pear');
    check(
      'w',
      'Single-page app mode',
      'Serve a client-only product URL from the static adapter fallback.',
      true,
      !read('build/shell.html').includes('pear') && (await item.locator('h1').innerText()) === 'pear',
    );
  }),
);
