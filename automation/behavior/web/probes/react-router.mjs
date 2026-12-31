import { check } from './check.mjs';
import {createElement as h} from 'react';
import {renderToString} from 'react-dom/server';
import {createStaticHandler,createStaticRouter,StaticRouterProvider,Outlet,useLoaderData,
        redirect,createCookie,createCookieSessionStorage,createMemoryRouter} from 'react-router';
const routes = [{
  path:'/shop', Component:()=>h('section',null,'Shelf',h(Outlet)), children:[{
    id:'item', path:'item/:sku',
    loader:({params}) => new Response(JSON.stringify({name:params.sku.toUpperCase()}),
      {headers:{'content-type':'application/json','x-store':'east'}}),
    action:async ({request})=>({submitted:(await request.formData()).get('quantity')}),
    Component:()=>h('strong',null,useLoaderData().name)
  },{path:'old',loader:()=>redirect('/shop/item/pear',303)},
  {path:'data',loader:()=>Response.json({count:23})}]
}];
const server = createStaticHandler(routes);
const request = (path,init) => new Request('http://localhost/shop/'+path,init);
const context = await server.query(request('item/pear'));
const router = createStaticRouter(server.dataRoutes,context);
const html = renderToString(h(StaticRouterProvider,{router,context,hydrate:false}));
check('ws','Route parameters','Resolve a nested item URL through the static route handler.','pear',context.matches.at(-1).params.sku);
check('ws','Page data loading','Read a response payload from the matched route loader.','PEAR',context.loaderData.item.name);
check('ws','Server rendering','Render the loaded item with StaticRouterProvider.','<section>Shelf<strong>PEAR</strong></section>',html);
check('w','Nested routes','Render child content inside the parent outlet.',true,html.includes('Shelf<strong>PEAR</strong>'));
const posted = await server.query(request('item/pear',{method:'POST',body:new URLSearchParams({quantity:'7'})}));
check('ws','Server-side form submission','Send an encoded POST to a nested route action.','7',posted.actionData.item.submitted);
const moved = await server.query(request('old'));
check('ws','Server-side redirects','Check the loader redirect status and target.', '303:/shop/item/pear',moved.status+':'+moved.headers.get('location'));
const data = await server.queryRoute(request('data'));
check('ws','API routes','Dispatch a resource loader that has no page component.',23,(await data.json()).count);
const memory = createMemoryRouter([{path:'/'},{path:'/item/:sku'}],{basename:'/store',initialEntries:['/store/']});
await memory.navigate('/item/pear');
check('w','Routing base path','Navigate from a mounted in-memory app to a product.', '/store/item/pear',memory.state.location.pathname);
memory.dispose();
const tag = createCookie('cart',{httpOnly:true,secrets:['test-only-secret']});
const line = await tag.serialize('peach');
check('ws','Cookie management','Serialize a cookie with HTTP-only attributes.',true,/HttpOnly/i.test(line));
check('s','Request cookies','Parse an incoming Cookie header with an unrelated field.','peach',await tag.parse('a=1; '+line.split(';')[0]));
check('s','Signed cookies','Issue and read a signed value through createCookie.', 'true:peach',tag.isSigned+':'+await tag.parse(line.split(';')[0]));
const store = createCookieSessionStorage({cookie:tag});
const session = await store.getSession();
session.set('cart','kiwi');
const saved = await store.commitSession(session);
const loaded = await store.getSession(saved.split(';')[0]);
check('s','Cookie sessions','Recover a cart through a Set-Cookie round trip.', 'kiwi',loaded.get('cart'));
check('ws','Session management','Compare a restored session with an unrelated empty one.', 'kiwi/empty',loaded.get('cart')+'/'+((await store.getSession()).get('cart')||'empty'));
