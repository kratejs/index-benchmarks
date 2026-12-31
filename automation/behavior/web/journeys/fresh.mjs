// Fresh's in-process application handler. No deployed Vite bundle or hydration.
import {check} from './check.mjs';
import {App,HttpError,page} from 'jsr:@fresh/core@2.3.3';
import {h} from 'npm:preact@10.29.8';
const app=new App();
app.onError('*',ctx=>{
  if(ctx.error instanceof HttpError&&ctx.error.status===410)return new Response('No longer sold',{status:410});
  throw ctx.error;
});
app.appWrapper(({Component,state})=>h('html',null,h('head',null,h('title',null,state.title)),h('body',null,h(Component,null))));
app.route('/fruit/:sku',{
  handler:{GET:ctx=>{
    const sku=ctx.params.sku;
    ctx.state.title='Order '+sku;
    return page({name:'Market '+sku,amount:ctx.url.searchParams.get('count')||'1'});
  }},
  component:({data})=>h('main',null,h('h1',null,data.name),h('output',null,data.amount),
    h('form',{method:'post',action:'/reserve'},h('input',{name:'count'}),h('button',null,'Reserve')))
});
app.post('/reserve',async ctx=>{
  const count=Number((await ctx.req.formData()).get('count'));
  return ctx.redirect('/fruit/pear?count='+count,303);
});
app.get('/stock/:sku',ctx=>ctx.json({product:ctx.params.sku,qty:4}));
app.get('/retired',()=>{throw new HttpError(410)});
const appHandler=app.handler();
const get=(path,init)=>appHandler(new Request(new URL(path,'http://localhost'),init));
const pear=await (await get('/fruit/pear')).text();
const plum=await (await get('/fruit/plum')).text();
check('ws','Server rendering','Render different Preact headings in the in-process Fresh handler.',true,
  pear.includes('<h1>Market pear</h1>')&&plum.includes('<h1>Market plum</h1>'));
check('ws','Page data loading','Pass a dynamic product name and quantity through the page helper to a route component.',
  true,pear.includes('Market pear')&&pear.includes('<output>1</output>'));
check('w','Metadata generation','Read route-specific titles set by appWrapper from per-request state.',true,
  pear.includes('<title>Order pear</title>')&&plum.includes('<title>Order plum</title>'));
const post=await get('/reserve',{method:'POST',body:new URLSearchParams({count:'3'})});
const confirmed=await (await get(post.headers.get('location'))).text();
check('ws','Server-side form submission','Submit an encoded quantity to the form route, follow its 303 and read the updated amount.',
  true,pear.includes('action="/reserve"')&&post.status===303&&confirmed.includes('<output>3</output>'));
const retired=await get('/retired');
check('ws','Error handling','Handle an HttpError through a custom onError handler and preserve its status.',
  '410:No longer sold',retired.status+':'+await retired.text());
const stock=await (await get('/stock/pear')).json();
check('ws','API routes','Request structured product data from a GET handler.', 'pear:4',stock.product+':'+stock.qty);
