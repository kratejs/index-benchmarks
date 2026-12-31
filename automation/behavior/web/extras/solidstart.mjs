import { check, write, build, hosted, browser } from './support.mjs';
write(
  'vite.config.js',
  `import {solidStart} from '@solidjs/start/config';export default {plugins:[solidStart({ssr:false})]}`,
);
write(
  'src/app.jsx',
  `import {Router} from '@solidjs/router';import {Suspense} from 'solid-js';
import {FileRoutes} from '@solidjs/start/router';
export default function App(){return <Router root={p=><Suspense>{p.children}</Suspense>}><FileRoutes/></Router>}`,
);
write(
  'src/entry-client.jsx',
  `import {mount,StartClient} from '@solidjs/start/client';
mount(()=> <StartClient/>,document.getElementById('app'));
if('serviceWorker' in navigator)navigator.serviceWorker.register('/stock-worker.js');`,
);
write(
  'public/stock-worker.js',
  `self.addEventListener('install',()=>self.skipWaiting());
 self.addEventListener('activate',event=>event.waitUntil(self.clients.claim()));
 self.addEventListener('fetch',event=>{if(new URL(event.request.url).pathname==='/inventory')event.respondWith(new Response('Pear stock 4'))})`,
);
write(
  'src/entry-server.jsx',
  `import {createHandler,StartServer} from '@solidjs/start/server';
export default createHandler(()=> <StartServer document={p=><html><head>{p.assets}</head><body><div id="app">{p.children}</div>{p.scripts}</body></html>}/>);`,
);
write(
  'src/routes/index.jsx',
  `import {A} from '@solidjs/router';export default function Home(){return <A href="/pear">Browse</A>}`,
);
write(
  'src/routes/pear.jsx',
  `import {Suspense,createResource} from 'solid-js';
export default function Pear(){const [stock]=createResource(()=>new Promise(resolve=>setTimeout(()=>resolve('4 pears'),600)));
 return <main><h1>Fruit shelf</h1><Suspense fallback={<i>Checking stock</i>}><b>{stock()}</b></Suspense></main>}`,
);
build('dist', 'vite', 'build');
const { default: app } = await import('./dist/server/entry-server.js');
await hosted({ dir: 'dist/client', handler: (r) => app.fetch(r) }, async (origin) => {
  const shell = await (await fetch(origin + '/pear', { headers: { accept: 'text/html' } })).text();
  await browser(origin, async (open) => {
    const page = await open('/', { serviceWorkers: 'allow' });
    await page.waitForFunction(() => !!navigator.serviceWorker.controller);
    check(
      'w',
      'Service workers',
      'Register a handwritten public worker from the client entry and intercept a browser request.',
      'Pear stock 4',
      await page.evaluate(async () => (await fetch('/inventory')).text()),
    );
    await page.locator('a').click();
    await page.getByText('Checking stock').waitFor();
    await page.getByText('4 pears').waitFor();
    check(
      'w',
      'Loading states',
      'Show a Suspense fallback and replace it with a resolved product quantity.',
      '4 pears',
      await page.locator('b').innerText(),
    );
    const direct = await open('/pear');
    check(
      'wt',
      'Single-page app mode',
      'Compare the ssr false HTML shell with the product mounted client-side on a direct visit.',
      true,
      !shell.includes('Fruit shelf') && (await direct.locator('h1').innerText()) === 'Fruit shelf',
    );
  });
});
