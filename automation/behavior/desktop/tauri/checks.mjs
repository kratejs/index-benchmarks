import fs from 'node:fs'
import {webcrypto} from 'node:crypto'
globalThis.window={crypto:webcrypto}
const {mockIPC,clearMocks}=await import('@tauri-apps/api/mocks')
const {invoke}=await import('@tauri-apps/api/core')
const {listen,emit}=await import('@tauri-apps/api/event')
const {LogicalSize,PhysicalPosition}=await import('@tauri-apps/api/dpi')
const rows = new Map()
function result(name,scenario,expected,actual){
 if(!rows.has(name))rows.set(name,{id:'tauri',track:'native',name,version:'@tauri-apps/api 2.13.0',scenario,expected,actual:[]})
 rows.get(name).actual.push(actual)
}
for(let i=0;i<2;i++){
 const events=[]
 mockIPC((cmd,args)=>cmd+' '+args.n,{shouldMockEvents:true})
 const stop=await listen('message',e=>events.push(e.payload))
 const message=await invoke('echo',{n:5})
 await emit('message','first')
 await stop()
 await emit('message','last')
 result('Headless testing','Run Tauri’s frontend IPC mock and verify command dispatch, event delivery and listener removal with no native webview.','echo 5,first',[message,...events].join(','))
 clearMocks()
 const size=new LogicalSize(320,240).toPhysical(1.5)
 const pos=new PhysicalPosition(180,90).toLogical(1.5)
 result('High DPI','Convert logical size and physical position through the JavaScript DPI API with a 1.5× scale. No OS scale query.','480x360,120x60',size.width+'x'+size.height+','+pos.x+'x'+pos.y)
}
fs.writeFileSync(process.env.CHECKS_OUT,JSON.stringify([...rows.values()],null,2)+'\n')
