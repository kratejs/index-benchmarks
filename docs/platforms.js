'use strict';

const matchesScope=(study,scope)=>study.scope&&['platform','device','browser'].every(k=>scope[k]===study.scope[k]);
const campaign=()=>db.results.filter(c=>c.batch===cohort.batch);
const scoped=scope=>campaign().find(c=>matchesScope(c,scope));
function relatedStudy(key){
  if(!cohort?.scope||key==='all')return;
  const scope={...cohort.scope,browser:key==='web'?cohort.scope.browser:''};
  const day=db.datasets?.[key]?.days.find(d=>d.date===cohort.date);
  return day?.plans.find(c=>!c.archived&&c.policy===cohort.policy&&matchesScope(c,scope));
}
function coverageText(r,c=cohort){
  const total=Object.keys(c.cells).length;
  return r.measured+'/'+total+' measured'+(r.measured===total?'':' · '+(total-r.measured)+' '+r.status);
}
const rawNote=c=>Object.keys(c.cells).length>1?'Raw metrics show the least favourable median across configurations.':'Raw metrics show the median across blocks.';
const deviceName=c=>c.hardware+' ('+c.architecture.replace('-','‑')+')';
function scopeControls(profile){
  const box=$('scope-controls');
  box.hidden=!cohort?.scope;
  if(box.hidden){box.replaceChildren();return}
  const {platform,device,browser}=cohort.scope;
  const cells=Object.values(campaign().find(overall).cells);
  const hosts=new Map(cells.map(c=>[c.device,c]));
  const platforms=[...new Set(cells.map(c=>c.platform))];
  const engines=[...new Set(cells.map(c=>c.browser).filter(Boolean))];
  const machines=os=>[...hosts.keys()].filter(key=>hosts.get(key).platform===os);
  const selected=machines(platform);
  const pick=(key,title,items,value)=>'<div><span>'+title+'</span><select id="scope-'+key+'" aria-label="'+title+'">'+
    items.map(([id,name])=>'<option value="'+esc(id)+'" '+(id===value?'selected':'')+'>'+esc(name)+'</option>').join('')+'</select></div>';
  box.innerHTML=pick('platform','Platform',[['','Overall Index'],...platforms.map(p=>[p,p])],platform)+
    pick('device','Hardware',[['','All hardware'],...[...hosts].map(([id,c])=>[id,c.platform+' · '+deviceName(c)])],
      selected.length===1?selected[0]:device)+
    (engines.length?pick('browser','Browser engine',[['','All engines'],...engines.map(k=>[k,k])],browser):'')+
    '<button class="scope-info" type="button" aria-haspopup="dialog">'+icon('info')+'<span>'+
      Object.keys(cohort.cells).length+' of '+cells.length+' configurations<br><b>Coverage &amp; weights</b></span></button>';
  box.querySelector('.scope-info').onclick=showCoverage;
  for(const select of box.querySelectorAll('select')){
    mobileChoice(select,select.getAttribute('aria-label'));
    select.onchange=()=>{
      const next={...cohort.scope},id=select.id;
      if(id==='scope-browser')next.browser=select.value;
      if(id==='scope-platform'){next.platform=select.value;next.device=''}
      if(id==='scope-device'){
        const host=hosts.get(select.value);
        next.platform=host?.platform||(selected.length>1?platform:'');
        next.device=host&&machines(host.platform).length>1?select.value:'';
      }
      const target=scoped(next);
      if(profile){location.assign(profileLink(profile,target));return}
      switchScope(target);
      $(id).nextElementSibling.focus({preventScroll:true});
    };
  }
}

