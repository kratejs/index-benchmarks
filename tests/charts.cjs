// Directory and UI contracts only. Never load competitors or inject measurement fixtures.
const browser=require('playwright')[process.env.WA_BROWSER||'chromium'];
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {pathToFileURL}=require('node:url');
(async()=>{
 const b=await browser.launch({timeout:20000});
 try{
  const p=await b.newPage({viewport:{width:1440,height:970},colorScheme:'light'});
  const origin=process.env.WEB_ANALYSIS_SITE||pathToFileURL(process.cwd()+'/docs/index.html').href;
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('response',r=>{if(r.status()>=400)errors.push('HTTP '+r.status()+' '+r.url())});
  p.setDefaultTimeout(5000);
  const go=async route=>{await p.goto(origin+route);await p.waitForSelector('main h1')};
  const txt=sel=>p.locator(sel).innerText();
  const count=sel=>p.locator(sel).count();
  const fits=async name=>{
   assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+' page overflow');
   assert.doesNotMatch(await txt('main'),/\b(undefined|NaN|Infinity)\b/);
  };
  const limits=()=>p.locator('.criteria input').evaluateAll(inputs=>inputs.map(i=>i.value));
  const noMeasurements=async()=>{
   assert.equal(await count('.total-score,.metric-row,.point,.measurement,.spread,.sample-tag,#sample-switch,#preview-profile'),0);
   assert.ok(await p.evaluate(()=>!db.results.length&&db.tools.every(e=>entry(e)==null)));
   assert.doesNotMatch(await txt('main'),/out of 100|0–100/i);
   assert.doesNotMatch(await txt('#analysis,#profile'),/fictional|preview only/i);
  };
  await go('');
  assert.equal(await count('meta[name="krate-build"]'),1);
  const counts=await p.evaluate(()=>Object.fromEntries([...document.querySelectorAll('#sheets button')].map(button=>{
   const key=button.dataset.sheet;
   const expected=window.KRATE_INDEX.tools.filter(t=>key==='all'||t.tabs.includes(key)).length;
   return [key,Number(button.querySelector('span').textContent)-expected];
  })));
  const sheets=await p.evaluate(()=>Object.keys(window.KRATE_INDEX.profiles));
  assert.deepEqual(counts,Object.fromEntries([...sheets,'all'].map(key=>[key,0])));
  const offline=await b.newPage({javaScriptEnabled:false,viewport:{width:320,height:760}});
  await offline.goto(origin);
  const repositories=await p.evaluate(()=>window.KRATE_INDEX.tools.map(t=>'https://github.com/'+t.repo));
  assert.deepEqual(await offline.locator('.directory a:visible').evaluateAll(links=>links.map(a=>a.href)),repositories);
  assert.ok(await offline.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await offline.close();
  assert.equal(sheets.length,6);
  const empty=await p.evaluate(()=>!window.KRATE_INDEX.results.length);
  assert.equal(await count('header a[href*="github.com"]'),1);
  const guideToggle=p.locator('#guide-menu summary');
  const guideLinks=p.locator('.guide-links');
  assert.equal(await guideLinks.isVisible(),false);
  await guideToggle.press('Enter');
  await p.keyboard.press('Tab');
  assert.equal(await count('#method:focus'),1);
  await p.keyboard.press('Tab');
  assert.equal(await count('#dictionary:focus'),1);
  await p.keyboard.press('Tab');
  assert.equal(await count('#framework-lab:focus'),1);
  assert.equal(await p.getAttribute('#framework-lab','href'),'lab.html');
  await p.keyboard.press('Escape');
  assert.equal(await guideLinks.isVisible(),false);
  assert.equal(await count('#guide-menu summary:focus'),1);
  await guideToggle.press('Space');
  await p.focus('.head .tools');
  assert.equal(await guideLinks.isVisible(),false);
  assert.match(await p.getAttribute('.tools','href'),/tree\/benchmarking-tools\/tools$/);
  assert.equal(await count('.news-grid>*'),3);
  assert.equal(await count('.updates a'),3);
  const homeStories=await p.locator('.story').evaluateAll(links=>links.map(a=>[a.href,a.querySelector('h3').textContent]));
  assert.equal(homeStories.length,2);
  await p.click('#theme');
  assert.equal(await p.getAttribute('html','data-theme'),'dark');
  assert.ok(await p.locator('#project-links img').evaluateAll(icons=>icons.every(el=>{
   const s=getComputedStyle(el);
   return s.filter.includes('drop-shadow') && s.backgroundColor==='rgba(0, 0, 0, 0)';
  })));
  await p.click('#news-link');
  await p.waitForSelector('.news-row');
  assert.equal(await txt('h1'),'News');
  assert.equal(await count('.guide-title > a'),0);
  assert.equal(await p.getAttribute('#news-link','aria-current'),'page');
  assert.equal(await count('.updates a'),3);
  const newsRows=await p.locator('.news-row').evaluateAll(links=>links.map(a=>[a.href,a.querySelector('h2').textContent]));
  assert.ok(newsRows.length>=4);
  await p.getByRole('button',{name:'Framework news'}).click();
  assert.deepEqual(await p.locator('.news-row:visible h2').allTextContents().then(items=>items.slice(0,2)),homeStories.map(s=>s[1]));
  await p.getByRole('button',{name:'Guides'}).click();
  assert.ok(await count('.news-row:visible')>0);
  await p.getByRole('button',{name:'All posts'}).click();
  assert.equal(await count('.news-row:visible'),newsRows.length);
  await p.setViewportSize({width:320,height:760});
  await fits('News');
  for(const [link,title] of newsRows){
   await p.goto(link);
   assert.equal(await txt('article h1'),title);
   assert.equal(await count('article .guide-title'),0);
   await fits(title);
   if(homeStories.some(([href])=>href===link))assert.match(await p.getAttribute('.article-links a','href'),/^https:/);
  }
  await p.click('#news-link');
  await p.locator('a[href*="post=project-requirements"]').click();
  await p.click('.article-links a');
  await p.waitForSelector('#chart-project-requirements');
  await fits('preset deep link');
  await p.setViewportSize({width:1440,height:970});
  await go('');
  await p.locator('.story').first().click();
  assert.equal(await txt('article h1'),homeStories[0][1]);
  assert.equal(await p.getAttribute('html','data-theme'),'dark');
  await guideToggle.click();
  await p.click('#method');
  await p.waitForSelector('#scoring');
  assert.equal(await p.getAttribute('#method','aria-current'),'page');
  assert.equal(await count('.guide-title > a'),0);
  assert.match(await txt('#scoring'),/logarithmic scale/);
  assert.match(await txt('#scoring'),/fixed reference worth 100 points/);
  assert.doesNotMatch(await p.locator('#reading').textContent(),/Krate|Next\.js|macOS|Windows|Linux|Chromium|WebKit|Gecko|Lukas|Apple M5/i);
  assert.equal(await count('.chapter details dt'),90);
  assert.equal(await count('.weight-table tbody tr'),7);
  assert.deepEqual(await p.locator('.weight-table tbody tr').evaluateAll(rows=>Array.from({length:6},(_,i)=>
   Math.round(rows.reduce((sum,r)=>sum+(parseFloat(r.cells[i+1].textContent)||0),0)))),[100,100,100,100,100,100]);
  await p.locator('.contents a[href="#scoring"]').click();
  assert.match(p.url(),/#scoring/);
  await guideToggle.click();
  await p.click('#dictionary');
  await p.waitForSelector('#lookup');
  assert.equal(await p.getAttribute('#dictionary','aria-current'),'page');
  assert.equal(await count('.guide-title > a'),0);
  assert.equal(await count('.chapter dt'),267);
  const choose=async(selector,name)=>{
   const trigger=p.locator(selector+' + .mobile-choice');
   await trigger.click();
   assert.equal(await trigger.getAttribute('aria-expanded'),'true');
   await p.locator('.choice-options').getByRole('button',{name,exact:true}).click();
   assert.equal(await trigger.getAttribute('aria-expanded'),'false');
   assert.equal(await trigger.innerText(),name);
  };
  await p.locator('#kind + .mobile-choice').press('ArrowDown');
  await p.keyboard.press('ArrowDown');
  await p.keyboard.press('Enter');
  assert.equal(await p.inputValue('#kind'),'scored');
  assert.equal(await count('.chapter dt'),36);
  await choose('#kind','Diagnostics');
  assert.equal(await count('.chapter dt'),231);
  await choose('#scope','Desktop frameworks');
  await p.fill('#lookup','photon');
  assert.match(await txt('#reading'),/Optical test rig/);
  assert.match(await txt('#reading'),/Calculation · Nearest-rank 95th percentile/);
  assert.match(await txt('#reading'),/physical latency ms series/);
  await p.fill('#lookup','not-in-registry');
  assert.equal(await count('.chapter'),0);
  await p.fill('#lookup','');
  await choose('#scope','All workloads');
  await choose('#kind','All measurements');
  await p.setViewportSize({width:320,height:750});
  await fits('metrics');
  await p.click('.contents .mobile-choice');
  assert.ok(await p.locator('#mobile-sheet').evaluate(sheet=>getComputedStyle(sheet).borderWidth==='1px'));
  assert.ok(await p.locator('#mobile-sheet .choice-options button').evaluateAll(buttons=>
   buttons.length>0&&buttons.every(b=>getComputedStyle(b).borderWidth==='0px')));
  const target=await p.locator('.contents select').evaluate(el=>Array.from(el.options).findIndex(o=>o.value==='group-scored-memory'));
  await p.click('#mobile-sheet [data-index="'+target+'"]');
  assert.match(p.url(),/group-scored-memory/);
  await p.click('#theme');
  await p.setViewportSize({width:1440,height:970});
  await go('');
  if(empty){
   await noMeasurements();
   assert.equal(await count('.composition'),3);
  }else if(await p.isVisible('#choose-products')){
   await p.click('#choose-products');
   const pool=await p.locator('.product-options input').evaluateAll(boxes=>boxes.map(b=>b.value));
   const ids=pool.slice(0,3);
   assert.equal(await count('.product-options :checked'),Math.min(pool.length,6));
   await p.click('#clear-group');
   assert.ok(await p.locator('#apply-group').isDisabled());
   for(const id of ids)await p.check('.product-options [value="'+id+'"]');
   await p.click('#apply-group');
   assert.equal(await count('.bar-item'),ids.length*3);
   await p.locator('.bar-item').first().hover();
   assert.equal(await count('.bar-item.dim'),(ids.length-1)*3);
   assert.match(await txt('#tooltip'),/Rank/);
   await p.click('[data-zoom=speed]');
   assert.equal(await count('.ranklist a'),pool.length);
   assert.doesNotMatch(await txt('#body'),/fictional|preview/i);
   await p.click('#close');
   await go('?products='+ids.slice(0,2).join(','));
   assert.equal(await count('.bar-item'),6);
   await go('');
  }
  assert.equal(await p.getAttribute('html','data-theme'),'light');
  assert.equal(await count('#rows tr'),14);
  await p.click('[data-preset=balanced]');
  assert.deepEqual(await limits(),['2500','640','4000']);
  await p.fill('#time-limit','2000');
  assert.equal(await count('.presets [aria-pressed=true]'),0);
  await p.click('#view-table');await p.click('#view-charts');
  assert.deepEqual(await limits(),['2000','640','4000']);
  await p.click('[data-sheet=server]');
  await p.waitForSelector('main:not([aria-busy])');
  assert.deepEqual(await limits(),['','','']);
  await p.click('[data-sheet=web]');
  await p.waitForSelector('main:not([aria-busy])');
  assert.deepEqual(await limits(),['2000','640','4000']);
  await p.fill('#ram-limit','-1');
  assert.match(await txt('#matches'),/nonnegative/);
  await p.click('#reset-limits');
  for(const key of sheets){
   await p.click('[data-sheet='+key+']');
   await p.waitForSelector('main:not([aria-busy])');
   assert.equal(await count('.chart'),3);
   assert.equal(await count('.chart select'),0);
   assert.deepEqual(await p.locator('.chart h2').allTextContents(),['Index','Speed','Memory']);
   assert.equal(await count('.contents a'),await count('.chart-grid section'));
   assert.equal(await count('#project-links a'),await count('#rows tr'));
   assert.equal(await count('[data-sort=stars],#order option[value="-stars"],#pick input[value=stars]'),0);
   if(await count('.bar-item')){
    const lists=await p.locator('.chart').evaluateAll(charts=>charts.map(c=>Array.from(c.querySelectorAll('.bar-item'),b=>b.dataset.project).sort()));
    const expected=await p.evaluate(()=>headline.map(k=>rankAxis(k).slice(0,6).map(t=>t.id).sort()));
    assert.deepEqual(lists,expected);
    assert.ok(await p.locator('.chart').evaluateAll(charts=>charts.every(c=>{
      const dark=[...c.querySelectorAll('.stick[data-shade=dark]')].map(bar=>bar.dataset.motif);
      return new Set(dark).size===dark.length;
    })));
   }
   if(empty){
    await noMeasurements();
    assert.equal(await count('.bar-item'),0);
    assert.equal(await count('.composition'),3);
    assert.equal(await count('.ring'),0);
    const expected=await p.evaluate(()=>Object.keys(weights()).length+memoryKeys().length+speedKeys().filter(k=>k!=='valid_rps').length);
    assert.equal(await count('.reference-bar'),expected);
    assert.equal(await count('.rate-link'),key==='server'?1:0);
    assert.ok(await p.locator('.reference-bar i').evaluateAll(bars=>bars.every(el=>{
     const r=el.getBoundingClientRect();
     return r.height>0 && r.width>10 && r.height<=el.parentElement.clientHeight+1;
    })));
    assert.ok(await p.locator('#project-links img').evaluateAll(logos=>logos.every(el=>{
     const s=getComputedStyle(el);
     return s.backgroundColor==='rgba(0, 0, 0, 0)'&&parseFloat(s.width)>=30&&s.padding==='0px';
    })));
    assert.match(await txt('#subtitle'),/Bars show weights and reference values.*100 points/);
    const links=await p.locator('.key a').evaluateAll(items=>items.map(x=>!!document.querySelector(x.hash)));
    assert.ok(links.length>6&&links.every(Boolean));
    assert.ok(Math.abs(await p.locator('.weights .key b').evaluateAll(xs=>xs.reduce((s,x)=>s+parseFloat(x.textContent),0))-100)<0.04);
    assert.doesNotMatch(await txt('main'),/GitHub stars|developer experience|operating costs/);

   }
   // Check the dynamic score range and visual identities independently of benchmark values.
   assert.ok(await p.evaluate(()=>scaleMax('index',[45,85])===100&&scaleMax('speed',[0])===100&&scaleMax('speed',[172])>=172&&plotScale('index',[-55,120]).pct(-55)>=0));
   const styles=await p.evaluate(()=>members(sheet).map(e=>[e.id,identity(e).color,identity(e).motif]));
   assert.equal(new Set(styles.map(s=>s.slice(1).join(':'))).size,styles.length);
   if(key==='native'){
    const variants=styles.filter(s=>s[0].startsWith('krate-'));
    assert.equal(variants.length,3);
    assert.ok(variants.every(s=>s[1]==='#fa7814'));
    assert.equal(new Set(variants.map(s=>s[2])).size,3);
   }
   for(const [preset,filled] of Object.entries({balanced:[true,true,true],fast:[true,false,false],lean:[false,true,false],small:[false,false,true]})){
    await p.click('[data-preset='+preset+']');
    assert.deepEqual((await limits()).map(Boolean),filled);
    assert.equal(await count('.presets [aria-pressed=true]'),1);
    if(empty)assert.match(await txt('#matches'),/when eligible measurements/);
   }
   await p.click('#reset-limits');
   assert.deepEqual(await limits(),['','','']);
   await fits(key);
  }
  await go('');
  if(empty){
   await p.locator('#project-links a').first().hover();
   assert.equal(await txt('#result-tip strong'),await p.locator('#project-links a').first().getAttribute('aria-label'));

   await p.locator('.key a[href="#chart-output"]').focus();
   assert.match(await txt('#result-tip'),/Output size.*15[.]79%/);
   await p.click('.key a[href="#chart-output"]');
   await p.click('#chart-production_kib');
   assert.match(p.url(),/page=metrics/);
   assert.equal(await count('.chapter dt'),1);
   await go('');
  }
  await p.click('#browse-projects');
  assert.ok(await p.isVisible('#table-panel'));
  await p.focus('#view-table');
  await p.keyboard.press('Home');assert.ok(await p.isVisible('#details-panel'));
  await p.keyboard.press('End');assert.ok(await p.isVisible('#table-panel'));
  await p.fill('#q','Krate');assert.equal(await count('#rows tr'),1);
  await p.fill('#q','notfound');assert.equal(await count('#rows tr'),0);
  await p.click('#reset');
  await choose('#filter','TypeScript');assert.ok(await count('#rows tr')<14);await choose('#filter','All languages');
  await p.click('#columns');
  await p.fill('#find-column','owner');
  assert.equal(await count('#pick label:visible'),1);
  await p.click('#pick input[value=owner]');
  await p.fill('#find-column','no-such-column');
  assert.ok(await p.isVisible('#pick [role=status]'));
  await p.fill('#find-column','');
  assert.ok(await p.isChecked('#pick input[value=owner]'));
  await p.keyboard.press('Escape');
  assert.equal(await count('#columns:focus'),1);
  assert.equal(await count('button[data-sort=owner]'),1);
  await p.click('[data-sort=owner]');
  for(let i=0;i<2;i++)await p.locator('#rows input').nth(i).check();
  await p.click('#show');assert.doesNotMatch(await txt('#body'),/GitHub stars|Developer experience/);
  await p.click('#close');await p.click('#clear');
  const [d]=await Promise.all([p.waitForEvent('download'),p.click('#csv')]);
  const csv=fs.readFileSync(await d.path(),'utf8');
  assert.doesNotMatch(csv,/Fictional|Stars|Popularity|Developer experience|USD/);
  assert.match(csv,/Owner/);await d.delete();
  await p.click('[data-sheet=all]');assert.equal(await count('.chart'),0);assert.equal(await count('#rows tr'),48);
  await p.waitForSelector('main:not([aria-busy])');
  await go('?view=table#analysis');assert.ok(await p.isVisible('#table-panel'));
  await go('');
  for(const width of [1440,1280,1024,981,980,768,701,700,481,480,405,404,390,381,380,375,361,360,356,355,320]){
   await p.setViewportSize({width,height:844});
   await p.evaluate(()=>window.scrollTo(0,0));
   await fits('home '+width);
   assert.equal(await txt('.brand'),'Web Analysis','brand '+width);
   assert.equal(await count('.brand > *'),0);
   const gap=await p.evaluate(()=>{
    const nav=document.querySelector('.head nav').getBoundingClientRect();
    const name=document.querySelector('.brand').getBoundingClientRect();
    return Math.min(nav.left-name.right,innerWidth-nav.right);
   });
   assert.ok(gap>=6,'header spacing '+width);
   await guideToggle.click();
   const menu=await guideLinks.boundingBox();
   assert.ok(menu && menu.x>=0 && menu.x+menu.width<=width,'dropdown bounds '+width);
   assert.ok(await guideLinks.locator('a').evaluateAll(links=>links.length===3&&links.every(a=>a.offsetHeight>=44)));
   await p.mouse.click(4,24);
   assert.equal(await guideLinks.isVisible(),false);
   assert.ok(await p.locator('.chart').evaluateAll(cards=>cards.every(c=>c.scrollWidth<=c.clientWidth+1)),'panel overflow '+width);
   if(width<981){
    for(const i of [1,2,0]){
     await p.locator('#switcher button').nth(i).click();
     await p.waitForFunction(n=>Math.abs(document.querySelectorAll('.chart')[n].getBoundingClientRect().x-document.querySelector('#charts').getBoundingClientRect().x)<2,i);
    }
   }
  }
  await go('?sheet=all');
  const tools=await p.locator('.detail').evaluateAll(links=>links.map(a=>[a.href,a.querySelector('span').textContent]));
  let profiles=0;
  for(const [link,name] of tools){
   await p.goto(link);
   const tracks=await p.locator('.workloads a').evaluateAll(links=>links.map(a=>a.href));
   for(const track of tracks){
    await p.goto(track);
    assert.equal(await txt('h1'),name);
    assert.deepEqual(await p.locator('.project-overview h2').allTextContents(),['Developer experience','Costs']);
    assert.equal(await count('#popularity'),0);
    assert.match(await txt('.repo-facts'),/GitHub stars/);
    if(await p.evaluate(()=>entry(tool)?.status&&entry(tool).index==null)){
     assert.equal(await count('.score-strip>div'),0);
     assert.match(await txt('.no-score'),/Ineligible/);
     assert.equal(await count('a.platform-row'),4);
    }else assert.equal(await count('.score-strip>div'),3);
    await fits(name);
    if(empty)await noMeasurements();
    profiles++;
   }
  }
  console.log(profiles,'profiles across',tools.length,'tools verified at 320px');
  await go('?tool=opon&sheet=all');
  assert.equal(await p.locator('.project-name img').getAttribute('src'),'assets/opon.svg');
  assert.ok(await p.locator('.project-name img').evaluate(el=>el.naturalWidth>0));
  await p.locator('.project-context summary').last().click();
  await fits('developer context');
  await go('?tool=unknown');
  assert.ok(await p.isVisible('#charts'));
  assert.deepEqual(errors,[]);
  console.log('News, methodology, hardware definitions, presets, profiles, chart scales, directory and mobile checks passed');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
