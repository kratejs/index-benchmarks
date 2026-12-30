// Offline synthetic campaign only. Selectors use the same menu on desktop and mobile.
const {chromium}=require('playwright');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const base=pathToFileURL(process.cwd()+'/private-runs/local-site/index.html').href;
(async()=>{
  const browser=await chromium.launch();
  try{
    const p=await browser.newPage();
    const errors=[];
    p.on('pageerror',e=>errors.push(e.stack));
    p.setDefaultTimeout(4000);
    const fit=async()=>assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),p.url());
    const pick=async(id,name)=>{
      await p.click('#scope-'+id+' + button');
      assert.ok(await p.locator('#mobile-sheet').evaluate(el=>{
        const box=el.getBoundingClientRect();
        return box.left>=0&&box.right<=innerWidth&&box.top>=0&&box.bottom<=innerHeight;
      }));
      await p.locator('.choice-options button').filter({hasText:name}).click();
    };
    for(const width of [1440,768,390,320]){
      await p.setViewportSize({width,height:810});
      await p.goto(base+'?view=table&products=astro,nuxt&lang=TypeScript');
      const original=await p.evaluate(()=>cohort.entries.astro.index);
      assert.equal(await p.locator('#rows :checked').count(),2);
      await p.click('.scope-info');
      assert.equal(await p.locator('.coverage-list li').count(),12);
      assert.match(await p.innerText('.coverage-list'),/Unsupported/);
      assert.match(await p.innerText('.coverage-list'),/Untested/);
      assert.ok(await p.locator('#body').evaluate(el=>el.scrollWidth<=el.clientWidth+1));
      await p.click('#close');
      await p.waitForFunction(()=>!document.getElementById("body").childElementCount);
      await pick('platform','Linux');
      await pick('browser','Gecko');
      await pick('device','Ampere');
      assert.notEqual(await p.evaluate(()=>cohort.entries.astro.index),original);
      assert.equal(await p.locator('#rows :checked').count(),2);
      assert.equal(await p.inputValue('#filter'),'TypeScript');
      assert.equal(await p.locator('#scope-device + button:focus').count(),1);
      assert.deepEqual(await p.evaluate(()=>Object.keys(cohort.cells)),['linux-arm64-gecko']);
      assert.ok(await p.isVisible('#table-panel'));
      await fit();
      await p.click('#show');
      assert.match(await p.innerText('#body'),/Linux · Ampere Altra · Gecko/);
      const link=await p.evaluate(()=>selectionLink('compare',[...chosen].map(id=>db.tools.find(e=>e.id===id))));
      await p.goto(link);
      assert.equal(await p.inputValue('#scope-browser'),'Gecko');
      await p.click('#close');
      await p.waitForFunction(()=>!document.getElementById("body").childElementCount);
      await p.click('#browse-projects');
      const [download]=await Promise.all([p.waitForEvent('download'),p.click('#csv')]);
      assert.match(fs.readFileSync(await download.path(),'utf8'),/equal-platforms-v1.*linux-arm64-gecko=1/);
      await download.delete();
      await p.click('#view-history');
      await p.waitForSelector('.trend-table');
      assert.equal(await p.locator('.trend-table th').count(),8);
      await p.click('#study-picker');
      await p.waitForSelector('.study-item');
      assert.equal(await p.locator('.study-item').count(),6);
      await p.locator('.study-item').nth(1).locator('button').click();
      await p.waitForSelector('main:not([aria-busy])');
      assert.equal(await p.locator('.trend-table th').count(),7);
      assert.equal(await p.inputValue('#scope-browser'),'Gecko');
      await p.click('[data-sheet=server]');
      await p.waitForSelector('main:not([aria-busy])');
      assert.equal(await p.locator('#scope-browser').count(),0);
      assert.equal(await p.inputValue('#scope-device'),'linux-arm64');
      await fit();
      await p.goto(base+'?tool=fresh');
      assert.match(await p.innerText('.no-score'),/Unsupported/);
      assert.equal(await p.locator('a.platform-row').count(),4);
      await p.locator('a.platform-row').filter({hasText:'macOS'}).click();
      await p.waitForSelector('.score-strip');
      assert.equal(await p.inputValue('#scope-platform'),'macOS');
      await pick('browser','WebKit');
      await p.waitForSelector('#scope-browser + button');
      assert.equal(await p.inputValue('#scope-browser'),'WebKit');
      await p.click('.scope-info');
      assert.equal(await p.locator('.coverage-list li').count(),1);
      await p.click('#close');
      await p.waitForFunction(()=>!document.getElementById("body").childElementCount);
      await fit();
    }
    assert.deepEqual(errors,[]);
    console.log('Cross-platform rankings, filter state, archive, exports, profile eligibility and mobile controls passed.');
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
