// Vite's production server bundle, using the React streaming renderer.
import {createServer} from 'node:http'
import {readFileSync,existsSync} from 'node:fs'
import {resolve,sep} from 'node:path'
import {stream} from './server/server.js'
const template=readFileSync('dist/index.html','utf8')
const [head,end]=template.split('<!--app-->')
createServer((req,res)=>{
  const url=new URL(req.url,'http://127.0.0.1')
  if(url.pathname==='/'){
    const user=Number(url.searchParams.get('user'))||0
    res.writeHead(200,{'content-type':'text/html; charset=utf-8','cache-control':'no-store'})
    res.write(head.replace('data-user="0"','data-user="'+user+'"'))
    stream(user,res,end)
    return
  }
  const path=resolve('dist','.'+url.pathname)
  if(!path.startsWith(resolve('dist')+sep)||!existsSync(path)||!(/\.(js|css)$/.test(path))){
    res.writeHead(404);res.end();return
  }
  res.setHeader('Content-Type',path.endsWith('.js')?'text/javascript':'text/css')
  res.end(readFileSync(path))
}).listen(Number(process.env.PORT),'127.0.0.1')
