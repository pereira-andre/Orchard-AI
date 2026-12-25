'use strict'
const { contextBridge, ipcRenderer } = require('electron')

// O modelo e o conteúdo dos documentos nunca produzem eventos de aprovação.
let approved = false, setup = false
window.addEventListener('click', event => {
  if (!event.isTrusted) return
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
