// Run the two Vite Fetch builds on loopback with their emitted client assets.
import {createServer} from 'node:http';
import {readdirSync,readFileSync} from 'node:fs';
import app from '__APP__';
const files=new Set(readdirSync('dist/client',{recursive:true}).filter(f=>!f.split('/').some(s=>s.startsWith('.'))));
const contentTypes={js:'text/javascript',mjs:'text/javascript',css:'text/css',json:'application/json',svg:'image/svg+xml'};
const port=Number(process.argv[2]);
createServer(async(req,res)=>{
  try {
    const url=new URL(req.url,'http://127.0.0.1:'+port);
    const path=url.pathname.slice(1);
    if(req.method!=='GET'&&req.method!=='HEAD'){res.writeHead(405);res.end();return;}
    if(files.has(path)&&/\.\w+$/.test(path)){
      const body=readFileSync('dist/client/'+path);
      res.writeHead(200,{'content-type':contentTypes[path.split('.').pop()]||'application/octet-stream'});
      res.end(body);
      return;
    }
    const reply=await app.fetch(new Request(url,{method:req.method,headers:req.headers}));
    res.statusCode=reply.status;
    for(const [key,value] of reply.headers)res.setHeader(key,value);
    if(reply.body)for await(const data of reply.body)res.write(data);
    res.end();
  } catch(error) {
    console.error(error);res.statusCode=500;res.end('Could not load the catalogue');
  }
}).listen(port,'127.0.0.1');
