import {PassThrough} from 'node:stream'
import {renderToPipeableStream} from 'react-dom/server'
import App from './App.jsx'
export function stream(user,response,end){
  const bridge=new PassThrough()
  bridge.pipe(response,{end:false})
  bridge.on('end',()=>response.end(end))
  const out=renderToPipeableStream(<App user={user}/>,{
    onShellReady(){out.pipe(bridge)},
    onError(){response.destroy()}
  })
  response.on('close',()=>out.abort())
}
