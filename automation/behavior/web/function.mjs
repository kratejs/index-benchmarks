// Invoke the generated entry locally. No credentials, remote deployment or provider CLI.
import { createServer } from 'node:http';
import { once } from 'node:events';
import { pathToFileURL } from 'node:url';
const [entry, kind, pathname, tag] = process.argv.slice(2);
const { default: handler } = await import(pathToFileURL(entry));
const context = {
  ip: '127.0.0.1',
  waitUntil(job) {
    return job;
  },
  site: { id: 'local', url: 'http://127.0.0.1/' },
};
const server = kind === 'node' ? createServer(handler) : null;
if (server) {
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
}
try {
  const host = 'http://127.0.0.1' + (server ? ':' + server.address().port : '');
  const score = [];
  for (const id of ['6', '19']) {
    const url = host + pathname + '?id=' + id;
    const req = new Request(url, { headers: { accept: 'text/plain' } });
    const response = server
      ? await fetch(url, { redirect: 'manual' })
      : handler.fetch
        ? await handler.fetch(req)
        : await handler(req, context);
    const actual = await response.text();
    const ok = response.status === 200 && actual === 'order-' + id + '-' + tag;
    if (!ok) console.log('Unexpected', response.status, actual.slice(0, 125));
    score.push(ok);
  }
  console.log('HANDLER ' + score.filter(Boolean).length + '/2');
} finally {
  if (server) server.close();
}
