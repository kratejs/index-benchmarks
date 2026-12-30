// A single HTTP/1.1 worker bound only to IPv4 loopback, with the same response contract.
const host='127.0.0.1', port=0;
function record(key){
  const id=Number(key);
  return Number.isInteger(id)&&id>=0&&id<1000?[200,{id,label:'Record '+id,group:id%7}]:[400,{error:'Invalid record'}];
}
function ready(server){
  process.send(server.address().port);
}
switch(process.argv[2]){
  case 'express':{
    const app=(await import('express')).default();
    app.disable('x-powered-by');
    app.disable('etag');
    app.get('/records/:key',(req,res)=>{
      const [code,data]=record(req.params.key);
      res.status(code).json(data);
    });
    const server=app.listen(port,host,()=>ready(server));
    break;
  }
  case 'fastify':{
    const app=(await import('fastify')).default();
    app.get('/records/:key',(req,res)=>{
      const [code,data]=record(req.params.key);
      res.code(code).send(data);
    });
    await app.listen({host,port});
    ready(app.server);
    break;
  }
  case 'hono':{
    const {Hono}=await import('hono');
    const {serve}=await import('@hono/node-server');
    const app=new Hono();
    app.get('/records/:key',ctx=>{
      const [code,data]=record(ctx.req.param('key'));
      return ctx.json(data,code);
    });
    serve({fetch:app.fetch,port,hostname:host},addr=>process.send(addr.port));
    break;
  }
  default: throw Error('Unknown server');
}
