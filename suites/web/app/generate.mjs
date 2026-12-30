import {readFileSync,writeFileSync} from 'node:fs'
import {home} from './server/server.js'
const file='dist/index.html'
const html=readFileSync(file,'utf8')
if(!html.includes('<!--app-->'))throw Error('missing insertion point')
writeFileSync(file,html.replace('<!--app-->',()=>home()))
