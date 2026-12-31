const {app,BrowserWindow,session,ipcMain,screen,clipboard,globalShortcut,nativeTheme,net,utilityProcess,powerSaveBlocker}=require('electron');
const {join}=require('node:path'),fs=require('node:fs'),http=require('node:http'),{once}=require('node:events');
const version=process.versions.electron;
if(process.platform!=='linux'||!process.env.CI||!process.env.DISPLAY||version!=='45.8.3')throw Error('Use the Linux Xvfb CI launcher with Electron 45.8.3');
const rows=new Map(), pause=ms=>new Promise(r=>setTimeout(r,ms));
async function check(name,scenario,expected,fn){
 const row=rows.get(name)??{id:'electron',track:'native',name,version,scenario:'Electron under Xvfb. '+scenario,expected:String(expected),actual:[]};
 rows.set(name,row);
 let timeout;
 try{
  const answer=await Promise.race([fn(),new Promise((_,reject)=>timeout=setTimeout(()=>reject(new Error('timeout')),8500))]);
  row.actual.push(String(answer));
 }catch(e){console.error(name,e);row.actual.push('error: '+String(e.message).split('\n')[0].slice(0,120))}
 finally{clearTimeout(timeout)}
}
app.disableHardwareAcceleration();
app.on('window-all-closed',()=>{});
app.whenReady().then(async()=>{
 const server=http.createServer((req,res)=>{
   if(req.url==='/text')return res.end('local');
   if(req.url==='/download'){res.writeHead(200,{'Content-Type':'application/octet-stream','Content-Disposition':'attachment; filename="file.txt"'});return res.end('file-42')}
   res.writeHead(200,{'Content-Type':'text/html','Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'"});
   res.end('<!doctype html><body style="background:#20b070">IndexProbe IndexProbe</body>');
 });
 server.listen(0,'127.0.0.1');await once(server,'listening');
 const url='http://127.0.0.1:'+server.address().port;
 ipcMain.handle('double',(_,n)=>2*n);
 for(let trial=0;trial<2;trial++){
   const ses=session.fromPartition('run-'+trial);
   const win=new BrowserWindow({width:520,height:340,show:true,webPreferences:{preload:join(__dirname,'preload.cjs'),session:ses,nodeIntegration:false,contextIsolation:true,sandbox:true}});
   const wc=win.webContents;
   await win.loadURL(url);await pause(350);
   await check('Host process messaging','Double 21 through a renderer invocation and main process handler.',42,()=>wc.executeJavaScript('bridge.double(21)'));
   await check('Process isolation','Compare renderer and main OS process IDs.',true,()=>wc.getOSProcessId()>0&&wc.getOSProcessId()!==process.pid);
   await check('Context isolation','Read a bridged function, a private preload variable and the Node loader from page code.','function,undefined,undefined',()=>wc.executeJavaScript('[typeof bridge.double,typeof globalThis.preloadMarker,typeof require].join(",")'));
   await check('Window management','Resize a window, hide it and show it again.','480x320:true',async()=>{win.setSize(480,320);win.hide();const hidden=!win.isVisible();win.show();await pause(160);return win.getSize().join('x')+':'+(hidden&&win.isVisible())});
   await check('Multiple windows','Open a second window, count it and verify disposal.', '2,1',()=>{const next=new BrowserWindow({show:false});const n=BrowserWindow.getAllWindows().length;next.destroy();return [n,BrowserWindow.getAllWindows().length].join(',')});
   await check('Clipboard access','Round-trip Unicode text through a private X display clipboard.','café',async()=>{await clipboard.writeText('café');return clipboard.readText()});
   await check('Global shortcuts','Register, query and release a shortcut in the virtual X session.',true,()=>{const combo='Control+Shift+F8';const ok=globalShortcut.register(combo,()=>{})&&globalShortcut.isRegistered(combo);globalShortcut.unregister(combo);return ok&&!globalShortcut.isRegistered(combo)});
   await check('Dark theme','Request dark and then light mode and read both effective appearances.','true,false',()=>{nativeTheme.themeSource='dark';const dark=nativeTheme.shouldUseDarkColors;nativeTheme.themeSource='light';return [dark,nativeTheme.shouldUseDarkColors].join(',')});
   await check('Display information','Inspect the primary virtual display in the display list.',true,()=>screen.getAllDisplays().some(d=>d.id===screen.getPrimaryDisplay().id&&d.bounds.width>0));
   await check('High DPI','Read the scale on a Chromium display forced to twice normal density. This is simulated scaling.',2,()=>screen.getPrimaryDisplay().scaleFactor);
   await check('Screenshot automation','Capture the loaded page and inspect the centre pixel in BGRA order.','112,176,32',async()=>{
     const img=await wc.capturePage();const {width,height}=img.getSize(),data=img.toBitmap();
     const pos=(Math.floor(height/2)*width+Math.floor(width/2))*4;
     return [...data.subarray(pos,pos+3)].join(',');
   });
   await check('PDF export','Render the local document and inspect the PDF signature.','%PDF-',async()=>(await wc.printToPDF({})).subarray(0,5).toString());
   await check('Find in page','Search for a known term and count final matches.',2,()=>new Promise(resolve=>{
     const onResult=(_event,r)=>{if(r.finalUpdate){wc.removeListener('found-in-page',onResult);wc.stopFindInPage('clearSelection');resolve(r.matches)}};
     wc.on('found-in-page',onResult);wc.findInPage('IndexProbe');
   }));
   await check('Page zoom','Set and read the zoom factor.',1.5,()=>{wc.setZoomFactor(1.5);const zoom=wc.getZoomFactor();wc.setZoomFactor(1);return Math.round(zoom*10)/10});
   await check('Cookie management','Write, retrieve and remove a session cookie for a loopback URL.','one,0',async()=>{
     await ses.cookies.set({url,name:'test',value:'one'});const [c]=await ses.cookies.get({url,name:'test'});
     await ses.cookies.remove(url,'test');return [c.value,(await ses.cookies.get({url,name:'test'})).length].join(',');
   });
   await check('HTTP client','Read a loopback response through Chromium networking.','local',async()=>(await net.fetch(url+'/text')).text());
   await check('Downloads','Use webContents.downloadURL and inspect the saved payload.','file-42',()=>new Promise((resolve,reject)=>{
     const dest=join(app.getPath('userData'),'fixture-'+trial);
     ses.once('will-download',(_,item)=>{item.setSavePath(dest);item.once('done',(_e,state)=>{try{resolve(state==='completed'?fs.readFileSync(dest,'utf8'):state)}catch(e){reject(e)}})});
     wc.downloadURL(url+'/download');
   }));
   await check('Persistent settings','Write a value using electron-store 12.0.0 and reopen the store.','navy',async()=>{
      const {default:Store}=await import('electron-store');const options={name:'sample-'+trial,projectName:'index-probe',projectVersion:'1.0.0'};
      const store=new Store(options);store.set('ui.theme','navy');return new Store(options).get('ui.theme');
   });
   await check('Background tasks','Read a computed result and distinct PID from a utility process.','42,true',async()=>{
      const child=utilityProcess.fork(join(__dirname,'worker.cjs'));const [message]=await once(child,'message');child.kill();return [message.answer,message.pid!==process.pid].join(',');
   });
   await check('Power management','Check the power blocker registration state before and after release. No device sleep cycle is tested.','true,false',()=>{
     const id=powerSaveBlocker.start('prevent-app-suspension');const active=powerSaveBlocker.isStarted(id);powerSaveBlocker.stop(id);return [active,powerSaveBlocker.isStarted(id)].join(',');
   });
   win.destroy();
 }
 server.close();
 fs.writeFileSync(process.env.CHECKS_OUT,JSON.stringify([...rows.values()],null,2)+'\n');
 app.exit(0);
}).catch(e=>{console.error(e);app.exit(1)});
