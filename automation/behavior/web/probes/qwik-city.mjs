import {check} from './check.mjs';
import {requestHandler} from '@builder.io/qwik-city/middleware/request-handler';
import {_serializeData,_deserializeData,_verifySerializable} from '@builder.io/qwik';
const origin='http://localhost';
const endpoint={
  onRequest(ev) {
    ev.sharedMap.set('region',ev.request.headers.get('region')||'local');
    ev.headers.set('x-product', ev.params.sku);
  },
  onGet(ev) {
    if(ev.params.sku==='old')throw ev.redirect(303,'/fruit/pear');
    ev.cacheControl({public:true,maxAge:120});
    ev.json(202,{name:ev.params.sku, q:ev.query.get('q'), region:ev.sharedMap.get('region'),
        cart:ev.cookie.get('cart')?.value, env:ev.env.get('SHOP')});
  },
  onHead(ev) {ev.send(204,null);},
  async onPost(ev) {
    const body=await ev.parseBody();
    ev.json(201,{name:body.name, file:await body.upload?.text()});
  }
};
async function send(path,init) {
  const request=new Request(origin+'/fruit/'+path,init);
  const result=await requestHandler({
    mode:'server',url:new URL(request.url),request,platform:{},getClientConn:()=>({}),
    env:{get:key=>key==='SHOP'?'market':undefined},
    getWritableStream(status,headers,cookie,resolve) {
      const stream=new TransformStream();
      if(status===204)resolve(new Response(null,{status,headers}));
      else resolve(new Response(stream.readable,{status,headers}));
      return stream.writable;
    }
  },{qwikCityPlan:{routes:[['/fruit/[sku]',[async()=>endpoint]]]}},{_serializeData,_deserializeData,_verifySerializable});
  const response=await result.response;
  const text=await response.text();
  const error=await result.completion;
  if(error) throw error;
  return {status:response.status,headers:response.headers,text,data:text && JSON.parse(text)};
}
const r=await send('kiwi?q=a%2Bb+pie',{headers:{region:'west',cookie:'cart=orange'}});
check('s','Route parameters','Read a dynamic parameter from the Qwik City request event.','kiwi',r.data.name);
check('s','Request middleware','Set a response header in onRequest before onGet.','kiwi',r.headers.get('x-product'));
check('s','Request context','Compare sharedMap values in requests with and without a region header.','west/local',r.data.region+'/'+(await send('pear')).data.region);
check('s','JSON response helper','Use event.json to return an object with the expected content type.','application/json:kiwi',r.headers.get('content-type').split(';')[0]+':'+r.data.name);
check('s','Custom status codes','Return a nondefault JSON response status.',202,r.status);
check('s','Request cookies','Read the cart value from the request event cookie API.','orange',r.data.cart);
check('s','Query decoding','Decode a query with a plus sign and a space.', 'a+b pie',r.data.q);
check('s','Environment variables','Read a runtime variable through the request event adapter.','market',r.data.env);
check('s','Response headers','Set a cache-control header through the event API.',true,r.headers.get('cache-control')?.includes('max-age=120'));
const redirect=await send('old');
check('s','Server-side redirects','Follow the event redirect response up to its Location header.', '303:/fruit/pear',redirect.status+':'+redirect.headers.get('location'));
const head=await send('pear',{method:'HEAD'});
check('s','HEAD requests','Dispatch a HEAD request to an explicit onHead callback.','204:0',head.status+':'+head.text.length);
const post=(body,headers={})=>send('pear',{method:'POST',body,headers:{origin,...headers}});
check('s','JSON request binding','Parse JSON in a Qwik City endpoint.', 'fig',(await post(JSON.stringify({name:'fig'}),{'content-type':'application/json'})).data.name);
check('s','URL-encoded forms','Parse encoded form fields through event.parseBody.','red pear',(await post(new URLSearchParams({name:'red pear'}))).data.name);
const file=new FormData();file.set('name','jam');file.set('upload',new File(['item-7'],'order.txt'));
const upload=await post(file);
check('s','Multipart form parsing','Parse an uploaded file and a text field.', 'jam:item-7',upload.data.name+':'+upload.data.file);
