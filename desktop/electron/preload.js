const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('electronAPI', {
  isElectron: true,
  toggleFullScreen: (enable) => ipcRenderer.send('toggle-fullscreen', enable),
  setDeepFocus: (enable) => ipcRenderer.send('set-deep-focus', enable),
  onEmergencyExit: (callback) => ipcRenderer.on('emergency-exit', () => callback())
});
