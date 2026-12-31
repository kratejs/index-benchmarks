import { check } from './check.mjs';
import { createRouter, createContextKey } from 'remix/router';
import { createCookie } from 'remix/cookie';
import { createCookieSessionStorage } from 'remix/session-storage/cookie';
import { session } from 'remix/middleware/session';
import { formData } from 'remix/middleware/form-data';
import { createFileResponse } from 'remix/response/file';
import { createRedirectResponse } from 'remix/response/redirect';
import { compressResponse } from 'remix/response/compress';
import { object, string, parseSafe } from 'remix/data-schema';
import { gunzipSync } from 'node:zlib';

const cookie = createCookie('cart', { secrets: ['illustrative-fixture-value'], httpOnly: true });
const region = createContextKey();
const app = createRouter({
  middleware: [session(cookie, createCookieSessionStorage()), formData(), async (ctx,next) => {
    ctx.set(region, ctx.request.headers.get('region') || 'local');
    let response;
    try { response = await next(); }
    catch (error) { return new Response(error.message, {status:503}); }
    response.headers.set('via-fixture', ctx.get(region));
    return response;
  }],
  defaultHandler() { return new Response('missing item', {status:404}); }
});
app.mount('/shop', router => {
  router.get('/items/:sku', ctx => Response.json({
    sku: ctx.params.sku, q: ctx.url.searchParams.get('q'), region: ctx.get(region)
  }, { status: 202 }));
});
app.get('/fail', () => { throw new Error('out-of-stock'); });
app.post('/cart', async ctx => {
  const form = ctx.get(FormData);
  const file = form.get('file');
  ctx.session.set('product', form.get('product'));
  return new Response(file ? await file.text() : form.get('product'));
});
app.get('/cart', ctx => new Response(ctx.session.get('product') || 'empty'));
const origin = 'http://localhost';
const request = (path, init) => new Request(origin + path, init);
const send = (path, init) => app.fetch(request(path, init));
const path = '/shop/items/pear?q=a%2Bb+pie';
const r = await send(path,{headers:{region:'west'}});
const item = await r.json();
check('ws','Fetch-based routing','Dispatch a Request object to a mounted GET handler.', 'pear',item.sku);
check('s','Route groups','Compare the mounted path and the same suffix without its prefix.','202/404', r.status+'/'+(await send('/items/pear')).status);
check('s','Route parameters','Resolve two distinct dynamic product keys.','pear/plum',item.sku+'/'+(await (await send('/shop/items/plum')).json()).sku);
check('s','Router middleware','Middleware adds a response header after the action.', 'west',r.headers.get('via-fixture'));
check('s','Request context','Compare two consecutive requests with different region headers.', 'west/local',item.region+'/'+(await (await send(path)).json()).region);
check('s','Query decoding','Read a query containing an escaped plus sign and a space.','a+b pie',item.q);
check('s','JSON response helper','Parse the product object and inspect its content type.','application/json:pear',r.headers.get('content-type')+':'+item.sku);
check('s','Custom status codes','Set the status of a JSON action response.',202,r.status);
const head = await send(path,{method:'HEAD'});
check('s','HEAD requests','HEAD on the GET route must preserve status and suppress the body.', '202/0',head.status+'/'+(await head.text()).length);
check('s','HTTP request testing','Dispatch an unregistered method in memory.',405,(await send(path,{method:'DELETE'})).status);
const failed = await send('/fail');
check('s','Custom error handler','Catch an action exception in router middleware and return a custom response.','503:out-of-stock',failed.status+':'+await failed.text());
const submitted = await send('/cart',{method:'POST',body:new URLSearchParams({product:'red pear'})});
check('s','URL-encoded forms','Read a URL-encoded field through formData middleware.', 'red pear',await submitted.text());
const saved = submitted.headers.get('set-cookie').split(';')[0];
const restore = async value => (await send('/cart',{headers:{cookie:value}})).text();
check('s','Cookie sessions','Use a response cookie to re-open a cart, then compare a new visitor.','red pear/empty',await restore(saved)+'/'+await restore(''));
const tag = createCookie('tag',{httpOnly:true});
const tagLine = await tag.serialize('peach');
check('s','Request cookies','Read a specific cookie alongside an unrelated one.', 'peach',await tag.parse('fruit=pear; '+tagLine.split(';')[0]));
check('ws','Cookie management','Serialize an HTTP-only cookie then recover its value.', 'true:peach',String(/httponly/i.test(tagLine))+':'+await tag.parse(tagLine.split(';')[0]));
const signed = await cookie.serialize('kiwi');
check('s','Signed cookies','Serialize a signed value and parse it with the issuing cookie definition.', 'true:kiwi',String(cookie.signed)+':'+await cookie.parse(signed.split(';')[0]));
const f = new FormData();
f.append('product','fig'); f.append('file',new File(['basket-9'],'order.txt'));
const upload = await send('/cart',{method:'POST',body:f});
check('s','Multipart form parsing','Submit a file and field as multipart form data and read both.','basket-9:fig',await upload.text()+':'+await restore(upload.headers.get('set-cookie').split(';')[0]));
const shape = object({name:string()});
check('s','Schema validation','Parse an object with a valid name and one with a numeric name.','true/false',parseSafe(shape,{name:'jam'}).success+'/'+parseSafe(shape,{name:4}).success);
const file = new File(['abcdefghij'],'items.txt',{type:'text/plain',lastModified:1700000000000});
const read = headers => createFileResponse(file, request('/items.txt',{headers}),{acceptRanges:true});
const whole = await read({});
const partial = await read({range:'bytes=2-5'});
check('s','Range requests','Enable acceptRanges and read bytes two through five of a text file.', '206:cdef',partial.status+':'+await partial.text());
check('s','MIME sniffing protection','Inspect file response nosniff header.', 'nosniff',whole.headers.get('x-content-type-options'));
const etag = whole.headers.get('etag');
check('s','Cache validators','Compare nonempty ETags across two reads of the same file.',true,Boolean(etag && etag===(await read({})).headers.get('etag')));
const cached = await read({'if-none-match':etag});
check('s','Conditional GET','Repeat a file request with its ETag.','304:0',cached.status+':'+(await cached.text()).length);
const redirect = createRedirectResponse('/fruit',303);
check('ws','Server-side redirects','Build a 303 response to a relative URL.', '303:/fruit',redirect.status+':'+redirect.headers.get('location'));
const compressed = await compressResponse(new Response('basket'.repeat(900)),request('/',{headers:{'accept-encoding':'gzip'}}));
check('s','Compression negotiation','Request gzip for a compressible response.','gzip',compressed.headers.get('content-encoding'));
check('s','Response compression','Decode the compressed response and compare all 5,400 original bytes.',true,gunzipSync(await compressed.arrayBuffer()).toString()==='basket'.repeat(900));
