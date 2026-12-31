// Keep the static storefront and the live form deployment as distinct builds.
import {chromium} from 'playwright';
import {readFileSync,existsSync,unlinkSync} from 'node:fs';
import {write,serve} from './fixture.mjs';
export async function changes(replacements,fn) {
  const before=new Map();
  try {
    for(const [file,source] of Object.entries(replacements)) {
      before.set(file,existsSync(file)?readFileSync(file):null);
      write(file,source);
    }
    await fn();
  } finally {
    for(const [file,body] of before) {
      if(body!==null)write(file,body);
      else if(existsSync(file))unlinkSync(file);
    }
  }
}
export async function app(argv,fn) {
  await serve(argv,async (get,origin)=>{
    const browser=await chromium.launch({args:['--disable-background-networking']});
    try {
      async function visit(path,javaScriptEnabled=false) {
        const page=await browser.newPage({javaScriptEnabled,serviceWorkers:'block'});
        page.setDefaultTimeout(9500);
        page.on('pageerror',err=>console.error(err.message));
        await page.route('**/*',route=>new URL(route.request().url()).origin===origin?route.continue():route.abort());
        const response=await page.goto(origin+path,{waitUntil:'networkidle'});
        if(!response.ok())throw Error('HTTP '+response.status()+' at '+path);
        return page;
      }
      await fn(visit,get,origin);
    } finally {await browser.close();}
  });
}
export async function reserve(page,value) {
  await page.locator('input[name=count]').fill(String(value));
  const post=page.waitForResponse(r=>r.request().method()==='POST');
  await page.getByRole('button',{name:'Reserve',exact:true}).click();
  return await post;
}
