'use strict'
const {app, BrowserWindow, Menu, dialog, ipcMain, shell, clipboard, session} = require('electron')
const {spawn} = require('node:child_process')
const fs = require('node:fs/promises')
const path = require('node:path')
const language = require('./language.cjs')
const {tr} = language
const {pathToFileURL} = require('node:url')
const readline = require('node:readline')
const home = path.join(__dirname, 'ui', 'index.html')
const url = pathToFileURL(home).href
const windows = process.platform === 'win32'
const partition = 'orchard'
const folders = new Map()
let review = null
let notificationGrant = false
let selected = '', win, child, voice, quitting = false
const agents = require('./agents.cjs').agents(require('electron'),send)
const access = require('./access.cjs').access(require('electron'),send)

function send(data) {
  if (!win?.isDestroyed() && win?.webContents.getURL() === url) win.webContents.send('orchard:reply', data)
}

function silence() {
  const active = voice
  voice = null
  if (active) active.kill()
}

function speak(text) {
  silence()
  // Texto exclusivamente por stdin, sem interpolação em comandos.
  const exe = windows ? path.join(process.env.SystemRoot, 'System32/WindowsPowerShell/v1.0/powershell.exe') : '/usr/bin/espeak-ng'
  const args = windows ? ['-NoProfile','-NonInteractive','-Command',
    'Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; '+
    '$p=$s.GetInstalledVoices() | Where-Object {$_.Enabled -and $_.VoiceInfo.Culture.Name -like "'+tr('pt','en')+'-*"} | Select-Object -First 1; '+
    'if($p){$s.SelectVoice($p.VoiceInfo.Name)}; [Console]::InputEncoding=[Text.Encoding]::UTF8; $s.Speak([Console]::In.ReadToEnd()); $s.Dispose()']
    : ['-v',tr('pt-pt','en-us'),'--stdin']
  return new Promise((resolve,reject) => {
    const proc = spawn(exe,args,{stdio:['pipe','ignore','ignore'],windowsHide:true})
    voice = proc
    proc.stdin.on('error',()=>{})
    proc.stdin.end(text.slice(0,60000),'utf8')
    proc.on('spawn',()=>resolve(true))
    proc.on('error',()=>reject(Error(windows?tr('Ativa a voz do Windows.','Enable speech on Windows.'):tr('Instala o pacote espeak-ng para ouvir as respostas.','Install espeak-ng to listen to responses.'))))
    proc.on('close',code=>{
      if (voice !== proc) return
      voice = null
      send({event:'speechEnded',failed:code!==0})
    })
  })
}

async function pdf(text) {
  const view = new BrowserWindow({show:false,webPreferences:{partition,sandbox:true,contextIsolation:true,
    javascript:false,nodeIntegration:false,webSecurity:true}})
  try {
    const content = text.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
    const html = '<!doctype html><meta charset="utf-8"><style>body{white-space:pre-wrap;overflow-wrap:anywhere;font:11pt/1.55 system-ui;color:#19261e}</style><body>'+content
    await view.loadURL('data:text/html;charset=utf-8,'+encodeURIComponent(html))
    return await view.webContents.printToPDF({pageSize:'A4',margins:{top:0.7,left:0.7,right:0.7,bottom:0.7}})
  } finally { view.destroy() }
}

let vaultSession = 0
async function pickCircuit() {
  const sessionId = vaultSession
  const {canceled,filePaths} = await dialog.showOpenDialog(win,{properties:['openFile'],
    filters:[{name:tr('Circuito da Mesa','Agent Canvas circuit'),extensions:['json']}]})
  if(canceled || sessionId!==vaultSession) return false
  const file = filePaths[0], info = await fs.lstat(file)
  const limit = 2*1024*1024
  if(path.extname(file).toLowerCase()!=='.json' || !info.isFile() || info.nlink!==1 || info.size>limit)
    throw Error(tr('Escolhe um ficheiro JSON sem ligações, até 2 MiB.','Choose a JSON file with no links, up to 2 MiB.'))
  const flags=fs.constants
  const handle=await fs.open(file,flags.O_RDONLY|flags.O_NOFOLLOW|flags.O_NONBLOCK)
  try {
    const stat=await handle.stat()
    if(!stat.isFile() || stat.nlink!==1 || info.dev!==stat.dev || info.ino!==stat.ino || info.size!==stat.size)
      throw Error(tr('Volta a escolher o ficheiro.','Choose the file again.'))
    const buffer=Buffer.alloc(stat.size+1)
    let size=0
    while(size<buffer.length){
      const {bytesRead}=await handle.read(buffer,size,buffer.length-size,null)
      if(!bytesRead)break
      size+=bytesRead
    }
    if(size!==stat.size || (await handle.stat()).mtimeMs!==stat.mtimeMs)throw Error(tr('O ficheiro mudou durante a leitura.','The file changed while being read.'))
    if(sessionId!==vaultSession)return false
    return {text:new TextDecoder('utf-8',{fatal:true}).decode(buffer.subarray(0,size))}
  }finally{await handle.close()}
}

