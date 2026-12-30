// Documentation index with persistent reading list and article navigation.
const articles = Array.from({length: size}, (_,i) => ({
  id:i+1, title:'Guide '+(i+1), value:'Topic '+(i%4+1), url:'/guide/'+(i+1)+'/'
}))
function initial(){return {page:0, topic:false, saved:0}}
function change(s,action){
  if(action==='filter')return {...s,topic:true,page:0}
  if(action==='next')return {...s,page:Math.min(s.page+1,Math.ceil(size/(s.topic?4:1))-1)}
  if(action==='previous')return {...s,page:Math.max(0,s.page-1)}
  if(action==='bookmark')return {...s,saved:s.page*(s.topic?4:1)+1}
  if(action==='all')return {...s,topic:false,page:0}
  return initial()
}
function view(s){
  const current=s.page*(s.topic?4:1)+1
  const list=s.topic?articles.filter(a=>(a.id-1)%4===0):articles
  return {summary:'Guide '+current+' · Saved '+s.saved+' · '+list.length+' articles',
          detail:'Chapter '+current+' covers installation, configuration and examples for topic '+((current-1)%4+1)+'.',
          rows:list.slice(s.page,s.page+100)}
}
