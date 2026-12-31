const {app,BrowserWindow,Menu,session}=require('electron')
const fs=require('node:fs'), path=require('node:path')
if(process.env.GITHUB_ACTIONS!=='true'||process.platform!=='linux'||!process.env.DISPLAY||process.versions.electron!=='45.8.3')throw Error('Use Linux Xvfb CI with Electron 45.8.3')
const profile=process.env.TRIAL_HOME
app.setPath('userData',profile)
app.disableHardwareAcceleration()
const marker=process.argv.includes('--additional')
const lock=app.requestSingleInstanceLock({message:marker?'handoff':'primary'})
if(marker||!lock){app.exit(lock?2:0)}else{
 const events=[]
 const write=()=>fs.writeFileSync(path.join(profile,'events.json'),JSON.stringify(events))
 app.on('ready',()=>{events.push('ready');write()})
 app.on('before-quit',()=>{events.push('before-quit');write()})
 app.on('will-quit',()=>{events.push('will-quit');write()})
 app.on('second-instance',(_e,_argv,_cwd,data)=>{if(data.message==='handoff')fs.writeFileSync(path.join(profile,'second'),'received')})
 app.whenReady().then(async()=>{
  const win=new BrowserWindow({width:680,height:460,webPreferences:{sandbox:true,contextIsolation:true,nodeIntegration:false}})
  const local=process.env.LOCAL_URL
  const ses=session.defaultSession
  ses.webRequest.onBeforeRequest((d,answer)=>answer({cancel:!d.url.startsWith(local+'/')}))
  ses.setPermissionRequestHandler((_wc,permission,answer,details)=>{
   if(permission==='media')fs.writeFileSync(path.join(profile,'media'),'requested')
   answer(permission==='media'&&details.requestingUrl.startsWith(local+'/'))
  })
  const menu=Menu.buildFromTemplate([{label:'File',submenu:[{label:'Sample',id:'sample',type:'checkbox',checked:false}]}])
  Menu.setApplicationMenu(menu)
  await win.loadURL(local+'/')
 })
}
