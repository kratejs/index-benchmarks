import {spawnSync} from 'node:child_process';
import {write,check} from './fixture.mjs';
export {write,read,files,check,build,serve,port} from './fixture.mjs';
export {hosted} from './host.mjs';

export async function browser(origin,fn) {
  const {chromium}=await import(process.env.DEPTH_CHROMIUM||'playwright');
  const b=await chromium.launch({args:['--disable-background-networking']});
  const log=[];
  async function open(path,options={}) {
    const page=await b.newPage({serviceWorkers:'block',...options});
    await page.route('**/*',r=>new URL(r.request().url()).origin===origin?r.continue():r.abort());
    page.on('response',r=>log.push({path:new URL(r.url()).pathname,method:r.request().method(),status:r.status()}));
    page.setDefaultTimeout(9000);
    const r=await page.goto(origin+path,{waitUntil:'networkidle'});
    if(!r.ok())throw Error(path+' returned '+r.status());
    return page;
  }
  try{await fn(open,log);} finally{await b.close();}
}

export function cli(cmd,args,options={}) {
  const result=spawnSync('node_modules/.bin/'+cmd,args,{encoding:'utf8',timeout:150000,maxBuffer:8*1024*1024,...options});
  if(result.error)throw result.error;
  const text=result.stdout+result.stderr;
  return {code:result.status,text};
}

// Compare a valid and an invalid destination against the generated route declarations.
export function types(file,valid,invalid,args=['--noEmit','--pretty','false']) {
  write(file,valid);
  const yes=cli('tsc',args);
  write(file,invalid);
  const no=cli('tsc',args);
  write(file,valid);
  if(yes.code!==0||no.code===0||!no.text.includes('error TS')) {
    console.error('Typed-link diagnostics:',yes.text.slice(0,700),no.text.slice(0,400));
    return false;
  }
  const errors=no.text.split('\n').filter(line=>line.includes('error TS'));
  return errors.length>0&&errors.every(x=>x.includes(file));
}

export async function chunks(response,first,last) {
  if(!response.ok)throw Error('Unexpected HTTP '+response.status);
  let text='',initial=false,final=false;
  for await(const chunk of response.body){
    text+=Buffer.from(chunk).toString();
    if(text.includes(first)&&!text.includes(last))initial=true;
    if(text.includes(last))final=true;
  }
  if(!initial||!final)console.error('Stream diagnostic',initial,final,text.slice(-200));
  return initial&&final;
}
