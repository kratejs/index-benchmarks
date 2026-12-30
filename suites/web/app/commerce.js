// All prices, cart state and order confirmation stay local.
const products=Array.from({length:size},(_,i)=>({
  id:i+1,title:'Field pack '+(i+1),value:'£'+(21+i%97),price:21+i%97,url:'/product/'+(i+1)+'/'
}))
function initial(){return {trail:false,cart:{},selected:null,mode:'Shop'}}
function change(s,action,text){
  if(action==='filter')return {...s,trail:true,mode:'Shop'}
  if(action==='add'||action==='increase'){
    if(action==='increase'&&!s.selected)return s
    const id=action==='increase'?s.selected:Number(text)
    if(!Number.isInteger(id)||id<1||id>size)return {...s,mode:'Unknown product'}
    return {...s,cart:{...s.cart,[id]:(s.cart[id]||0)+1},selected:id,mode:'Shop'}
  }
  if(action==='cart')return {...s,mode:'Cart'}
  if(action==='checkout')return {...s,mode:s.selected?'Receipt':'Empty cart'}
  return initial()
}
function view(s){
  const list=s.trail?products.filter(p=>p.id%2===1):products
  const order=Object.keys(s.cart).map(key=>{
    const item=products[Number(key)-1]
    const units=s.cart[key]
    return {...item,units,value:units+' × '+item.value}
  })
  const units=order.reduce((a,r)=>a+r.units,0)
  const amount=order.reduce((a,r)=>a+r.price*r.units,0)
  const receipt=order.map(r=>r.units+' × '+r.title).join(', ')
  return {summary:s.mode+' · '+units+' items · £'+amount+' · '+list.length+' results',
          detail:s.mode==='Receipt'?'Order confirmed for '+receipt:
                 s.mode==='Unknown product'?'Choose a number from 1 to '+size+'.':'Delivery is included.',
          rows:s.mode==='Shop'?list.slice(0,100):order}
}
