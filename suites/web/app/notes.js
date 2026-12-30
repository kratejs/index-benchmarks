const noteCache=new WeakMap()
function noteList(notes){
  if(!noteCache.has(notes))noteCache.set(notes,notes.map((v,i)=>({id:i+1,title:'Note '+(i+1),value:v||'Untitled'})))
  return noteCache.get(notes)
}
