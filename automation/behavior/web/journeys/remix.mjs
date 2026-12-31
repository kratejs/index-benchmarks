import {check,write} from './fixture.mjs';
import {hosted} from './host.mjs';
import {client} from './client.mjs';
import {createRouter} from 'remix/router';
import {form,route} from 'remix/routes';
import {createElement as h} from 'remix/component';
import {jsx} from 'remix/component/jsx-runtime';
import {renderToString,renderToStream} from 'remix/component/server';
import {createAssetServer} from 'remix/assets';
import {session} from 'remix/middleware/session';
import {createCookieSessionStorage} from 'remix/session-storage/cookie';
import {createCookie} from 'remix/cookie';
import {formData} from 'remix/middleware/form-data';
write('app/Cart.js',`import {clientEntry,createElement as h,on} from 'remix/component';
export const Cart=clientEntry(import.meta.url,function Cart(handle){
 let n=handle.props.start;
 return ()=>h('button',{mix:on('click',()=>{n++;handle.update()})},'Pears '+n);
});`);
write('app/start.ts',`import {run} from 'remix/component';
const storeName:string='Orchard';
document.title=storeName;
run({async loadModule(url,name){return (await import(url))[name]}});
`);
write('app/style.css','@import "./heading.css";\nbutton { color: navy; }');
write('app/heading.css','h1 {color:rgb(10,30,50)}');
const {Cart}=await import('./app/Cart.js');
const config={basePath:'/ui',allowPackages:['remix'],allowFiles:['app/**'],watch:false};
const assets=createAssetServer({...config,fingerprint:true,minify:true});
const source=createAssetServer({...config,sourceMaps:'inline'});
try {
  const fetchAsset=(a,url)=>a.fetch(new Request('http://localhost'+url));
  const module=await assets.getHref('app/start.ts');
  const css=await assets.getHref('app/style.css');
  const component=await assets.getHref('app/Cart.js');
  const map=await assets.getImportMap(['app/start.ts','app/Cart.js']);
  const asset=await fetchAsset(assets,module);
  const compiled=await asset.text();
  const debug=await (await fetchAsset(source,await source.getHref('app/start.ts'))).text();
  check('t','Public path configuration','Map an allowed client entry into the configured asset namespace.',true,module.startsWith('/ui/'));
  check('t','Asset fingerprints','Inspect the URL and immutable response header with watching disabled.',true,
    module.includes('.@')&&asset.headers.get('cache-control').includes('immutable'));
  check('t','Source maps','Look for an embedded source map in the separate debug asset response.',true,debug.includes('sourceMappingURL=data:'));
  check('t','Minification','Compare production script size with the same transformed script excluding the inline debug map.',
    true,compiled.length<debug.split('//# sourceMappingURL')[0].length);
  const routes=route({orders:form('orders'),stock:'/stock/:sku'});
  const cookie=createCookie('cart',{secrets:['example-session-value']});
  const app=createRouter({middleware:[
    session(cookie,createCookieSessionStorage()),
    formData({uploadHandler:async file=>'receipt-'+await file.text()})
  ]});
  const html=body=>new Response(body,{headers:{'content-type':'text/html; charset=utf-8'}});
  app.get('/ui/*',ctx=>assets.fetch(ctx.request));
  app.get('/',()=>html(renderToStream(h('html',null,h('head',null,
    jsx('script',{type:'importmap',children:JSON.stringify(map)}),h('link',{rel:'stylesheet',href:css})),
    h('body',null,h('h1',null,'Fruit shop'),h(Cart,{start:1}),jsx('script',{type:'module',src:module}))),
    {resolveClientEntry:()=>({href:component,exportName:'Cart'})})));
  app.get(routes.orders.index,async ()=>html(await renderToString(h('form',{
    action:routes.orders.action.href(),method:'post',enctype:'multipart/form-data'},
    h('input',{name:'count'}),h('input',{type:'file',name:'note'}),h('button',null,'Reserve')))));
  app.post(routes.orders.action,ctx=>{
    const fields=ctx.get(FormData);ctx.session.set('count',fields.get('count'));
    return html('<p>'+Number(fields.get('count'))+':'+(fields.get('note')==='receipt-blue'?'blue':'other')+'</p>');
  });
  app.get(routes.stock,ctx=>Response.json({sku:ctx.params.sku,count:ctx.session.get('count')||'0'}));
  await hosted({handler:r=>app.fetch(r)},async origin=>client(origin,async (open,log)=>{
    const page=await open('/',{javaScriptEnabled:false});
    check('ws','Server rendering','Render a Remix component in a GET handler and inspect the button without browser JavaScript.',
      'Pears 1',await page.locator('button').innerText());
    const form=await open('/orders',{javaScriptEnabled:false});
    await form.locator('[name=count]').fill('3');
    await form.locator('[type=file]').setInputFiles({name:'note.txt',mimeType:'text/plain',buffer:Buffer.from('blue')});
    await form.locator('button').click();
    const posted=await form.locator('p').innerText();
    check('w','Form handling','Submit to the route map’s form action URL and parse its quantity.', '3',posted.split(':')[0]);
    check('ws','Server-side form submission','Request a GET order form and submit its native POST to the paired handler.',
      true,log.some(r=>r.method==='POST'&&r.path==='/orders')&&posted.startsWith('3:'));
    check('ws','File uploads','Read a multipart upload through a custom handler that prefixes its text.', 'blue',posted.split(':')[1]);
    const url=origin+routes.stock.href({sku:'pear'});
    const item=await (await form.request.get(url)).json();
    const fresh=await (await page.request.get(url)).json();
    check('ws','Session management','Compare two isolated browser contexts after storing a quantity through session middleware.',
      '3/0',item.count+'/'+fresh.count);
    check('ws','API routes','Read JSON stock for a dynamic product route.', 'pear',item.sku);
    const hydrated=await open();
    check('t','TypeScript compilation','Execute a typed browser entry compiled on request.', 'Orchard',await hydrated.title());
    check('t','Asset pipeline','Check both compiled scripts and imported styles in the browser.',true,
      log.some(r=>r.path===module&&r.status===200)&&log.some(r=>r.path===css&&r.status===200));
    check('t','CSS compilation','Read the heading colour after resolving a relative CSS import.', 'rgb(10, 30, 50)',
      await hydrated.locator('h1').evaluate(el=>getComputedStyle(el).color));
    const before=await hydrated.locator('h1').elementHandle();
    await hydrated.locator('button').click();
    await hydrated.getByText('Pears 2').waitFor();
    check('t','ES modules','Use an asset-generated import map to load the interactive Remix module.',true,
      log.some(r=>r.path===component&&r.status===200));
    check('w','Partial hydration','Click the hydrated clientEntry cart and keep the separate server heading node.',true,
      await before.evaluate(h=>document.querySelector('h1')===h));
    await hydrated.locator('button').click();await hydrated.getByText('Pears 3').waitFor();
    check('w','State management','Update a setup variable through two handle.update calls.', 'Pears 3',await hydrated.locator('button').innerText());
  }));
} finally {await assets.close();await source.close();}
