const {_electron}=require('playwright-core')
const fs=require('node:fs'),path=require('node:path'),http=require('node:http'),{once}=require('node:events'),{spawn}=require('node:child_process')
if(process.env.GITHUB_ACTIONS!=='true'||process.platform!=='linux'||!process.env.DISPLAY)throw Error('Use Linux Xvfb CI')
const rows=new Map()
const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms))
async function check(name,scenario,fn){
 const row=rows.get(name)??{id:'electron',track:'native',version:'45.8.3',name,scenario:'Electron and Playwright on Xvfb. '+scenario,expected:'true',actual:[]}
 rows.set(name,row)
 let timer
 try{row.actual.push(String(await Promise.race([Promise.resolve().then(fn),new Promise((_,reject)=>timer=setTimeout(()=>reject(Error('timed out')),9000))])))}
 catch(e){console.error(name,e);row.actual.push('error: '+String(e.message).split('\n')[0].slice(0,90))}
 finally{clearTimeout(timer)}
}
async function main(){
 const server=http.createServer((req,res)=>{
   res.writeHead(200,{'Content-Type':'text/html','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'"})
   res.end('<!doctype html><title>Local</title><button onclick="this.textContent=42">Double</button>')
 })
 server.listen(0,'127.0.0.1');await once(server,'listening')
 for(let i=0;i<2;i++){
  const profile=path.resolve('trial-'+i)
  fs.mkdirSync(profile,{recursive:true})
  const env={...process.env,TRIAL_HOME:profile,LOCAL_URL:'http://127.0.0.1:'+server.address().port}
  const args=['--disable-background-networking','--disable-component-update','--use-fake-device-for-media-stream',path.resolve('main.cjs')]
  const instance=await _electron.launch({executablePath:require('electron'),args,env,timeout:25000,chromiumSandbox:true})
  const page=await instance.firstWindow({timeout:12000})
  await page.waitForLoadState('domcontentloaded')
  await check('Remote web content','Load a page from a loopback HTTP origin and inspect its title and URL. External requests blocked.',async()=>await page.title()==='Local'&&page.url()===env.LOCAL_URL+'/')
  await check('Screen reader support','Enable accessibility support and inspect an accessible button through the browser accessibility snapshot. No screen reader launched.',async()=>{
   const enabled=await instance.evaluate(({app})=>{app.setAccessibilitySupportEnabled(true);return app.isAccessibilitySupportEnabled()})
   const snapshot=await page.locator('body').ariaSnapshot()
   return enabled&&snapshot.includes('button "Double"')
  })
  await check('UI testing','Launch the application through Playwright 1.66.1, click the button and check the resulting label.',async()=>{
   await page.getByRole('button',{name:'Double'}).click({timeout:3500})
   return (await page.locator('button').textContent())==='42'
  })
  await check('Native menus','Build and attach a File menu. Retrieve the checkbox item, update its checked state and read it back.',()=>instance.evaluate(({Menu})=>{
   const item=Menu.getApplicationMenu().getMenuItemById('sample')
   if(!item||item.checked)return false
   item.checked=true
   return Menu.getApplicationMenu().getMenuItemById('sample').checked
  }))
  await check('Single instance','Launch a second process against the same temporary profile and check the first receives the handoff message.',async()=>{
   const child=spawn(require('electron'),[...args,'--additional'],{env,stdio:'ignore'})
   const stop=setTimeout(()=>child.kill(),6400)
   try{const [code]=await once(child,'exit');await pause(200);return code===0&&fs.existsSync(path.join(profile,'second'))}
   finally{clearTimeout(stop)}
  })
  await check('Screen capture','Enumerate screen sources on the isolated virtual X display. No user screen captured.',()=>instance.evaluate(async({desktopCapturer})=>{
   const sources=await desktopCapturer.getSources({types:['screen'],thumbnailSize:{width:0,height:0}})
   return sources.some(s=>s.id.startsWith('screen:'))
  }))
  await check('Camera and microphone','Request synthetic Chromium camera and microphone tracks through a session permission callback. No physical devices accessed.',async()=>{
    const types=await page.evaluate(async()=>{
     const stream=await navigator.mediaDevices.getUserMedia({video:true,audio:true})
     const tracks=stream.getTracks()
     const names=tracks.map(t=>t.kind).sort().join(',')
     tracks.forEach(t=>t.stop())
     return names
    })
    return types==='audio,video'&&fs.existsSync(path.join(profile,'media'))
  })
  await check('Split panes','Attach two child WebContentsViews to one window and inspect their adjacent bounds.',()=>instance.evaluate(({BrowserWindow,WebContentsView})=>{
    const win=BrowserWindow.getAllWindows()[0],v1=new WebContentsView(),v2=new WebContentsView()
    win.contentView.addChildView(v1);win.contentView.addChildView(v2)
    v1.setBounds({x:0,y:0,width:200,height:100});v2.setBounds({x:200,y:0,width:200,height:100})
    const ok=win.contentView.children.includes(v1)&&win.contentView.children.includes(v2)&&v1.getBounds().width===v2.getBounds().x
    for(const view of [v1,v2]){win.contentView.removeChildView(view);view.webContents.close()}
    return ok
  }))
  await check('Native dialogs','Open a parented message box, cancel it with an abort signal and inspect the cancel button response.',()=>instance.evaluate(async({BrowserWindow,dialog})=>{
    const controller=new AbortController()
    setTimeout(()=>controller.abort(),450)
    const result=await dialog.showMessageBox(BrowserWindow.getAllWindows()[0],{message:'Test',buttons:['Accept','Cancel'],cancelId:1,signal:controller.signal})
    return result.response===1
  }))
  await instance.close()
  await check('Application lifecycle','Start and stop the app and check readiness, before-quit and will-quit event order.',()=>JSON.parse(fs.readFileSync(path.join(profile,'events.json'),'utf8')).join(',')==='ready,before-quit,will-quit')
 }
 server.close()
 fs.writeFileSync(process.env.CHECKS_OUT,JSON.stringify([...rows.values()],null,2)+'\n')
}
main().catch(e=>{console.error(e);process.exit(1)})
