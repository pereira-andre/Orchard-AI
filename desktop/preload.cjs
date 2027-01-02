'use strict'
const { contextBridge, ipcRenderer } = require('electron')

const {choice,system}=ipcRenderer.sendSync('orchard:locale')
contextBridge.exposeInMainWorld('orchardLanguage',choice)
contextBridge.exposeInMainWorld('orchardSystemLanguage',system)
const tr=(pt,en)=>(choice==='system'?system:choice)==='en'?en:pt

if(location.pathname.endsWith('/accessQuick.html')){
  contextBridge.exposeInMainWorld('orchardQuick',{post(data){
    if(data?.action==='cancel'||data?.action==='compose')ipcRenderer.send('orchard:quick',data)
  }})
}else{
// O modelo e o conteúdo dos documentos nunca produzem eventos de aprovação.
let approved = false, setup = false, notifications = false, background = false
let accessGesture = ''
let careGesture = ''
let managerGesture = false
let mesaGesture = false
let controlGesture = false
const careKeys={
  folder:'Folder',backup:'Backup',saveSchedule:'Schedule',delete:'Remove',
  inspect:'Preview',restore:'Restore',saveUpdates:'Updates',check:'Check',
  download:'Download',confirmInstall:'Install',confirmCompact:'Compact',
  confirmPrune:'Prune',confirmRepair:'Repair',confirmDeps:'Dependencies'
}
window.addEventListener('click', event => {
  if (!event.isTrusted) return
  if (event.target.closest('#routineControl button[data-cc=confirm]')) {
    controlGesture = true
    setTimeout(() => { controlGesture = false }, 0)
  }
  if (event.target.closest('#mesa[open] #ms-sheet[open] button[data-m=accept]')) {
    mesaGesture = true
    setTimeout(() => { mesaGesture = false }, 0)
  }
  if (event.target.closest('button[data-manager-confirm]')) {
    managerGesture = true
    setTimeout(() => { managerGesture = false }, 0)
  }
  const care=event.target.closest('button[data-care]')?.dataset.care
  if(care&&Object.hasOwn(careKeys,care)){
    careGesture='continuity'+careKeys[care]
    setTimeout(()=>{careGesture=''},0)
  }
  const action=event.target.closest('button[data-access]')?.dataset.access
  if(action){
    accessGesture=action
    setTimeout(()=>{accessGesture=''},0)
  }
  if(event.target.closest('button[data-a=routineNotifications]')){
    notifications=true
    setTimeout(()=>{notifications=false},0)
  }
  if(event.target.closest('button[data-a=routineBackground]')){
    background=true
    setTimeout(()=>{background=false},0)
  }
  if (event.target.closest('button[data-a=setupReview]')) {
    setup = true
    setTimeout(() => { setup = false }, 0)
  }
  if (!event.target.closest('button[data-a=approve]')) return
  approved = true
  setTimeout(() => { approved = false }, 0)
}, true)
contextBridge.exposeInMainWorld('orchard', {
  post(data) {
    if(data.action==='routineControlResume'||data.action==='routineControlRun'){
      if(!controlGesture)throw Error(tr('Confirma a ação no Centro de controlo.','Confirm this action in Control Center.'))
      controlGesture=false
    }
    if(data.action==='mesaAdvance'||(data.token && (['mesaRun','mesaSchedule','mesaDataClear','mesaInboxDelete','mesaTeamSave','mesaTeamForget','mesaTeamDelete','mesaHistoryClear'].includes(data.action)))){
      if(!mesaGesture)throw Error(tr('Confirma os acessos na Mesa de agentes.','Confirm access on the Agent Canvas.'))
      mesaGesture=false
    }
    if(data.action==='managerApply'){
      if(!managerGesture)throw Error(tr('Confirma a operação no gestor de modelos.','Confirm the action in the model manager.'))
      managerGesture=false
    }
    if(data.action?.startsWith('continuity')&&data.action!=='continuityInfo'){
      if(careGesture!==data.action)throw Error(tr('Confirma a ação no painel Manutenção.','Confirm the action in the Maintenance panel.'))
      careGesture=''
    }
    if(['accessShortcut','accessQuick','accessCapture'].includes(data.action)){
      if(accessGesture!==data.action)throw Error(tr('Confirma a ação no painel Acesso rápido.','Confirm the action in the Quick Access panel.'))
      accessGesture=''
    }
    if(data.action==='notificationPermission'){
      if(!notifications)throw Error(tr('Ativa as notificações na janela das automatizações.','Enable notifications in the Automations window.'))
      notifications=false
    }
    if(data.action==='prefs' && data.prefs?.routineBackground===true){
      if(!background)throw Error(tr('Ativa o segundo plano na janela das automatizações.','Enable background tasks in the Automations window.'))
      background=false
    }
    if (data.action === 'setupPlan') {
      if (!setup) throw Error(tr('Revê a configuração na janela do Orchard.','Review setup in the Orchard window.'))
      setup = false
    }
    if (data.action === 'decide' && data.accept) {
      if (!approved) throw Error(tr('Confirma a proposta na janela do Orchard.','Confirm the proposal in the Orchard window.'))
      approved = false
    }
    ipcRenderer.send('orchard:request', data)
  },
  listen(handler) {
    ipcRenderer.on('orchard:reply', (_, data) => handler(data))
  }
})
}
