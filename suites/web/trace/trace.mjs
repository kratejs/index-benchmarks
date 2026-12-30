// Build-time tool, never loaded by timed processes. Trace imports from every
// server entry, including lazily loaded routes, and keep complete asset trees.
import {nodeFileTrace} from '@vercel/nft'
import {readdirSync, realpathSync, statSync, mkdirSync, copyFileSync} from 'node:fs'
import {join, resolve, relative, dirname, sep} from 'node:path'

const [base, dest, tool] = process.argv.slice(2)
const roots = {
  'vite-react':['dist','server','serve.mjs'],
  astro:['dist'],
  sveltekit:['build'],
  'react-router':['build','node_modules/@react-router/serve/bin.cjs']
}[tool]
const files = new Set(['package.json'])
function include(name){
  const path=join(base,name)
  if(statSync(path).isDirectory()){
    for(const file of readdirSync(path)) include(join(name,file))
  }else if(!name.endsWith('.map'))files.add(name)
}
for(const root of roots) include(root)
// esm-env uses conditional subpath exports. Keep the complete package so a
// default Node process can resolve both its production and fallback entries.
if(tool==='sveltekit')include('node_modules/esm-env')
const entries = [...files].filter(f => /\.[cm]?js$/.test(f) && !f.split(sep).includes('client'))
const traced = await nodeFileTrace(entries.map(f=>join(base,f)),{
  base, processCwd:base, conditions:['node'],mixedModules:true,
  ignore:['**/*.map','**/test/**','**/tests/**']
})
for (const file of traced.fileList){
  if (file.split(/[\\/]/)[0] === 'node_modules') files.add(file)
}
for (const file of files){
  const source=resolve(base,file)
  const target=resolve(dest,file)
  if(!realpathSync(source).startsWith(realpathSync(base)+sep) || !target.startsWith(dest+sep))
    throw Error('Trace escapes build')
  mkdirSync(dirname(target),{recursive:true})
  copyFileSync(source,target)
}
// Keep full paths in the private log only. Unexpected resolution failures
// block the build. Optional platform lookups still appear in the study.
const warnings={}
for(const warning of traced.warnings){
  const text=warning.message.replaceAll('\\','/')
  let category
  if(text.includes('dependency "supports-color"') && text.includes('/debug/src/node.js'))category='debug-optional-colors'
  else if(text.includes('dependency "@img/sharp-') && text.includes('/sharp/dist/'))category='sharp-optional-variants'
  else if(text.includes('/@img/sharp-') && /\.(dylib|so(\.[\d.]+)?|dll) as (script|module)/.test(text))category='native-binary'
  else if(text.includes('/react-router/dist/production/lib/dom/ssr/routeModules.js as script') &&
          text.includes('import.meta'))category='router-es-module'
  else throw warning
  warnings[category]=(warnings[category]||0)+1
}
console.log(JSON.stringify({entries:entries.length,files:files.size,warnings}))
for(const warning of traced.warnings)console.warn(warning.message)
