// No renderer access. Each adapter uses its framework to commit this view.
const key='index-web-'+task
const validHash=()=>/^#step-\d+$/.test(location.hash)
function restored(){
  if(!validHash())return {model:initial(),revision:0}
  const saved=sessionStorage.getItem(key+location.hash)
  if(!saved)return {model:initial(),revision:0}
  try{return JSON.parse(saved)}catch{return {model:initial(),revision:0}}
}
function transition(current,action){
  const field=document.getElementById('editor')||document.getElementById('sku')
  const model=change(current.model,action,field?field.value:'')
  const revision=current.revision+1
  const hash='#step-'+revision
  const next={model,revision}
  // Keep bounded storage even during the two-hour workload.
  if(revision>32)sessionStorage.removeItem(key+'#step-'+(revision-32))
  sessionStorage.setItem(key+hash,JSON.stringify(next))
  history.pushState({...history.state},'',hash)
  return next
}
function project(current){return view(current.model)}
