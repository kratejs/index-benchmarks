const feed=[]
function messages(count,likes){
  for(let i=feed.length;i<count;i++)feed.push({id:i+1,title:'Message '+(i+1),value:'Channel '+(1+i%3)})
  const window=feed.slice(0,count)
  window[0]={...window[0],value:likes+' likes'}
  return window
}
