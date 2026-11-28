const { app, BrowserWindow, ipcMain, shell } = require('electron');
const { spawn } = require('child_process');
const path = require('path');
const fs = require('fs');

function createWindow() {
  const win = new BrowserWindow({
    width: 950, height: 720,
    icon: path.join(__dirname, 'assets', 'icon.ico'),
    webPreferences: { nodeIntegration: true, contextIsolation: false }
  });
  win.setMenuBarVisibility(false);
  win.loadFile('index.html');
}

ipcMain.on('run-tests', (event, url) => {
  const outDir = path.join(app.getPath('documents'), 'AllInOneTester', 'reports');
  fs.mkdirSync(outDir, { recursive: true });

  let cmd, args;
  if (app.isPackaged) {
    cmd = path.join(process.resourcesPath, 'engine', 'run_tests.exe');
    args = [url, outDir];
  } else {
    cmd = process.platform === 'win32' ? 'python' : 'python3';
    args = [path.join(__dirname, 'engine', 'run_tests.py'), url, outDir];
  }

  const proc = spawn(cmd, args);
  proc.stdout.on('data', d => event.sender.send('log', d.toString()));
  proc.stderr.on('data', d => event.sender.send('log', d.toString()));
  proc.on('error', err => event.sender.send('log', 'Could not start engine: ' + err.message + '\n'));
  proc.on('close', () => event.sender.send('done', path.join(outDir, 'report.html')));
});

ipcMain.on('open-report', (e, file) => shell.openPath(file));

app.whenReady().then(createWindow);
app.on('window-all-closed', () => app.quit());
