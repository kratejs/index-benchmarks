import { serve } from 'remix/node-fetch-server';
import { createAssetServer } from 'remix/assets';
import { componentHmr } from 'remix/component-hmr/assets';
import { createElement as h } from 'remix/component';
import { jsx } from 'remix/component/jsx-runtime';
import { renderToStream } from 'remix/component/server';
import { Catalogue } from './app/Catalogue.js';
const assets = createAssetServer({
  basePath: '/ui',
  allowFiles: ['app/**'],
  allowPackages: ['remix'],
  watch: true,
  hmr: {
    channel: async () => (await import('remix/node-hmr/runtime')).createBrowserHmrChannel(),
    moduleImporter: 'remix/multiple-import-maps-polyfill',
  },
  scripts: { loaders: [componentHmr()] },
});
await serve({
  hostname: '127.0.0.1',
  port: Number(process.env.PORT),
  async fetch(request) {
    if (new URL(request.url).pathname !== '/')
      return (await assets.fetch(request)) ?? new Response('Missing', { status: 404 });
    const start = await assets.getScriptEntry('app/start.js');
    const view = await assets.getScriptEntry('app/Catalogue.js');
    const map = await assets.getImportMap(['app/start.js', 'app/Catalogue.js']);
    const html = renderToStream(
      h(
        'html',
        null,
        h('head', null, jsx('script', { type: 'importmap', children: JSON.stringify(map) })),
        h('body', null, h(Catalogue, null), jsx('script', { type: 'module', src: start.href })),
      ),
      { resolveClientEntry: () => ({ href: view.href, exportName: 'Catalogue' }) },
    );
    return new Response(html, { headers: { 'Content-Type': 'text/html' } });
  },
});
const { emitServerReady } = await import('remix/node-hmr/runtime');
emitServerReady();
