import {execFileSync,spawn} from 'node:child_process';
import {readFileSync,mkdirSync,writeFileSync,readdirSync,existsSync,rmSync} from 'node:fs';
import {createServer} from 'node:net';
import {dirname,resolve} from 'node:path';
import {once} from 'node:events';
import {setTimeout as sleep} from 'node:timers/promises';
export {check} from './check.mjs';
export const read = name=>readFileSync(name,'utf8');
export const files = dir=>existsSync(dir)?readdirSync(dir,{recursive:true}):[];
export const write = (name,content)=>{
  mkdirSync(dirname(name),{recursive:true});
  writeFileSync(name,content);
};
export function build(dir,cmd,...args) {
  if (!/^[.\w-]+$/.test(dir) || dir==='.' || dir==='..') throw new Error(dir);
  rmSync(dir,{recursive:true,force:true});
  const file=resolve('node_modules/.bin/'+cmd);
  execFileSync(file,args,{timeout:150000,stdio:['ignore','pipe','inherit'],maxBuffer:1024*1024*6});
}
export async function port() {
  const s=createServer();
  s.listen(0,'127.0.0.1');await once(s,'listening');
  const p=s.address().port;s.close();await once(s,'close');return p;
}
export async function serve(argv,tests) {
  const p = await port();
  const origin = 'http://127.0.0.1:'+p;
  const server=spawn(process.execPath,argv.map(s=>s.replace('%PORT%',String(p))),{
    env:{...process.env,PORT:String(p),HOST:'127.0.0.1',HOSTNAME:'127.0.0.1',NITRO_HOST:'127.0.0.1',
      NITRO_PORT:String(p),ORIGIN:origin,NODE_ENV:'production'},stdio:['ignore','inherit','inherit']});
  const get=(path,init={})=>fetch(origin+path,{redirect:'manual',signal:AbortSignal.timeout(8000),...init});
  try {
    for(let i=0;i<100;i++){
      if(server.exitCode!==null)throw new Error('Local server exited '+server.exitCode);
      try { const res=await get('/'); await res.text(); break; }
      catch(error){ if(i===99)throw error; await sleep(100); }
    }
    await tests(get,origin);
  } finally {
    if(server.exitCode===null && !server.signalCode){
      const done=once(server,'exit');server.kill('SIGTERM');
      const timer=setTimeout(()=>server.kill('SIGKILL'),4000);await done;clearTimeout(timer);
    }
  }
}