async function save(d) {
  const sessionId = vaultSession
  const ext = d.action==='saveCircuit'?'json':d.action==='saveImage'?'png':d.format
  if (d.action!=='saveCircuit' && !['md','pdf','png'].includes(ext)) throw Error(tr('Formato inválido.','Invalid format.'))
  const title = String(d.title||'Orchard').replace(/[<>:"/\\|?*\x00-\x1f]/g,'-').slice(0,90)
  const {canceled,filePath} = await dialog.showSaveDialog(win,{defaultPath:title+'.'+ext,
    filters:[{name:ext.toUpperCase(),extensions:[ext]}],properties:['showOverwriteConfirmation']})
  if (canceled || sessionId!==vaultSession) return false
  if (path.extname(filePath).toLowerCase()!=='.'+ext) throw Error(tr('Mantém a extensão .','Keep the .')+ext+tr(' ao guardar.',' extension when saving.'))
  const content = ext==='png'?Buffer.from(d.image,'base64'):ext==='pdf'?await pdf(d.text):Buffer.from(d.text)
  const info = await fs.lstat(filePath).catch(e=>{if(e.code!=='ENOENT')throw e})
  if (info && (!info.isFile() || info.nlink!==1)) throw Error(tr('Escolhe um ficheiro normal.','Choose a regular file.'))
  await fs.writeFile(filePath,content,{mode:0o600,flag:info?'w':'wx'})
  return true
}

function backend() {
  const dev = !app.isPackaged
  const exe = dev ? process.env.ORCHARD_PYTHON||'python3' : path.join(process.resourcesPath,'backend',windows?'OrchardService.exe':'OrchardService')
  const args = dev ? ['-I','-B',path.resolve(__dirname,'../../../desktop/orchard.py')] : []
  child = spawn(exe,args,{stdio:['pipe','pipe','pipe'],windowsHide:true,cwd:__dirname,
    env:{...process.env,ORCHARD_LANGUAGE:language.effective()}})
  child.stdin.on('error',()=>{})
  child.stderr.resume()
  let failed = false
  function fail() {
    if (quitting || failed) return
    failed = true
    dialog.showErrorBox('Orchard AI',tr('O serviço local parou. Fecha outras sessões, verifica o acesso aos dados e volta a abrir a aplicação.','The local service stopped. Close any other sessions, check access to your data and reopen the app.'))
    app.quit()
  }
  child.on('error',fail)
  child.on('close',fail)
  readline.createInterface({input:child.stdout,crlfDelay:Infinity}).on('line',line=>{
    try {
      const row = JSON.parse(line)
      if (row.result?.setupReview) review = row.result.setupReview
      const state = row.result?.state || row.result
      agents.receive(row)
      access.receive(state)
      if (state?.vault?.locked) { vaultSession++; folders.clear(); selected=''; review=null; notificationGrant=false; silence() }
      if (Array.isArray(state?.projects)) {
        folders.clear()
        for (const p of state.projects) folders.set(p.id,p.folder)
      }
      send(row)
    } catch { fail() }
  })
}

async function dispatch(d) {
  if(d.action.startsWith('access')||d.action==='saveDocumentAs')return access.request(d)
  if (['init','setupPlan','setupCancel','setupSkip','setupInfo'].includes(d.action)) review=null
  switch(d.action) {
    case 'setLanguage': {
      const effective=await language.change(d.language)
      review=null
      d={action:'setLanguage',language:effective,id:d.id}
      break
    }
    case 'routineWindow': throw Error(tr('Apenas a janela pode indicar a sua visibilidade.','Only the window can report its visibility.'))
    case 'notificationPermission': {
      notificationGrant=false
      const reply=await agents.permission()
      notificationGrant=reply.allowed && win.isVisible()
      return reply
    }
    case 'prefs':
      if(d.prefs?.routineNotifications===true && !notificationGrant)
        throw Error(tr('Confirma a ativação dos avisos na janela das automatizações.','Confirm notifications in the Automations window.'))
      if(Object.hasOwn(d.prefs||{},'routineNotifications'))notificationGrant=false
      break
    case 'healthy': agents.healthy(); break
    case 'setupApply': {
      const plan = review
      review = null
      if (!plan || d.token!==plan.token) throw Error(tr('Revê a configuração antes de continuar.','Review setup before continuing.'))
      const answer = await dialog.showMessageBox(win,{
        type:'question',title:'Orchard AI',message:tr('Autorizar esta configuração?','Allow this setup?'),
        detail:plan.detail,buttons:[tr('Cancelar','Cancel'),plan.install?tr('Autorizar e instalar','Allow and install'):tr('Autorizar','Allow')],
        defaultId:0,cancelId:0,noLink:true
      })
      if (answer.response!==1) return {declined:true}
      d = {action:'setupApply',id:d.id,token:plan.token,confirmed:true}
      break
    }
    case 'pickFolder': {
      const r = await dialog.showOpenDialog(win,{properties:['openDirectory','createDirectory']})
      selected = r.canceled?'':r.filePaths[0]
      return selected
    }
    case 'project':
      if (d.folder && d.folder!==selected && d.folder!==folders.get(d.pid))
        throw Error(tr('Seleciona a pasta na janela do Orchard.','Choose the folder in the Orchard window.'))
      selected = ''
      break
    case 'openSource': {
      const target = new URL(d.url)
      if (!['https:','http:'].includes(target.protocol)||target.username||target.password) throw Error(tr('Endereço inválido.','Invalid URL.'))
      await shell.openExternal(target.href)
      return true
    }
    case 'copy': clipboard.writeText(d.text); return true
    case 'speak': return speak(d.text)
    case 'stopSpeak': silence(); return true
    case 'pickCircuit': return pickCircuit()
    case 'saveCircuit': case 'saveImage': case 'exportChat': return save(d)
  }
  const line = JSON.stringify(d)
  if (line.length>28*1024**2 || !child.stdin.writable) throw Error(tr('Pedido demasiado grande ou serviço indisponível.','Request too large or service unavailable.'))
  child.stdin.write(line+'\n')
}

ipcMain.on('orchard:request', async (event,d) => {
  if (!win || event.sender!==win.webContents || event.senderFrame!==win.webContents.mainFrame ||
      event.senderFrame.url!==url || !d || typeof d.id!=='string' || typeof d.action!=='string') return
  try {
    const result = await dispatch(d)
    if (result!==undefined) send({id:d.id,result})
  } catch(e) { send({id:d.id,error:e.message}) }
})

async function start() {
  const preferred=app.getPreferredSystemLanguages()[0]||app.getLocale()
  const override=process.env.ORCHARD_LANGUAGE
  await language.initialize(app.getPath('userData'),['pt','en'].includes(override)?override:preferred)
  ipcMain.on('orchard:locale',event=>{event.returnValue=language.snapshot()})
  const local = session.fromPartition(partition)
  local.setPermissionCheckHandler((wc,p)=>wc===win?.webContents && win.isVisible() && p==='media' && wc.getURL()===url)
  local.setPermissionRequestHandler((wc,p,reply,details)=>{
    reply(wc===win?.webContents && win.isVisible() && wc.getURL()===url && p==='media' &&
      details.mediaTypes?.length===1 && details.mediaTypes[0]==='audio')
  })
  local.webRequest.onBeforeRequest({urls:['http://*/*','https://*/*','ws://*/*','wss://*/*']},(_,cb)=>cb({cancel:true}))
  Menu.setApplicationMenu(null)
  win = new BrowserWindow({title:'Orchard AI',width:1220,height:840,minWidth:760,minHeight:560,
    icon:path.join(__dirname,'icon.png'),show:false,backgroundColor:'#1b221f',
    webPreferences:{partition,preload:path.join(__dirname,'preload.cjs'),contextIsolation:true,sandbox:true,
      nodeIntegration:false,webSecurity:true,webviewTag:false,spellcheck:false,devTools:!app.isPackaged}})
  win.webContents.setWindowOpenHandler(()=>({action:'deny'}))
  win.webContents.on('will-navigate',(e,destination)=>{if(destination!==url)e.preventDefault()})
  win.webContents.on('will-attach-webview',e=>e.preventDefault())
  win.webContents.on('render-process-gone',()=>app.quit())
  win.webContents.on('before-input-event',(event,key)=>{
    if(key.type==='keyDown' && key.control && key.key.toLowerCase()==='q' && !key.alt && !key.shift){
      event.preventDefault()
      app.quit()
    }
  })
  const visibility=visible=>{
    if(child?.stdin.writable)child.stdin.write(JSON.stringify({action:'routineWindow',id:'nativeWindow',visible})+'\n')
  }
  agents.attach(win,()=>{
    silence()
    send({event:'agentsHidden'})
    notificationGrant=false
    review=null
  })
  access.attach(win)
  win.on('hide',()=>visibility(false))
  win.on('show',()=>visibility(true))
  win.on('closed',()=>app.quit())
  win.once('ready-to-show',()=>win.show())
  backend()
  await win.loadFile(home)
}

app.setName('Orchard AI')
if (!app.requestSingleInstanceLock()) app.quit()
else {
  app.on('second-instance',()=>agents.restore())
  app.on('before-quit',()=>{
    quitting=true
    agents.quit()
    access.lock()
    silence()
    if (child) {
      child.stdin.end()
      setTimeout(()=>{if(child.exitCode===null)child.kill()},4000).unref()
    }
  })
  app.whenReady().then(start).catch(()=>{dialog.showErrorBox('Orchard AI',tr('Não foi possível abrir a janela.','Could not open the window.'));app.quit()})
}
