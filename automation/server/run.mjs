import {createInterface} from 'node:readline';
import {fork,spawn,execFileSync} from 'node:child_process';
import {once} from 'node:events';
import {createHash} from 'node:crypto';
import {readFileSync,writeFileSync} from 'node:fs';
import {Agent,get} from 'node:http';
import assert from 'node:assert/strict';
import os from 'node:os';

const compiled=process.argv[2]==='compiled';
const tools=compiled?['gin','go-net-http','axum','actix-web']:['express','fastify','hono'], rounds=[];
function request(port,agent,key){
  const start=performance.now();
  return new Promise((resolve,reject)=>{
    const req=get({hostname:'127.0.0.1',port,agent,path:'/records/'+key,timeout:5000},res=>{
      const chunks=[];
      res.on('error',reject);
      res.on('data',b=>chunks.push(b));
      res.on('end',()=>{
        const ms=performance.now()-start;
        try{
          const valid=typeof key==='number';
          assert.equal(res.statusCode,valid?200:400);
          assert.match(res.headers['content-type'],/^application\/json/);
          const expected=valid?{id:key,label:'Record '+key,group:key%7}:{error:'Invalid record'};
          assert.equal(Buffer.concat(chunks).toString(),JSON.stringify(expected));
          resolve(ms);
        }catch(error){reject(error)}
      });
    });
    req.on('error',reject);
    req.on('timeout',()=>req.destroy(Error('Local server timeout')));
  });
}
async function batch(tool,block){
  const go=tool==='gin'||tool==='go-net-http';
  const proc=compiled?spawn(go?'./compiled/records':'./compiled/target/release/'+tool,[tool],{
    env:{...process.env,GOMAXPROCS:'1'},stdio:['ignore','pipe','inherit']
  }):fork('./fixture.mjs',[tool]);
  const agent=new Agent({keepAlive:true,maxSockets:8});
  try{
    const channel=compiled?createInterface({input:proc.stdout}):proc;
    const [value]=await once(channel,compiled?'line':'message',{signal:AbortSignal.timeout(15000)});
    const port=Number(value);
    assert(Number.isInteger(port)&&port>0&&port<65536);
    for(const invalid of ['bad','-1','1000'])await request(port,agent,invalid);
    const times=[];
    async function issue(count,save){
      await Promise.all(Array.from({length:8},async(_,client)=>{
        for(let i=0;i<count;i++){
          const t=await request(port,agent,((8*i+client)*13)%1000);
          if(save)times.push(t);
        }
      }));
    }
    await issue(16,false);
    const start=performance.now();
    await issue(64,true);
    const elapsed=performance.now()-start;
    assert.equal(times.length,512);
    const ordered=times.toSorted((a,b)=>a-b);
    return {tool,block,invalidChecks:3,valid:times.length,elapsedMs:elapsed,
      requestsPerSecond:times.length*1000/elapsed,p95Ms:ordered[Math.ceil(.95*times.length)-1],requestMs:times};
  }finally{
    agent.destroy();
    if(proc.exitCode===null&&proc.signalCode===null){
      const exit=once(proc,'exit');
      proc.kill('SIGTERM');
      await exit;
    }
  }
}
const orders=tools.map((_,i)=>[...tools.slice(i),...tools.slice(0,i)]);
for(const [i,order] of [...orders,...orders.map(seq=>seq.toReversed())].entries()){
  for(const tool of order)rounds.push(await batch(tool,i+1));
  console.log('Completed block',i+1);
}
const result={ranked:false,revision:process.env.GITHUB_SHA,node:process.version,
  ...(compiled?{
    go:execFileSync('go',['version'],{cwd:'compiled',encoding:'utf8'}).trim(),
    rust:execFileSync('rustc',['--version'],{encoding:'utf8'}).trim(),
    locks:Object.fromEntries(['go.mod','go.sum','Cargo.toml','Cargo.lock'].map(k=>
      [k,createHash('sha256').update(readFileSync('compiled/'+k)).digest('hex')]))
  }:{lock:createHash('sha256').update(readFileSync('package-lock.json')).digest('hex')}),
  cpu:os.cpus()[0].model,image:process.env.ImageVersion,connections:8,warmup:128,rounds};
writeFileSync(compiled?'compiled-http.json':'http.json',JSON.stringify(result));
