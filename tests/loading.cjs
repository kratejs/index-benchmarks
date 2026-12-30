// Serve local files through Playwright's route interceptor. No server or external network.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const {chromium}=require('playwright');
const root=path.resolve('private-runs/local-site');
const base='http://127.0.0.1:47819/index.html';

(async()=>{
  const browser=await chromium.launch();
  try{
    const p=await browser.newPage();
    const errors=[],requests=[];
    p.setDefaultTimeout(5000);
    p.on('pageerror',e=>errors.push(e.message));
    let fail='',slow='',release;
    const gate=new Promise(resolve=>{release=resolve});
    await p.route('**/*',async route=>{
      const url=new URL(route.request().url());
      if(url.origin!==new URL(base).origin)return route.abort();
      const name=url.pathname.slice(1);
      const file=path.resolve(root,name);
      if(!file.startsWith(root+path.sep)||!fs.existsSync(file))return route.abort();
      if(name.startsWith('results/')){
        requests.push(name);
        if(fail&&name.includes(fail)){fail='';return route.abort()}
        if(slow&&name.includes(slow))await gate;
      }
      await route.fulfill({path:file});
    });
    for(const page of ['?page=news','?page=methodology','?page=metrics','?sheet=all']){
      await p.goto(base+page);
      assert.deepEqual(requests,[]);
    }
    await p.goto(base);
    assert.deepEqual(requests,['results/web/2026-12-28.js']);
    const initial=await p.evaluate(()=>cohort.plan);
    assert.match(p.url(),new RegExp(initial));
    assert.ok(await p.evaluate(()=>db.results.every(c=>c.track==='web'&&c.date==='2026-12-28')));
    await p.click('#view-history');
    await p.waitForSelector('.trend-table');
    assert.equal(requests.length,2);
    assert.match(requests[1],/^results\/web\/history-/);
    await p.click('#view-table');
    await p.click('#study-picker');
    await p.waitForSelector('.study-item');
    assert.equal(requests[2],'results/web/archive.js');
    await p.locator('.study-item').filter({hasText:'28 Nov'}).locator('button').click();
    await p.waitForFunction(()=>cohort.date==='2026-11-28');
    assert.equal(requests[3],'results/web/2026-11-28.js');
    const link=p.url();
    requests.length=0;
    await p.goto(link);
    assert.deepEqual(requests,['results/web/2026-11-28.js']);
    assert.equal(await p.evaluate(()=>cohort.date),'2026-11-28');
    slow='results/server/';
    await p.click('[data-sheet=server]');
    await p.waitForSelector('main[aria-busy=true]');
    await p.click('[data-sheet=runtime]');
    await p.waitForFunction(()=>cohort.track==='runtime');
    release();
    await p.waitForFunction(()=>pendingDatasets.size===0);
    assert.equal(await p.evaluate(()=>cohort.track),'runtime');
    fail='results/native/';
    await p.click('[data-sheet=native]');
    await p.waitForSelector('.dataset-message button');
    assert.equal(await p.evaluate(()=>cohort.track),'runtime');
    await p.click('.dataset-message button');
    await p.waitForFunction(()=>cohort.track==='native');
    await p.click('[data-sheet=runtime]');
    assert.equal(await p.evaluate(()=>cohort.track),'runtime');
    assert.equal(requests.filter(name=>name.startsWith('results/runtime/')).length,1);
    assert.deepEqual(errors,[]);
    for(const name of new Set(requests)){
      const src=fs.readFileSync(path.join(root,name),'utf8');
      vm.runInNewContext(src,{location:{protocol:'https:',hostname:'example.org'},
        window:{registerResults:()=>assert.fail('Private dataset loaded on a public origin')}});
    }
    console.log('Workload, date and history loading, direct links, race recovery, retries, cache and private guards passed.');
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
