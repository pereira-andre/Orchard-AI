'use strict'
const { contextBridge, ipcRenderer } = require('electron')

// O modelo e o conteúdo dos documentos nunca produzem eventos de aprovação.
let approved = false
window.addEventListener('click', event => {
  if (!event.isTrusted || !event.target.closest('button[data-a=approve]')) return
  approved = true
  setTimeout(() => { approved = false }, 0)
}, true)
contextBridge.exposeInMainWorld('orchard', {
  post(data) {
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
