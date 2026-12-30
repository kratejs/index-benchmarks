// A deterministic frame of a live stream per tick, independent of the CPU speed.
function initial(){return {tick:0,alerts:false}}
function change(s,action){
  if(action==='tick')return {...s,tick:s.tick+1}
  if(action==='alerts')return {...s,alerts:true}
  if(action==='all')return {...s,alerts:false}
  return initial()
}
function view(s){
  const readings=Array.from({length:size},(_,i)=>({
    id:i+1,title:'Station '+(i+1),value:(17*i+7*s.tick+13)%101
  }))
  const rows=s.alerts?readings.filter(x=>x.value>=70):readings
  return {summary:'Frame '+s.tick+' · '+rows.length+' stations · '+rows.reduce((a,r)=>a+r.value,0)+' kW',
          detail:s.alerts?'Monitoring stations at 70 kW and above':'Live power across all stations',rows}
}
