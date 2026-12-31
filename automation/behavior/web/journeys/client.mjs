import {chromium} from 'playwright';
export async function client(origin,fn) {
  const browser=await chromium.launch({args:['--disable-background-networking']});
  const log=[];
  async function open(path='/',options={}) {
    const page=await browser.newPage({serviceWorkers:'block',...options});
    page.setDefaultTimeout(10000);
    await page.route('**/*',r=>new URL(r.request().url()).origin===origin?r.continue():r.abort());
    page.on('pageerror',err=>console.error('Browser exception:',err.message));
    page.on('response',r=>log.push({path:new URL(r.url()).pathname,status:r.status(),method:r.request().method(),headers:r.request().headers()}));
    const r=await page.goto(origin+path,{waitUntil:'networkidle'});
    if(!r.ok())throw new Error(path+' returned '+r.status());
    return page;
  }
  try {await fn(open,log);}
  finally {await browser.close();}
}
