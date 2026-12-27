'use strict'
const { contextBridge, ipcRenderer } = require('electron')

// O modelo e o conteúdo dos documentos nunca produzem eventos de aprovação.
let approved = false, setup = false, notifications = false, background = false
window.addEventListener('click', event => {
  if (!event.isTrusted) return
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
    if(data.action==='notificationPermission'){
      if(!notifications)throw Error('Ativa as notificações na janela dos agentes.')
      notifications=false
    }
    if(data.action==='prefs' && data.prefs?.routineBackground===true){
      if(!background)throw Error('Ativa o segundo plano na janela dos agentes.')
      background=false
    }
    if (data.action === 'setupPlan') {
      if (!setup) throw Error('Revê a configuração na janela do Orchard.')
      setup = false
    }
    if (data.action === 'decide' && data.accept) {
      if (!approved) throw Error('Confirma a proposta na janela do Orchard.')
      approved = false
    }
    ipcRenderer.send('orchard:request', data)
  },
  listen(handler) {
    ipcRenderer.on('orchard:reply', (_, data) => handler(data))
  }
})
