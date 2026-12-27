'use strict'
const path=require('node:path')
const fs=require('node:fs/promises')
const {pathToFileURL}=require('node:url')

function simpleExtension(name){
  if(typeof name!=='string'||name!==name.trim()||Buffer.byteLength(name)>255||
     /^[.]|[\\/:<>"|?*\p{Cc}\p{Cf}]/u.test(name)||
     /^(con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³]) *\./i.test(name))return ''
  const ext=path.extname(name).slice(1).toLowerCase()
  return ['docx','xlsx','pptx','pdf','md','txt','html','svg','mmd','csv'].includes(ext)?ext:''
}

function access(api,send){
  const {BrowserWindow,ipcMain,globalShortcut,dialog,screen,desktopCapturer}=api
  const quickPath=path.join(__dirname,'ui','accessQuick.html'), quickURL=pathToFileURL(quickPath).href
  const key='Control+Shift+Space'
  let active=false, win, quick, registered=false, capturing=false, saving=false, session=0
  function ready(){return active&&win&&!win.isDestroyed()}
  function show(){
    if(!ready())return
    if(win.isMinimized())win.restore()
    win.show()
    win.focus()
  }
  function hide(){
    const popup=quick
    quick=null
    if(popup&&!popup.isDestroyed())popup.destroy()
  }
  function open(){
    if(!ready())return
    if(quick&&!quick.isDestroyed()){quick.show();quick.focus();return}
    const view=quick=new BrowserWindow({title:'Orchard AI',width:550,height:260,useContentSize:true,
      show:false,alwaysOnTop:true,resizable:false,maximizable:false,fullscreenable:false,minimizable:false,
      skipTaskbar:true,autoHideMenuBar:true,icon:path.join(__dirname,'icon.png'),
      webPreferences:{partition:'orchard',preload:path.join(__dirname,'preload.cjs'),
        contextIsolation:true,sandbox:true,nodeIntegration:false,webSecurity:true,webviewTag:false,
        devTools:false,spellcheck:false}})
    view.webContents.setWindowOpenHandler(()=>({action:'deny'}))
    view.webContents.on('will-navigate',e=>e.preventDefault())
    view.webContents.on('will-attach-webview',e=>e.preventDefault())
    view.once('closed',()=>{if(quick===view)quick=null})
    view.once('ready-to-show',()=>{if(ready()&&quick===view){view.show();view.focus()}})
    view.loadFile(quickPath).catch(()=>{
      if(quick!==view)return
      hide()
      show()
      send({event:'accessError',message:'Não consegui abrir o acesso rápido.'})
    })
  }
  ipcMain.on('orchard:quick',(event,data)=>{
    if(!ready()||!quick||quick.isDestroyed()||event.sender!==quick.webContents||
       event.senderFrame!==quick.webContents.mainFrame||event.senderFrame.url!==quickURL)return
    if(data?.action==='cancel')return hide()
    if(data?.action!=='compose'||!quick.isFocused()||typeof data.text!=='string'||
       !data.text.trim()||data.text.length>12000)return
    hide()
    show()
    send({event:'accessText',text:data.text})
  })
  function unregister(){
    if(registered)globalShortcut.unregister(key)
    registered=false
  }
  function lock(){
    active=false
    session++
    hide()
    unregister()
  }
  async function saveDocumentAs({name,bytes}){
    if(saving||!win.isFocused())throw Error('Abre a janela principal do Orchard para guardar.')
    const token=session,ext=simpleExtension(name)
    if(!ext||typeof bytes!=='string'||!bytes||bytes.length>5592408)throw Error('Confere o nome, o formato e o tamanho do documento (até 4 MiB).')
    const data=Buffer.from(bytes,'base64')
    if(data.length>4194304||data.toString('base64')!==bytes)throw Error('Documento inválido ou superior a 4 MiB.')
    saving=true
    try{
      const {canceled,filePath}=await dialog.showSaveDialog(win,{
        title:'Guardar como novo ficheiro',buttonLabel:'Guardar',defaultPath:name,
        filters:[{name:ext.toUpperCase(),extensions:[ext]}],properties:['showOverwriteConfirmation']})
      if(canceled||!filePath||!ready()||!win.isVisible()||token!==session)return {saved:false}
      if(!path.isAbsolute(filePath)||simpleExtension(path.basename(filePath))!==ext)
        throw Error('Escolhe um nome simples com a extensão .'+ext+'.')
      try{
        await fs.writeFile(filePath,data,{mode:0o600,flag:'wx'})
      }catch(e){
        throw Error(e.code==='EEXIST'?'O ficheiro já existe. Escolhe outro nome.':'Não consegui concluir a gravação.')
      }
      return {saved:true}
    }finally{saving=false}
  }
  async function capture(){
    const token=session
    if(capturing)throw Error('Já está em curso uma captura.')
    capturing=true
    const valid=()=>ready()&&token===session
    let hidden=false
    try{
      const answer=await dialog.showMessageBox(win,{type:'question',title:'Orchard AI',
        message:'Capturar o ecrã desta janela uma vez?',
        detail:'A janela vai ocultar-se durante a captura. Depois podes recortar uma região para o rascunho. A imagem inteira é tratada apenas em memória.',
        defaultId:0,cancelId:0,noLink:true,buttons:['Cancelar','Capturar e recortar']})
      if(!valid()||answer.response!==1||!win.isVisible())return false
      const display=screen.getDisplayMatching(win.getBounds())
      const factor=Math.min(display.scaleFactor||1,2560/Math.max(display.size.width,display.size.height))
      const thumbnailSize={width:Math.floor(display.size.width*factor),height:Math.floor(display.size.height*factor)}
      win.hide()
      hidden=true
      await new Promise(resolve=>setTimeout(resolve,300))
      if(!valid())return false
      const sources=await desktopCapturer.getSources({types:['screen'],thumbnailSize,fetchWindowIcons:false})
      if(!valid())return false
      const src=sources.find(s=>s.display_id===String(display.id))||(sources.length===1?sources[0]:null)
      if(!src||src.thumbnail.isEmpty())throw Error()
      return src.thumbnail.toDataURL()
    }catch{throw Error('A captura não está disponível. Confirma a permissão de gravação do ecrã ou cola uma imagem.')}
    finally{
      capturing=false
      if(hidden&&!win.isDestroyed()){win.show();win.focus()}
    }
  }
  return {
    attach(w){win=w},
    receive(state){
      if(state?.vault?.locked===true)lock()
      else if(state?.vault?.locked===false)active=true
    },
    lock,
    async request(d){
      if(!ready()||!win.isVisible())throw Error('Abre e desbloqueia o Orchard.')
      switch(d.action){
        case 'saveDocumentAs':return saveDocumentAs(d)
        case 'accessInfo':return {shortcut:registered}
        case 'accessQuick':open();return true
        case 'accessShortcut':
          if(d.enabled===false){unregister();return false}
          if(d.enabled!==true)throw Error('Opção de atalho inválida.')
          if(!registered){
            try{
              registered=globalShortcut.register(key,()=>{
                if(quick?.isFocused())hide()
                else open()
              })
            }catch{registered=false}
            if(!registered)throw Error('O atalho está ocupado ou indisponível neste ambiente de trabalho.')
          }
          return true
        case 'accessCapture':return capture()
        default:throw Error('Integração indisponível neste sistema.')
      }
    }
  }
}
module.exports={access}
