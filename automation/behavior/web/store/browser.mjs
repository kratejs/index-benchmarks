// Serve only the generated static files. Never load remote resources.
import {createServer} from 'node:http';
import {readFileSync} from 'node:fs';
import {once} from 'node:events';
import {chromium} from 'playwright';
import {files,write} from './fixture.mjs';
const mime = {
  js:'text/javascript',mjs:'text/javascript',css:'text/css',html:'text/html',
  svg:'image/svg+xml',json:'application/json',txt:'text/plain',ico:'image/x-icon',
};
export async function shop(root, validate, {reveal=false,article='/',product='/pear/',variant='normal'}={}) {
  const allowed = new Set(files(root).filter(s=>!s.split('/').some(part=>part.startsWith('.'))));
  const server=createServer((req,res)=>{
    const path = new URL(req.url,'http://localhost').pathname.slice(1);
    const key = path.endsWith('/') || !path ? path+'index.html' : path;
    if(!allowed.has(key)){res.writeHead(404);res.end();return;}
    const type=mime[key.split('.').pop()]||'application/octet-stream';
    try {
      const body=readFileSync(root+'/'+key);
      res.writeHead(200,{'Content-Type':type,'Content-Length':body.length});res.end(body);
    } catch {res.writeHead(404);res.end();}
  });
  server.listen(0,'127.0.0.1');await once(server,'listening');
  const origin='http://127.0.0.1:'+server.address().port;
  let browser;
  try {
    browser=await chromium.launch({args:['--disable-background-networking']});
    const report={browser:browser.version(),variant,scriptResponses:[],samples:[]};
    let phase;
    async function open(url,stage,javaScriptEnabled=true) {
      const page=await browser.newPage({javaScriptEnabled,viewport:{width:940,height:700},serviceWorkers:'block'});
      page.setDefaultTimeout(10000);
      await page.route('**/*',route=>new URL(route.request().url()).origin===origin?route.continue():route.abort());
      page.on('pageerror',err=>console.error(err.message));
      page.on('response',r=>{
        const path=new URL(r.url()).pathname;
        const type=(r.headers()['content-type']||'');
        if(!r.ok())console.error('HTTP',r.status(),path);
        if(r.ok() && /javascript/.test(type))
          report.scriptResponses.push({phase,path,bytes:Number(r.headers()['content-length'])});
      });
      phase=stage;
      const r=await page.goto(origin+url,{waitUntil:'networkidle'});
      if(r.status()!==200)throw new Error(stage+' returned HTTP '+r.status());
      return page;
    }
    async function record(page) {
      const js=report.scriptResponses.filter(r=>r.phase===phase);
      report.samples.push({phase,scriptResponses:js.length,scriptBytes:js.reduce((n,r)=>n+r.bytes,0),
        quantity:await page.locator('#qty').count()?await page.locator('#qty').textContent():null});
    }
    const post=await open(article,'article');
    const text=await post.locator('body').innerText();
    await record(post);await post.close();
    const disabled=await open(product,'no-script',false);
    const heading=await disabled.locator('h1').innerText();
    const initial=await disabled.locator('#qty').textContent();
    await record(disabled);await disabled.close();
    const page=await open(product,'product');
    const button=page.getByRole('button',{name:'Add pear',exact:true});
    const headingNode=await page.locator('h1').elementHandle();
    await record(page);
    if(reveal) {
      phase='reveal';
      await button.scrollIntoViewIfNeeded();
      await page.locator('astro-island:not([ssr])').waitFor({state:'attached'});
      await page.waitForLoadState('networkidle');await record(page);
    }
    const counts=[];
    for(let i=1;i<=2;i++){
      phase='click-'+i;
      await button.click();
      await page.waitForFunction(n=>document.querySelector('#qty').textContent===String(n),i+1);
      counts.push(await page.locator('#qty').textContent());
      await record(page);
    }
    const same=await headingNode.evaluate(e=>document.querySelector('h1')===e);
    console.log('RESOURCES',JSON.stringify(report));
    write('resources-'+process.pid+'-'+variant+'.json',JSON.stringify(report,null,2)+'\n');
    await validate({page,report,initial,heading,counts,same,text});
  } finally {
    if(browser)await browser.close();
    server.closeAllConnections();server.close();await once(server,'close');
  }
}
