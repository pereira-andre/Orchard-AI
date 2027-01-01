'use strict'

let vaultBusy=false
const vaultSize=n=>(n/1048576).toLocaleString(uiLocale(),{maximumFractionDigits:1})+' MiB'

function vaultSettings(){
  const v=state.vault
  if(!v)return ''
  const full=v.size>v.enableLimit
  const actions=v.encrypted?
    `<button data-a="vaultLock" class="secondary">${uiText('Bloquear','Lock')}</button><button data-a="vaultChange" class="secondary">${uiText('Mudar palavra-passe','Change password')}</button><button class="secondary red" data-a="vaultDisable">${uiText('Desativar','Disable')}</button>`:
    v.available&&!full?`<button data-a="vaultEnable" class="secondary">${uiText('Ativar encriptação','Enable encryption')}</button>`:''
  const detail=v.encrypted?uiText('O histórico e as automatizações estão encriptados no disco. Bloqueia o cofre com ⇧⌘L para suspender as automatizações.','History and automations are encrypted on disk. Lock the vault with ⇧⌘L to suspend automations.'):
    uiText('A base de dados está guardada sem encriptação adicional. Podes protegê-la com uma palavra-passe.','Your database is stored without additional encryption. You can protect it with a password.')
  const limit=!v.available?uiText('A encriptação requer a biblioteca libsodium e SQLite com serialização.','Encryption requires libsodium and SQLite with serialization support.'):
    full?(v.encrypted?uiText('Aproximas-te do limite de ','You are approaching the limit of ')+vaultSize(v.limit)+uiText('. Desativa o cofre antes de guardar mais dados.','. Disable the vault before storing more data.'):uiText('A ativação requer uma base de dados até ','You can enable the vault for databases up to ')+vaultSize(v.enableLimit)+'.'):''
  return `<div class="vaultStatus"><div class="vaultHeading">${icon('lock',16)}${uiText('Cofre local ·','Local vault ·')} ${v.encrypted?uiText('Ativo','Active'):uiText('Desativado','Off')}<span>${vaultSize(v.size)}</span></div>
    <small>${detail}</small>${limit?'<small class="red">'+limit+'</small>':''}
    ${actions?'<div class="vaultButtons">'+actions+'</div>':''}</div>`
}

function showLock(v){
  mesa.close()
  smartReset()
  if(typeof hubReset==='function')hubReset()
  modelTests.reset()
  modelManager.reset()
  ++gener
  if(modal.open)modal.close()
  hidePopup()
  modal.replaceChildren()
  submitDialog=null
  turns=[];drafts.clear();pageOfArt=[];pictureObserver?.disconnect()
  state=busy=cid=pid=speaking=null
  sending=agent=programmer=false
  box.value=''
  box.disabled=false
  clearTimeout(paintTimer);paintTimer=null
  $('#toast').hidden=true
  routineBadge(null)
  for(const id of ['projects','chats','crumb','messages','attachments','chatTitle','toast','model','toolsNote','programFolder'])$('#'+id).replaceChildren()
  $('#vaultPass').value=''
  $('#vaultError').textContent=''
  $('#lockedHint').textContent=v.available?uiText('Desbloqueia o cofre para abrir as conversas e retomar as automatizações.','Unlock the vault to open chats and resume automations.'):uiText('A biblioteca de encriptação está indisponível. Reinstala a libsodium para abrires o cofre.','The encryption library is unavailable. Reinstall libsodium to open the vault.')
  $('#vaultPass').disabled=$('[data-a=vaultUnlock]').disabled=!v.available
  document.documentElement.dataset.theme=dark.matches?'dark':'light'
  document.body.classList.add('vaultLocked')
  $('#vaultScreen').hidden=false
  $('#vaultPass').focus()
}
async function enterOrchard(initial){
  state=initial
  pid=state.prefs.project
  $('#vaultScreen').hidden=true
  document.body.classList.remove('vaultLocked')
  applyTheme()
  await smartEnter()
  render(true);box.focus()
  smartRestorePosition()
  await rpc('healthy')
  preparePreferred()
  if(!state.models.length)showToast(uiText('Não encontrei os modelos locais. Verifica a pasta dos modelos Qwen.','No local models found. Check your Qwen models folder.'))
}

