const { app, BrowserWindow } = require('electron');
app.commandLine.appendSwitch('disable-background-networking');
let window;
app.whenReady().then(() => {
  window = new BrowserWindow({width:600,height:400, backgroundColor:'#ffffff',autoHideMenuBar:true});
  window.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(
    '<style>body{margin:0;background:#20b070}</style>Index window'));
});