// Preserve the table, shortlist and filters when only the measurement scope changes.
function switchScope(target){
  const selected=chosen, fields=columns, order=sort, reverse=desc;
  const filters=[...document.querySelectorAll('#facets select,#filter,#q')].map(el=>[el.id?'#'+el.id:'#facets [name="'+el.name+'"]',el.value]);
  const expanded=!$('facets').hidden;
  chosen=new Set();
  setSheet(sheet,false,target.plan);
  chosen=selected;
  columns=fields.filter(k=>Object.hasOwn(options,k));
  if(options[order]){sort=order;desc=reverse}
  for(const [selector,value] of filters){
    const el=document.querySelector(selector);
    if(!el)continue;
    el.value=value;
    if(el.tagName==='SELECT'){
      if(el.selectedIndex<0)el.value='';
      mobileChoice(el,el.getAttribute('aria-label'));
    }
  }
  if(expanded)$('advanced').click();
  render();renderView();
}

function showCoverage(){
  const cells=Object.entries(cohort.cells);
  const singles=campaign().filter(c=>Object.keys(c.cells).length===1);
  const rows=cells.map(([key,cell])=>{
    const study=singles.find(c=>Object.hasOwn(c.cells,key));
    const entries=Object.entries(study.entries);
    const issues=entries.filter(([,r])=>r.status!=='measured').map(([id,r])=>
      esc(db.tools.find(e=>e.id===id).name)+' · '+esc(nice(r.status))+(r.failed.length?' ('+esc(r.failed.join(', '))+')':''));
    const browser=[cell.browser,cohort.browsers?.[cell.browser]].filter(Boolean).join(' ');
    const label=[cell.platform,deviceName(cell),browser].filter(Boolean).join(' · ');
    const percent=(cell.weight*100).toLocaleString('en',{maximumFractionDigits:2});
    return '<li><div><b>'+esc(label)+'</b><strong>'+percent+'%</strong></div><span>'+
      cell.blocks+' blocks · '+(entries.length-issues.length)+' of '+entries.length+' measured</span>'+
      (issues.length?'<p>'+issues.join('<br>')+'</p>':'')+'</li>';
  }).join('');
  modal('Coverage & weights','<p>'+esc(studyLabel(cohort))+' · '+esc(cohort.policy.replaceAll('-',' '))+'</p>'+
    '<p>Each selected platform has equal weight. Its share is split equally between machines, then between browser engines. Ranking requires every selected configuration to pass. '+rawNote(cohort)+'</p>'+
    '<ul class="coverage-list">'+rows+'</ul><a class="text" href="?page=methodology#scoring">Scoring methodology '+icon('arrow')+'</a>');
}

function profileLink(e,c){
  return '?'+new URLSearchParams({tool:e.id,sheet,study:c.plan}).toString();
}
function platformBreakdown(e){
  if(!cohort?.scope)return '';
  const list=campaign().filter(c=>c.scope.browser===cohort.scope.browser&&!c.scope.device);
  const rows=list.sort((a,b)=>a.scope.platform.localeCompare(b.scope.platform));
  const engine=cohort.scope.browser||(sheet==='web'?'All engines':'');
  const values=rows.map(c=>c.entries[e.id].index).filter(v=>v!=null);
  const max=Math.max(...values,1);
  return '<section class="platform-card"><h2>Performance by platform</h2><p>'+[studyDate(cohort),engine].filter(Boolean).map(esc).join(' · ')+
    ' · Select a row for the full results.</p><div class="platform-row platform-head"><span>Platform</span><span>Index</span><span>Speed</span><span>Memory</span><span>Coverage</span></div>'+
    rows.map(c=>{
      const r=c.entries[e.id];
      return '<a class="platform-row" href="'+esc(profileLink(e,c))+'" '+(c===cohort?'aria-current="true"':'')+'><b>'+esc(c.scope.platform||'Overall')+'</b>'+
        '<span>'+(r.index!=null?'<i class="rail" style="--value:'+(100*r.index/max)+'%"><i '+barStyle(e)+'></i></i>':'')+formatted('index',r.index)+'</span>'+
        '<span>'+formatted('speed',r.axes.speed)+'</span><span>'+formatted('memory',r.axes.memory)+'</span>'+
        '<span>'+esc(coverageText(r,c))+'</span></a>';
    }).join('')+'</section>';
}
