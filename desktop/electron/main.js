const { app, BrowserWindow, ipcMain, globalShortcut } = require('electron');
const path = require('path');
const { spawn } = require('child_process');

let mainWindow = null;
let pythonProcess = null;
const BACKEND_PORT = 5000;

function startPythonBackend() {
  const pythonExecutable = process.platform === 'win32' ? 'python' : 'python3';
  const scriptPath = path.join(__dirname, '..', '..', 'run.py');
  
  console.log('[Electron] Launching Python backend:', scriptPath);
  pythonProcess = spawn(pythonExecutable, [scriptPath], {
    env: { ...process.env, PORT: String(BACKEND_PORT) }
  });

  pythonProcess.stdout.on('data', (data) => {
    console.log(`[Python]: ${data}`);
  });

  pythonProcess.stderr.on('data', (data) => {
    console.error(`[Python Err]: ${data}`);
  });
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1380,
    height: 900,
    minWidth: 1024,
    minHeight: 700,
    title: 'FocusLearn AI',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      nodeIntegration: false,
      contextIsolation: true
    },
    backgroundColor: '#fbfbfb',
    show: false
  });

  mainWindow.loadURL(`http://127.0.0.1:${BACKEND_PORT}`);

  mainWindow.once('ready-to-show', () => {
    mainWindow.show();
  });

  // Emergency exit shortcut (Ctrl+Shift+Escape or Escape in Deep Focus)
  globalShortcut.register('Escape', () => {
    if (mainWindow && mainWindow.isFullScreen()) {
      mainWindow.setFullScreen(false);
      mainWindow.setAlwaysOnTop(false);
      mainWindow.webContents.send('emergency-exit');
    }
  });

  mainWindow.on('closed', () => {
    mainWindow = null;
  });
}

ipcMain.on('toggle-fullscreen', (event, enable) => {
  if (mainWindow) {
    mainWindow.setFullScreen(Boolean(enable));
  }
});

ipcMain.on('set-deep-focus', (event, enable) => {
  if (mainWindow) {
    if (enable) {
      mainWindow.setFullScreen(true);
      mainWindow.setAlwaysOnTop(true, 'screen-saver');
    } else {
      mainWindow.setFullScreen(false);
      mainWindow.setAlwaysOnTop(false);
    }
  }
});

app.whenReady().then(() => {
  startPythonBackend();
  // Wait a second for Python server to bind port
  setTimeout(createWindow, 1500);

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on('will-quit', () => {
  globalShortcut.unregisterAll();
  if (pythonProcess) {
    console.log('[Electron] Terminating Python process...');
    pythonProcess.kill();
  }
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit();
  }
});
