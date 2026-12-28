'use strict'

function guardianBadge(show){
  const badge=$('#hubBadge')
  if(!badge)return
  badge.hidden=!show
  badge.textContent=show?'•':''
  badge.title=show?uiText('Alterações no Guardian','Guardian changes'):''
}
function guardianNotice(e){
  guardianBadge(true)
  if(modal.open&&modal.dataset.kind==='guardian')return perform(()=>guardianRefresh('guardianRead'))
  if(!modal.open)showToast(e.message)
}
function guardianPanel(){
  dialog('Orchard Guardian',`<div id="guardianView" aria-live="polite">${uiText('A consultar o estado…','Checking status…')}</div>`,'guardian',true)
  return guardianRefresh('guardianRead')
}
async function guardianRefresh(op,confirmed=false){
  const target=$('#guardianView'), scope=gener
  if(!target||target.dataset.waiting)return
  const active=()=>state&&modal.open&&target.isConnected&&scope===gener
  if(!active())return
  target.dataset.waiting='1'
  const controls=[...target.querySelectorAll('button:not(:disabled)')]
  controls.forEach(b=>b.disabled=true)
  try{
    const info=await rpc(op,{confirmed})
    if(!active())return
    if(!info.unread)guardianBadge(false)
    $('#err').textContent=''
    guardianDraw(target,info)
    if(info.busy)setTimeout(()=>{if(active()&&!document.hidden)perform(()=>guardianRefresh('guardianRead'))},550)
  }finally{
    delete target.dataset.waiting
    controls.forEach(b=>b.disabled=false)
  }
}
function guardianDraw(target,info){
  const button=(key,title,style='secondary',blocked=false)=>'<button data-a="guardian'+key+'" class="'+style+'"'+(blocked?' disabled':'')+'>'+title+'</button>'
  const row=(type,name,detail)=>'<div class="guardianRow">'+icon(type,18)+'<span><strong>'+name+'</strong><small>'+detail+'</small></span></div>'
  if(!info.enabled){
    target.innerHTML='<div class="guardianBanner">'+icon('safety',22)+`<span><strong>${uiText('Observação local','Local monitoring')}</strong><small>${uiText('Desativada · Apenas durante esta sessão','Off · This session only')}</small></span></div>`+
      `<p>${uiText('Cria uma referência e compara as alterações de cinco em cinco minutos. O Orchard usa leituras locais e não encerra processos nem bloqueia ligações.','Create a baseline and compare changes every five minutes. Orchard reads local data without closing processes or blocking connections.')}</p>`+
      row('cpu',uiText('Programas em execução','Running programs'),uiText('Nomes dos executáveis visíveis ao utilizador, sem argumentos.','Names of programs visible to the user, without command arguments.'))+
      row('globe',uiText('Atividade TCP','TCP activity'),uiText('Contagem de ligações e portas locais em escuta. Os endereços são descartados.','Connection counts and local listening ports. Addresses are discarded.'))+
      row('clock',uiText('Itens de arranque','Startup items'),uiText('Nomes e metadados de entradas nas pastas habituais e, no Windows, alterações às chaves de arranque.','Names and metadata of entries in common startup folders, plus changes to startup keys on Windows.'))+
      `<small>${uiText('A referência e as últimas 20 verificações com alterações ficam em memória. Ao desativar, bloquear o cofre ou sair, os dados são descartados. Com a janela fechada, são necessárias as permissões de segundo plano das automatizações.','The baseline and the last 20 checks showing changes stay in memory. Turning monitoring off, locking the vault or quitting discards the data. Monitoring with the window closed requires background permission in Automations.')}</small>`+
      '<div class="bar">'+button('Start',uiText('Rever e ativar','Review and enable'),'primary')+'</div>'
    return
  }
  const time=at=>new Date(at).toLocaleString(uiLocale(),{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',second:'2-digit'})
  const values=(key,label)=>{
    const current=info.last?.[key],reference=info.reference?.[key]
    return '<div><small>'+label+'</small><strong>'+(current??'—')+`</strong><small>${uiText('Inicial ·','Initial ·')} `+(reference??'—')+'</small></div>'
  }
  const changes=list=>list.map(change=>
    '<div class="guardianChange"><strong>'+esc(change.title)+'</strong><div>'+esc(change.items)+'</div><small>'+esc(change.why)+'</small></div>').join('')
  target.innerHTML='<div class="guardianBanner">'+icon('safety',22)+'<span><strong>'+
    (info.busy?uiText('A verificar…','Checking…'):uiText('Ativo nesta sessão','Active this session'))+'</strong><small>'+
    (info.last?uiText('Referência · ','Baseline · ')+time(info.reference.at)+uiText(' · Última leitura · ',' · Last check · ')+time(info.last.at):uiText('A preparar a referência.','Preparing baseline.'))+
    '</small></span>'+button('Check',uiText('Verificar','Check'),'secondary',info.busy)+'</div>'+
    '<div class="guardianValues">'+values('processes',uiText('Programas','Programs'))+values('connections',uiText('Ligações TCP','TCP connections'))+values('listeners',uiText('Portas','Ports'))+values('startup',uiText('Arranque','Startup'))+'</div>'+
    (info.problem?`<p>${uiText('Algumas leituras estão indisponíveis. O sinal — indica dados em falta.','Some readings are unavailable. A dash (—) indicates missing data.')}</p>`:'')+
    (info.last?`<div class="guardianTitle">${uiText('Desde a referência','Since baseline')}</div>`+(changes(info.current)||
      `<small>${uiText('Sem alterações a assinalar nos dados comparáveis.','No changes in comparable data.')}</small>`):'')+
    (info.notices.length?`<div class="guardianTitle">${uiText('Histórico da sessão','Session history')}</div>`+info.notices.map(entry=>
      '<details><summary>'+time(entry.at)+' · '+esc(entry.changes[0].title)+'</summary>'+changes(entry.changes)+'</details>').join(''):'')+
    `<p class="guardianFoot">${uiText('Os avisos assinalam diferenças que podem ter causas normais. Esta observação é parcial e não substitui a proteção do sistema.','Alerts highlight differences that may have normal causes. Monitoring is partial and complements your system’s built-in protection.')}</p>`+
    '<div class="bar">'+button('Reset',uiText('Nova referência','New baseline'),'secondary',info.busy)+button('Stop',uiText('Desativar e esquecer','Disable and forget'),'secondary red')+'</div>'
}
function guardianAction(op){
  if(op==='guardianCheck'||op==='guardianStop')return guardianRefresh(op)
  if(!['guardianStart','guardianReset'].includes(op))return
  const reset=op==='guardianReset'
  confirmAction(reset?uiText('Criar nova referência?','Create a new baseline?'):uiText('Ativar o Guardian nesta sessão?','Enable Guardian for this session?'),
    reset?uiText('A nova leitura substitui a referência anterior e apaga o histórico da sessão.','The new reading will replace the previous baseline and clear session history.'):
      uiText('Autorizas a consulta local dos programas, contagens TCP, portas em escuta e itens de arranque a cada cinco minutos? A observação termina ao bloquear o cofre ou sair.','Allow local checks of programs, TCP counts, listening ports and startup items every five minutes? Monitoring stops when you lock the vault or quit.'),
    reset?uiText('Substituir','Replace'):uiText('Ativar nesta sessão','Enable for this session'),async()=>{
      await rpc(op,{confirmed:true})
      if(state&&modal.open)await guardianPanel()
    })
}
document.addEventListener('visibilitychange',()=>{
  if(!document.hidden&&modal.open&&modal.dataset.kind==='guardian')perform(()=>guardianRefresh('guardianRead'))
})
