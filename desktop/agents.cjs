'use strict'
// Só o processo principal controla a janela, o ícone e os avisos do sistema.
const path = require('node:path')
const fs = require('node:fs/promises')
const os = require('node:os')
const appId = 'pt.orchard.ai'
const activator = '{A4398E8B-64AD-4232-9014-65A6D62403CB}'
const denied = message => ({allowed:false,message})
const unavailable = 'O sistema não conseguiu mostrar o aviso. Consulta Automatizações → Por ler.'
const icon = path.join(__dirname,'icon.png')

async function shortcut({app,shell,dialog},win) {
  const menu = path.join(app.getPath('appData'),'Microsoft','Windows','Start Menu','Programs')
  const target = process.execPath
  const destination = path.join(menu,'Orchard AI.lnk')
  const valid = () => {
    const current=shell.readShortcutLink(destination)
    return current.appUserModelId===appId && current.target.toLowerCase()===target.toLowerCase()
      && current.toastActivatorClsid?.toUpperCase().replace(/[{}]/g,'')===activator.slice(1,-1)
  }
  try {
    await fs.lstat(destination)
    return valid()
  } catch (error) {
    if (error.code!=='ENOENT') return false
  }
  const answer=await dialog.showMessageBox(win,{type:'question',title:'Orchard AI',
    message:'Criar o atalho do Orchard AI no menu Iniciar?',
    detail:'O Windows usa este atalho para mostrar notificações do Orchard. O atalho aponta para a aplicação nesta pasta e permanece disponível se desligares os avisos.',
    buttons:['Cancelar','Criar atalho e ativar avisos'],defaultId:0,cancelId:0,noLink:true})
  if (answer.response!==1 || win.isDestroyed() || !win.isVisible()) return false
  await fs.mkdir(menu,{recursive:true})
  // Construir um atalho privado antes de o publicar sem substituir ficheiros existentes.
  const temp=await fs.mkdtemp(path.join(os.tmpdir(),'orchard-link-'))
  try {
    const file=path.join(temp,'Orchard AI.lnk')
    if (!shell.writeShortcutLink(file,'create',{target,appUserModelId:appId,
      icon:target,iconIndex:0,toastActivatorClsid:activator,description:'Orchard AI'})) return false
    await fs.copyFile(file,destination,fs.constants.COPYFILE_EXCL)
    return valid()
  } finally {await fs.rm(temp,{recursive:true,force:true})}
}

function agents(api,send,platform=process.platform) {
  const {app,Tray,Menu,Notification,nativeImage}=api
  const windows=platform==='win32'
  let win, tray, notice, waiting=false, closing=false, ready=false
  let background=false, notifications=false, locked=true, unread=0
  function restore(event) {
    if(closing || !win || win.isDestroyed())return
    if(win.isMinimized())win.restore()
    win.show()
    win.focus()
    if(event && !locked && ready)send({event})
  }
  function clicked(){
    if(!ready){waiting=true;return}
    restore('openRoutines')
  }
  if(windows){
    app.setAppUserModelId(appId)
    app.setToastActivatorCLSID(activator)
    Notification.handleActivation(clicked)
  }
  function dismiss(){
    const current=notice
    notice=null
    if(current)try{current.close()}catch{}
  }
  function notify(){
    if(!notifications || locked || closing || !ready || !unread)return
    dismiss()
    const fail=()=>send({event:'notificationError',message:unavailable})
    try{
      if(!Notification.isSupported())return fail()
      const n=new Notification({title:'Orchard AI',body:'Tens atividade nova nas automatizações. Abre o Orchard para consultar.',icon,silent:true})
      notice=n
      n.on('failed',()=>{if(notice===n){notice=null;fail()}})
      n.on('close',()=>{if(notice===n)notice=null})
      if(!windows)n.on('click',()=>{if(!locked)clicked()})
      n.show()
    }catch{notice=null;fail()}
  }
  function removeIcon(){
    if(tray)tray.destroy()
    tray=null
  }
  function updateIcon(){
    if(!background || locked || closing){removeIcon();return}
    try{
      if(!tray){
        tray=new Tray(nativeImage.createFromPath(icon).resize({width:24,height:24}))
        tray.on('click',()=>restore())
        tray.setContextMenu(Menu.buildFromTemplate([
          {label:'Abrir Orchard AI',click:()=>restore()},
          {label:'Automatizações',click:()=>restore('openRoutines')},
          {label:'Segundo plano e notificações',click:()=>restore('showRoutineSettings')},
          {type:'separator'},{label:'Sair do Orchard AI',click:()=>app.quit()}
        ]))
      }
      tray.setToolTip(unread?'Orchard AI · Atividade por ler':'Orchard AI')
    }catch{
      removeIcon()
      send({event:'notificationError',message:'O ícone está indisponível. Ao fechar, a janela fica minimizada.'})
    }
  }
  async function permission(){
    const active=()=>win && !win.isDestroyed() && !locked && !closing && win.isVisible()
    if(!active())return denied('Abre o Orchard para ativar avisos.')
    try{
      if(!Notification.isSupported())return denied(unavailable)
      if(windows && !await shortcut(api,win))
        return denied('Para ativar os avisos no Windows é necessário o atalho do Orchard AI no menu Iniciar. Confirma a pasta da aplicação e o atalho existente.')
      if(!active())return denied('Abre o Orchard para ativar avisos.')
      return {allowed:true,message:'A apresentação dos avisos depende das definições de notificações do sistema.'}
    }catch{return denied(unavailable)}
  }
  function receive(row){
    const state=row.result?.state || row.result
    const prefs=state?.prefs || state
    if(typeof state?.vault?.locked==='boolean'){
      locked=state.vault.locked
      if(locked){
        background=notifications=waiting=false
        unread=0
        dismiss()
        removeIcon()
        return
      }
    }
    if(locked || closing)return
    const summary=row.summary || state?.summary || state?.routines
    if(typeof prefs?.routineBackground==='boolean' && typeof prefs?.routineNotifications==='boolean'){
      background=prefs.routineBackground
      notifications=prefs.routineNotifications
    }else if(!summary)return
    if(Number.isInteger(summary?.unread))unread=summary.unread
    updateIcon()
    if(!notifications || !unread)dismiss()
    if(row.event==='routine' && row.alert)notify()
  }
  return {
    receive, permission, restore,
    attach(w,hide){
      win=w
      win.webContents.on('did-start-loading',()=>{ready=false})
      win.on('close',event=>{
        if(!background || locked || closing)return
        event.preventDefault()
        hide()
        if(tray)win.hide()
        else win.minimize()
      })
    },
    healthy(){
      ready=true
      if(waiting){waiting=false;clicked()}
    },
    quit(){
      closing=true
      dismiss()
      removeIcon()
    }
  }
}
module.exports={agents}