const vaultForms={
  vaultEnable:[uiText('Ativar o cofre local','Enable local vault'),uiText('Ativar encriptação','Enable encryption')],
  vaultDisable:[uiText('Desativar a encriptação?','Disable encryption?'),uiText('Desativar','Disable')],
  vaultChange:[uiText('Mudar a palavra-passe','Change password'),uiText('Guardar alteração','Save change')],
  vaultLock:[uiText('Bloquear o cofre?','Lock vault?'),uiText('Bloquear','Lock')]
}
function askVault(op){
  if(busy||sending||creating||mic)throw Error(uiText('Termina primeiro a tarefa ou o ditado.','Finish the current task or dictation first.'))
  const [title,confirm]=vaultForms[op]
  const field=(id,label,focus=false)=>`<label for="${id}">${label}</label><input id="${id}" type="password" autocomplete="off" spellcheck="false" maxlength="1024" ${focus?'autofocus':''}>`
  const creatingKey=op==='vaultEnable'||op==='vaultChange'
  const hasDraft=[...drafts.values()].some(d=>d.text||d.docs.length)
  const pendingWork=op==='vaultLock'&&workspacePending().length>0
  const workWarning=pendingWork?uiText(
    ' Há texto por guardar na área de trabalho. O texto que não ficar guardado será descartado ao bloquear. Cancela para o guardar primeiro.',
    ' You have unsaved workspace drafts. Locking will discard any unsaved text. Cancel to save it first.'):''
  const discard=pendingWork&&(!state.prefs.saveDrafts||workspacePending().some(f=>f.problem))
  const info={
    vaultEnable:uiText('Protege conversas, anexos guardados, imagens, definições e automatizações. Fecha outras versões do Orchard e guarda uma cópia segura antes de continuar. Os originais, as cópias anteriores e as exportações ficam fora do cofre.','Protects chats, saved attachments, images, settings and automations. Close any other copies of Orchard and make a secure backup before continuing. Original files, earlier backups and exports stay outside the vault.'),
    vaultChange:uiText('A nova palavra-passe protege a base de dados atual. Cópias anteriores continuam a usar a proteção que tinham.','Your new password protects the current database. Existing backups keep their previous protection.'),
    vaultDisable:uiText('O Orchard voltará a guardar a base de dados local sem encriptação adicional. Na próxima abertura não será pedida a palavra-passe.','Orchard will store the local database without additional encryption. It will open without a password next time.'),
    vaultLock:uiText('As automatizações ficam suspensas até voltares a abrir o cofre.','Automations will pause until you unlock the vault.')+(hasDraft?(state.prefs.saveDrafts?uiText(' Os rascunhos de texto guardados ficam no cofre. Os anexos pendentes e os pedidos de ferramentas serão descartados.',' Saved text drafts will remain in the vault. Pending attachments and tool requests will be discarded.'):uiText(' Tens rascunhos por enviar. Ao bloquear, o texto e os anexos desses rascunhos serão descartados.',' You have unsent drafts. Locking the vault will discard their text and attachments.')):'')
  }
  const old=op==='vaultChange'||op==='vaultDisable'
  dialog(title,`<p>${info[op]}${workWarning}</p>
    ${old?field('vaultCurrent',uiText('Palavra-passe atual','Current password'),true):''}
    ${creatingKey?field('vaultNew',uiText('Nova palavra-passe · mínimo de 12 caracteres','New password · at least 12 characters'),!old)+field('vaultRepeat',uiText('Repetir palavra-passe','Repeat password'))+
      `<p class="vaultNotice">${uiText('Se perderes a palavra-passe, não há recuperação. Guarda-a em segurança. O cofre usa memória adicional e admite até','Store your password securely. If you lose it, there is no recovery. The vault uses extra memory and can hold up to')} `+vaultSize(state.vault.limit)+` ${uiText('de dados.','of data.')}</p>`:''}
    <div class="bar"><button class="secondary" data-a="close">${uiText('Cancelar','Cancel')}</button>
    <button class="${op==='vaultDisable'||op==='vaultLock'&&(hasDraft||pendingWork)?'danger':'primary'}" data-a="vaultConfirm" data-id="${op}" data-discard-work="${!!discard}">${discard?uiText('Bloquear e descartar','Lock and discard'):confirm}</button></div>`,'vault')
}
modal.addEventListener('close',()=>{
  if(modal.dataset.kind==='vault')for(const el of $$('#modal input[type=password]'))el.value=''
})
modal.addEventListener('cancel',e=>{if(vaultBusy)e.preventDefault()})

async function vaultAction(a,el){
  if(vaultBusy)return
  if(a==='vaultUnlock'&&!state){
    const input=$('#vaultPass')
    if(!input.value||input.disabled)return
    vaultBusy=input.disabled=$('[data-a=vaultUnlock]').disabled=true
    $('#vaultError').textContent=''
    try{
      const password=$('#vaultPass').value
      const unlock=rpc('vaultUnlock',{password})
      input.value=''
      await enterOrchard(await unlock)
    }catch(error){
      if(state)failure(error)
      else $('#vaultError').textContent=error.message
    }finally{
      vaultBusy=input.disabled=$('[data-a=vaultUnlock]').disabled=false
      if(!state)input.focus()
    }
    return
  }
  if(!state)return
  if(Object.hasOwn(vaultForms,a))return askVault(a)
  if(a!=='vaultConfirm'||!modal.open||modal.dataset.kind!=='vault'||!el?.isConnected)return
  const op=el.dataset.id
  if(!Object.hasOwn(vaultForms,op))return
  const newPassword=$('#vaultNew')?.value,password=$('#vaultCurrent')?.value
  if(newPassword!==$('#vaultRepeat')?.value)throw Error(uiText('As palavras-passe não coincidem.','The passwords do not match.'))
  if(op==='vaultLock'){
    if(vaultBusy)return
    vaultBusy=true
    try{
      const [,savedWork]=await Promise.all([smartFlush(),workspaceFlushAll()])
      if(!savedWork&&el.dataset.discardWork!=='true'){
        askVault(op)
        return
      }
    }finally{vaultBusy=false}
    if(!modal.open||!el.isConnected||!state)return
  }
  if(op==='vaultLock'&&pending.size)throw Error(uiText('Há operações em curso. Aguarda um momento.','Some operations are still running. Wait a moment.'))
  vaultBusy=true
  for(const b of $$('#modal button, #modal input'))b.disabled=true
  try{
    const next=await rpc(op,{password,newPassword,confirmed:true})
    if(op==='vaultLock')return showLock(next.vault)
    state=next
    modal.close()
    render()
    showToast(op==='vaultEnable'?uiText('Cofre ativado.','Vault enabled.'):op==='vaultChange'?uiText('Palavra-passe alterada.','Password changed.'):uiText('Encriptação desativada.','Encryption disabled.'))
  }finally{
    vaultBusy=false
    for(const b of $$('#modal button, #modal input'))b.disabled=false
  }
}
