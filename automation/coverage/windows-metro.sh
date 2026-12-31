#!/bin/bash
set -eu
echo '{"name":"fixture","private":true}' > package.json
npm i --no-audit --no-fund --legacy-peer-deps react-native-windows@0.85.4 react-native@0.85.3 react@19.2.4 @react-native/metro-config@0.85.3 @react-native/babel-preset@0.85.3 metro@0.84.3
echo 'module.exports={presets:["module:@react-native/babel-preset"]}' > babel.config.js
cat > app.js <<'JS'
import React from 'react';
import {AppRegistry, Text, View} from 'react-native-windows';
function App(){return <View><Text>VerifiedIndexWindow</Text></View>}
AppRegistry.registerComponent('IndexApp',()=>App);
JS
cat > bundle.js <<'JS'
const metro=require("metro");
const config=require("@react-native/metro-config").getDefaultConfig(__dirname);
config.maxWorkers=2;
config.projectRoot=__dirname;config.watchFolders=[__dirname];config.useWatchman=false;
config.resolver.platforms=['windows','native'];
config.resolver.resolveRequest=(ctx,name,platform)=>ctx.resolveRequest(ctx,name==='react-native'?'react-native-windows':name,platform);
metro.runBuild(config,{entry:"app.js",platform:"windows",dev:false,minify:true,sourceMap:true,sourceMapUrl:"index.map",out:"index.bundle.js"}).then(({code,map})=>{
 if(code.includes("sourceMappingURL=data:")||!code.includes("VerifiedIndexWindow")||!map.includes("react-native-windows")) throw Error("Windows code missing");
 require('fs').writeFileSync('out.bundle',code);
});
JS
python - <<'PY'
from record import save
import subprocess, time, pathlib, gzip
rows=[]
for n in range(4):
    path=pathlib.Path('out.bundle')
    path.unlink(missing_ok=True)
    start=time.perf_counter()
    subprocess.run(['node','bundle.js'],check=True,timeout=300)
    elapsed=(time.perf_counter()-start)*1000
    data=path.read_bytes()
    rows.append(dict(build_ms=elapsed,output_kib=len(data)/1024,gzip_kib=len(gzip.compress(data))/1024))
save('native','metro','react-native-windows','0.85.4',
     'Windows production Metro bundle for a Text and View app. Three builds after warmup, separate source map excluded. Verifies Windows modules and app text. Packaging only, no app launch or UI timings.',rows[1:])
PY
