function initial(){return {notes:[],draft:'',undo:[]}}
function change(s,action,text){
  if(action==='new')return {notes:[...s.notes,''],draft:'',undo:[]}
  if(action==='edit')return {...s,draft:text,undo:[...s.undo,s.draft]}
  if(action==='save')return {...s,notes:[...s.notes.slice(0,-1),s.draft]}
  if(action==='undo'&&s.undo.length)return {...s,draft:s.undo.at(-1),undo:s.undo.slice(0,-1)}
  return initial()
}
function view(s){
  const rows=s.notes.map((v,i)=>({id:i+1,title:'Note '+(i+1),value:v||'Untitled'}))
  return {summary:rows.length+' notes · Draft '+s.draft+' · Saved '+(s.notes.at(-1)||''),
          detail:s.draft||'Start writing a note',rows}
}
