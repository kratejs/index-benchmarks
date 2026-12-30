function initial(){return {likes:0,count:24,local:false}}
function change(s,action){
  if(action==='like')return {...s,likes:s.likes+1}
  if(action==='more')return {...s,count:s.count+24}
  if(action==='filter')return {...s,local:true}
  if(action==='all')return {...s,local:false}
  return initial()
}
function view(s){
  const posts=Array.from({length:s.count},(_,i)=>({
    id:i+1,title:'Message '+(i+1),value:i===0?s.likes+' likes':'Channel '+(1+i%3)
  }))
  const rows=s.local?posts.filter(x=>x.id%3===1):posts
  return {summary:'Feed · '+rows.length+' posts · '+s.likes+' likes',
          detail:'Latest announcements from the community',rows}
}
