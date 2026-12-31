// Loopback test host for static output and Fetch handlers. No framework credit
// is assigned for HTTP adaptation, static delivery or script MIME handling here.
import {createServer} from 'node:http';
import {once} from 'node:events';
import {readFileSync} from 'node:fs';
import {files} from './fixture.mjs';
const mime={css:'text/css',js:'text/javascript',mjs:'text/javascript',json:'application/json',
 html:'text/html',txt:'text/plain',svg:'image/svg+xml',png:'image/png',xml:'application/xml'};
export async function hosted({dir,handler,fallback},fn) {
  const allowed=new Set(dir?files(dir).filter(name=>!name.split('/').some(s=>s.startsWith('.'))):[]);
  const server=createServer(async (req,res)=>{
    try {
      const url=new URL(req.url,origin);
      const key=url.pathname.slice(1);
      const candidates = [key,key+'index.html',key+'/index.html'].filter(k=>allowed.has(k)&&/\.\w+$/.test(k));
      const path=candidates[0]??fallback;
      if(path&&allowed.has(path)) {
        const body=readFileSync(dir+'/'+path);
        res.writeHead(200,{'content-type':mime[path.split('.').pop()]||'application/octet-stream'});res.end(body);
      } else if(handler) {
        const body=['GET','HEAD'].includes(req.method)?undefined:req;
        const response=await handler(new Request(url,{method:req.method,headers:req.headers,body,duplex:'half'}));
        res.statusCode=response.status;
        for(const [name,value] of response.headers)if(name!=='set-cookie')res.setHeader(name,value);
        if(response.headers.has('set-cookie'))res.setHeader('set-cookie',response.headers.getSetCookie());
        if(response.body)for await(const chunk of response.body)res.write(chunk);
        res.end();
      } else {res.writeHead(404);res.end('No file');}
    } catch(error) {console.error(error);res.statusCode=500;res.end('Host error');}
  });
  server.listen(0,'127.0.0.1');await once(server,'listening');
  const origin='http://127.0.0.1:'+server.address().port;
  try {await fn(origin);}
  finally {server.closeAllConnections();server.close();await once(server,'close');}
}
