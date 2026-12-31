const {contextBridge,ipcRenderer}=require('electron');
globalThis.preloadMarker=42;
contextBridge.exposeInMainWorld('bridge',{double:n=>ipcRenderer.invoke('double',n)});
