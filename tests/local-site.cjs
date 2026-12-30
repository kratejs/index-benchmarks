// UI-only checks. The private snapshot never enters the publication builder.
const {chromium}=require('playwright');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const base=pathToFileURL(process.cwd()+'/private-runs/local-site/index.html').href;
const file=fs.readFileSync('private-runs/local-site/snapshot.js','utf8');
const published={window:{},location:{protocol:'https:',hostname:'lksslbh.github.io'}};
vm.runInNewContext(file,published);
assert.equal(published.window.KRATE_INDEX,undefined);
(async()=>{
  const b=await chromium.launch();
  try{
    const p=await b.newPage({viewport:{width:1440,height:945}});
    const errors=[];
    p.on('pageerror',err=>errors.push(err.message));
    p.setDefaultTimeout(3500);
    const count=s=>p.locator(s).count();
    const read=s=>p.locator(s).innerText();
    const fit=async()=>assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),p.url());
    await p.goto(base);
    await p.click('#choose-products');
    await p.click('#clear-group');
    for(const key of ['next-js','astro'])await p.check('.product-options [value="'+key+'"]');
    await p.click('#apply-group');
    assert.equal(await count('.bar-item'),6);
    await p.click('#browse-projects');
    assert.equal(await count('#rows :checked'),2);
    await p.check('#rows [value="krate"]');
    assert.equal(await count('.bar-item'),9);
    await p.click('#show');
    assert.equal(await count('.matrix thead th'),4);
    assert.ok(await count('.matrix .best')>=10);
    const url=await p.evaluate(()=>selectionLink('compare',[...chosen].map(id=>db.tools.find(e=>e.id===id))));
    await p.goto(url);
    assert.equal(await count('dialog[open] .matrix thead th'),4);
    await p.click('#close');
    await p.click('[data-export=speed]');
    const [d]=await Promise.all([p.waitForEvent('download'),p.click('#save-image')]);
    assert.equal(fs.readFileSync(await d.path()).subarray(1,4).toString(),'PNG');
    await d.delete();
    await p.click('#close');
    await p.click('#browse-projects');
    await p.click('#advanced');
    await p.click('[name=rendering] + .mobile-choice');
    await p.locator('.choice-options').getByRole('button',{name:'Static',exact:true}).click();
    assert.equal(await count('#rows tr'),2);
    await p.click('[name=architecture] + .mobile-choice');
    await p.locator('.choice-options').getByRole('button',{name:'Islands',exact:true}).click();
    assert.equal(await count('#rows tr'),1);
    await p.click('[name=deployment] + .mobile-choice');
    await p.locator('.choice-options').getByRole('button',{name:'Edge',exact:true}).click();
    assert.equal(await count('#rows tr'),0);
    await p.click('#reset');
    assert.ok((await p.locator('#facets .mobile-choice').allTextContents()).every(t=>t==='Any'));
    assert.equal(await count('#rows tr'),14);
    await p.click('#filter + .mobile-choice');
    await p.locator('.choice-options').getByRole('button',{name:'TypeScript',exact:true}).click();
    await p.click('#clear-facets');
    assert.equal(await p.inputValue('#filter'),'');
    assert.equal(await count('#rows tr'),14);
    await p.click('#requirements');
    await p.click('[data-preset=balanced]');
    assert.match(await read('#matches'),/Highest Index/);
    await p.click('[data-rank="metric:peak_rss_mib"]');
    assert.equal(await p.getAttribute('#heads th:nth-child(3)','aria-sort'),'ascending');
    for(const w of [320,390,1024,1440]){
      await p.setViewportSize({width:w,height:844});
      await p.goto(base+'?compare=astro,next-js');
      assert.ok(await p.locator('.matrix th').first().evaluate(el=>el.offsetWidth>=85));
      assert.ok(await p.locator('#copy-group').evaluate(el=>parseFloat(getComputedStyle(el).fontSize)>=12));
      await p.click('#close');
      for(const key of ['web','server','native','tooling','engine','runtime']){
        await p.click('[data-sheet="'+key+'"]');
        await p.waitForSelector('main:not([aria-busy])');
        assert.doesNotMatch(await read('main'),/preview|fictional|undefined|NaN/i);
        assert.equal(await count('.lead-grid button'),4);
        assert.equal(await count('.updates a'),3);
        await p.click('#view-history');
        await p.waitForSelector('.trend-table');
        await p.click('#trend-metric + .mobile-choice');
        await p.fill('#mobile-sheet input','peak active');
        await p.click('.choice-options button:visible');
        assert.equal(await p.inputValue('#trend-metric'),'peak_rss_mib');
        assert.ok(await count('polyline')>=2);
        assert.equal(await count('.trend-table tbody tr'),await count('polyline'));
        assert.equal(await count('circle'),6*await count('polyline'));
        if(w<=650)assert.ok(await p.locator('.trend-table td:first-child').first().evaluate(el=>el.offsetWidth>=105));
        await fit();
        await p.click('#view-table');
        if(w<=650){
          await p.click('#order + .mobile-choice');
          await p.locator('.choice-options button').filter({hasText:'Highest Memory'}).click();
          assert.equal(await p.inputValue('#order'),'-axis:memory');
          await p.click('#filter + .mobile-choice');
          await p.keyboard.press('Escape');
          assert.equal(await count('#mobile-sheet[open]'),0);
        }
        await p.click('#advanced');
        if(key==='web'){
          const frames=[];
          for(const selector of ['[name=license] + button','#order + button','#columns']){
            await p.click(selector);
            const frame=await p.locator('#mobile-sheet[open]').evaluate(menu=>{
              const row=menu.querySelector('.choice-options button,.column-options label');
              const box=menu.getBoundingClientRect(),style=getComputedStyle(menu);
              const item=getComputedStyle(row);
              return {border:style.border,radius:style.borderRadius,spacing:item.padding,
                left:Math.round(row.getBoundingClientRect().left-box.left),
                fits:box.left>=0&&box.right<=innerWidth&&box.top>=0&&box.bottom<=innerHeight
                  &&menu.scrollHeight<=menu.clientHeight+1&&item.borderWidth==='0px'};
            });
            assert.ok(frame.fits);
            frames.push(frame);
            if(selector==='#columns')await p.click('#finish-columns');
            else await p.keyboard.press('Escape');
          }
          assert.deepEqual(frames[1],frames[0]);
          assert.deepEqual(frames[2],frames[0]);
        }
        await fit();
      }
    }
    await p.goto(base+'?tool=astro');
    await p.click('#rank-by + .mobile-choice');
    await p.fill('#mobile-sheet input','no-such-metric');
    assert.ok(await p.isVisible('#mobile-sheet [role=status]'));
    await p.fill('#mobile-sheet input','peak active');
    await p.keyboard.press('Enter');
    assert.equal(await p.inputValue('#rank-by'),'peak_rss_mib');
    await p.click('#jump + .mobile-choice');
    await p.keyboard.press('Escape');
    assert.equal(await count('#jump + .mobile-choice:focus'),1);
    await p.click('.history-link');
    await p.waitForSelector('#trend-content');
    assert.equal(await count('polyline'),1);
    assert.deepEqual(errors,[]);
    console.log('Local access guard, linked comparisons, chart download, filters, budgets, leaders and history passed.');
  }finally{await b.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
