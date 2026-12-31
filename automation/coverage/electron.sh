#!/bin/bash
source display.sh
npm i --no-audit --no-fund electron@45.8.3
node node_modules/electron/install.js
echo "const {app,BrowserWindow}=require('electron'); let win; app.whenReady().then(()=>{win=new BrowserWindow({width:600,height:400});win.loadURL('data:text/html,'+encodeURIComponent('<body style=\"background:#20b070\">Index</body>'))})" > app.cjs
sudo chown root:root node_modules/electron/dist/chrome-sandbox
sudo chmod 4755 node_modules/electron/dist/chrome-sandbox
probe electron 45.8.3 node_modules/electron/dist/electron app.cjs
