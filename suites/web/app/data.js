const inventory=Array.from({length:size},(_,i)=>({
  id:i+1,title:'Part '+(i+1),value:(i*43+11)%1009
}))
function initial(){return {sort:false,updates:0,descending:false,filter:false,page:0}}
function change(s,action){
  if(action==='sort')return {...s,sort:true}
  if(action==='update')return {...s,updates:s.updates+1}
  if(action==='reverse')return {...s,descending:!s.descending}
  if(action==='filter')return {...s,filter:true,page:0}
  if(action==='page')return {...s,page:(s.page+1)%(size/(s.filter?200:100))}
  return initial()
}
function view(s){
  const list=inventory.map((r,i)=>i%10? r : {...r,value:r.value+s.updates})
  if(s.sort)list.sort((a,b)=>a.value-b.value||a.id-b.id)
  if(s.descending)list.reverse()
  const matches=s.filter?list.filter(x=>x.id%2===1):list
  const rows=matches.slice(s.page*100,s.page*100+100)
  return {summary:matches.length+' rows · Page '+(s.page+1)+' · '+rows.reduce((a,r)=>a+r.value,0)+' units',
          detail:'SKU · Stock on hand',rows}
}
