import { serve } from 'remix/node-fetch-server';
import { run, createHmrReadyFetch } from 'remix/node-hmr';
import { createFetchProxy } from 'remix/fetch-proxy';
const hostname = '127.0.0.1';
const [port, childPort] = process.argv.slice(2).map(Number);
const runner = run('./server.mjs', {
  env: { ...process.env, PORT: String(childPort) },
  nodeArgs: ['--import', 'remix/component-hmr/node'],
  browserHmrChannel: 'fetch',
});
const app = createHmrReadyFetch(runner, createFetchProxy('http://127.0.0.1:' + childPort));
await serve({ hostname, port, fetch: (request) => runner.fetch(request) ?? app(request) });
