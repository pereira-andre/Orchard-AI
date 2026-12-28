'use strict'

let vaultBusy=false
const vaultSize=n=>(n/1048576).toLocaleString('pt-PT',{maximumFractionDigits:1})+' MiB'

function vaultSettings(){
  const v=state.vault
  if(!v)return ''
  const full=v.size>v.enableLimit
  const actions=v.encrypted?
    '<button data-a="vaultLock" class="secondary">Bloquear</button><button data-a="vaultChange" class="secondary">Mudar palavra-passe</button><button class="secondary red" data-a="vaultDisable">Desativar</button>':
    v.available&&!full?'<button data-a="vaultEnable" class="secondary">Ativar encriptação</button>':''
  const detail=v.encrypted?'O histórico e as automatizações estão encriptados no disco. Bloqueia o cofre com ⇧⌘L para suspender as automatizações.':
    'A base de dados está guardada sem encriptação adicional. Podes protegê-la com uma palavra-passe.'
  const limit=!v.available?'A encriptação requer a biblioteca libsodium e SQLite com serialização.':
    full?(v.encrypted?'Aproximas-te do limite de '+vaultSize(v.limit)+'. Desativa o cofre antes de guardar mais dados.':'A ativação requer uma base de dados até '+vaultSize(v.enableLimit)+'.'):''
  return `<div class="vaultStatus"><div class="vaultHeading">${icon('lock',16)}Cofre local · ${v.encrypted?'Ativo':'Desativado'}<span>${vaultSize(v.size)}</span></div>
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
  $('#lockedHint').textContent=v.available?'Desbloqueia o cofre para abrir as conversas e retomar as automatizações.':'A biblioteca de encriptação está indisponível. Reinstala a libsodium para abrires o cofre.'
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
  if(!state.models.length)showToast('Não encontrei os modelos locais. Verifica a pasta dos modelos Qwen.')
}

const vaultForms={
  vaultEnable:['Ativar o cofre local','Ativar encriptação'],
  vaultDisable:['Desativar a encriptação?','Desativar'],
  vaultChange:['Mudar a palavra-passe','Guardar alteração'],
  vaultLock:['Bloquear o cofre?','Bloquear']
}
function askVault(op){
  if(busy||sending||creating||mic)throw Error('Termina primeiro a tarefa ou o ditado.')
  const [title,confirm]=vaultForms[op]
  const field=(id,label,focus=false)=>`<label for="${id}">${label}</label><input id="${id}" type="password" autocomplete="off" spellcheck="false" maxlength="1024" ${focus?'autofocus':''}>`
  const creatingKey=op==='vaultEnable'||op==='vaultChange'
  const hasDraft=[...drafts.values()].some(d=>d.text||d.docs.length)
  const info={
    vaultEnable:'Protege conversas, anexos guardados, imagens, definições e automatizações. Fecha outras versões do Orchard e guarda uma cópia segura antes de continuar. Os originais, as cópias anteriores e as exportações ficam fora do cofre.',
    vaultChange:'A nova palavra-passe protege a base de dados atual. Cópias anteriores continuam a usar a proteção que tinham.',
    vaultDisable:'O Orchard voltará a guardar a base de dados local sem encriptação adicional. Na próxima abertura não será pedida a palavra-passe.',
    vaultLock:'As automatizações ficam suspensas até voltares a abrir o cofre.'+(hasDraft?(state.prefs.saveDrafts?' Os rascunhos de texto guardados ficam no cofre. Os anexos pendentes e os pedidos de ferramentas serão descartados.':' Tens rascunhos por enviar. Ao bloquear, o texto e os anexos desses rascunhos serão descartados.'):'')
  }
  const old=op==='vaultChange'||op==='vaultDisable'
  dialog(title,`<p>${info[op]}</p>
    ${old?field('vaultCurrent','Palavra-passe atual',true):''}
    ${creatingKey?field('vaultNew','Nova palavra-passe · mínimo de 12 caracteres',!old)+field('vaultRepeat','Repetir palavra-passe')+
      '<p class="vaultNotice">Se perderes a palavra-passe, não há recuperação. Guarda-a em segurança. O cofre usa memória adicional e admite até '+vaultSize(state.vault.limit)+' de dados.</p>':''}
    <div class="bar"><button class="secondary" data-a="close">Cancelar</button>
    <button class="${op==='vaultDisable'||op==='vaultLock'&&hasDraft?'danger':'primary'}" data-a="vaultConfirm" data-id="${op}">${confirm}</button></div>`,'vault')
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
  if(newPassword!==$('#vaultRepeat')?.value)throw Error('As palavras-passe não coincidem.')
  if(op==='vaultLock')await smartFlush()
  if(op==='vaultLock'&&pending.size)throw Error('Há operações em curso. Aguarda um momento.')
  vaultBusy=true
  for(const b of $$('#modal button, #modal input'))b.disabled=true
  try{
    const next=await rpc(op,{password,newPassword,confirmed:true})
    if(op==='vaultLock')return showLock(next.vault)
    state=next
    modal.close()
    render()
    showToast(op==='vaultEnable'?'Cofre ativado.':op==='vaultChange'?'Palavra-passe alterada.':'Encriptação desativada.')
  }finally{
    vaultBusy=false
    for(const b of $$('#modal button, #modal input'))b.disabled=false
  }
}
