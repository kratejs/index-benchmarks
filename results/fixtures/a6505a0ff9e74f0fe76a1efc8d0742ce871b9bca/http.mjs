// Check equivalent observable behaviour. Keep provider identity separate from the pass/fail signal.
import assert from 'node:assert/strict';
import {writeFileSync,readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {once} from 'node:events';
import express from 'express';
import cors from 'cors';
import helmet from 'helmet';
import Fastify from 'fastify';
import fastifyCors from '@fastify/cors';
import fastifyHelmet from '@fastify/helmet';
import {Hono} from 'hono';
import {cors as honoCors} from 'hono/cors';
import {secureHeaders} from 'hono/secure-headers';
import {serve} from '@hono/node-server';

const host='127.0.0.1', origin='https://example.org',port=0;
const reports={};
for(const id of ['express','fastify','hono']){
  let server,close;
  if(id==='express'){
    const app=express();
    app.use(cors({origin}),helmet(),express.json());
    app.get('/entry/:key',(req,res)=>res.json({key:req.params.key,q:req.query.q}));
    app.post('/echo',(req,res)=>res.status(201).json(req.body));
    server=app.listen(port,host);
  }else if(id==='fastify'){
    const app=Fastify();
    await app.register(fastifyCors,{origin});
    await app.register(fastifyHelmet);
    app.get('/entry/:key',async req=>({key:req.params.key,q:req.query.q}));
    app.post('/echo',async(req,res)=>res.code(201).send(req.body));
    await app.listen({host,port});
    server=app.server;close=()=>app.close();
  }else{
    const app=new Hono();
    app.use(honoCors({origin}),secureHeaders());
    app.get('/entry/:key',c=>c.json({key:c.req.param('key'),q:c.req.query('q')}));
    app.post('/echo',async c=>c.json(await c.req.json(),201));
    server=serve({fetch:app.fetch,hostname:host,port});
  }
  if(!server.listening)await once(server,'listening');
  try{
    const request=(url,options={})=>fetch('http://'+host+':'+server.address().port+url,{signal:AbortSignal.timeout(5000),...options});
    const checks={};
    for(let round=0;round<2;round++){
      const body={revision:round,message:'café 🌙'};
      const r=await request('/entry/a%20b?q=a%2Bb',{headers:{origin}});
      assert.equal(r.status,200);
      const value=await r.json();
      const p=await request('/echo',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body)});
      const echoed=await p.json();
      const preflight=await request('/echo',{method:'OPTIONS',headers:{origin,'access-control-request-method':'POST'}});
      const missing=await request('/missing');
      const results={
        'Route parameters':value.key==='a b',
        'Query decoding':value.q==='a+b',
        'JSON response helper':r.headers.get('content-type')?.startsWith('application/json')===true,
        'JSON request binding':echoed.revision===round&&echoed.message===body.message,
        'Custom status codes':p.status===201,
        'Unmatched route returns 404':missing.status===404,
        'Cross-origin requests':r.headers.get('access-control-allow-origin')===origin,
        'CORS preflight':preflight.ok&&preflight.headers.get('access-control-allow-methods')?.includes('POST')===true,
        'MIME sniffing protection':r.headers.get('x-content-type-options')==='nosniff'
      };
      for(const [name,ok] of Object.entries(results))(checks[name]??=[]).push(ok?'pass':'mismatch');
      await missing.body?.cancel();await preflight.body?.cancel();
    }
    reports[id]={version:JSON.parse(readFileSync('node_modules/'+id+'/package.json')).version,tests:checks};
  }finally{
    if(close)await close();else await new Promise(resolve=>server.close(resolve));
  }
}
writeFileSync('http-probes.json',JSON.stringify({node:process.version,revision:process.env.GITHUB_SHA,lock:createHash('sha256').update(readFileSync('package-lock.json')).digest('hex'),reports},null,2));
