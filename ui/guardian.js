'use strict'

function guardianBadge(show){
  const badge=$('#hubBadge')
  if(!badge)return
  badge.hidden=!show
  badge.textContent=show?'•':''
  badge.title=show?'Alterações no Guardian':''
}
function guardianNotice(e){
  guardianBadge(true)
  if(modal.open&&modal.dataset.kind==='guardian')return perform(()=>guardianRefresh('guardianRead'))
  if(!modal.open)showToast(e.message)
}
function guardianPanel(){
  dialog('Orchard Guardian','<div id="guardianView" aria-live="polite">A consultar o estado…</div>','guardian',true)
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
    target.innerHTML='<div class="guardianBanner">'+icon('safety',22)+'<span><strong>Observação local</strong><small>Desativada · Apenas durante esta sessão</small></span></div>'+
      '<p>Cria uma referência e compara as alterações de cinco em cinco minutos. O Orchard usa leituras locais e não encerra processos nem bloqueia ligações.</p>'+
      row('cpu','Programas em execução','Nomes dos executáveis visíveis ao utilizador, sem argumentos.')+
      row('globe','Atividade TCP','Contagem de ligações e portas locais em escuta. Os endereços são descartados.')+
      row('clock','Itens de arranque','Nomes e metadados de entradas nas pastas habituais e, no Windows, alterações às chaves de arranque.')+
      '<small>A referência e as últimas 20 verificações com alterações ficam em memória. Ao desativar, bloquear o cofre ou sair, os dados são descartados. Com a janela fechada, são necessárias as permissões de segundo plano das automatizações.</small>'+
      '<div class="bar">'+button('Start','Rever e ativar','primary')+'</div>'
    return
  }
  const time=at=>new Date(at).toLocaleString('pt-PT',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',second:'2-digit'})
  const values=(key,label)=>{
    const current=info.last?.[key],reference=info.reference?.[key]
    return '<div><small>'+label+'</small><strong>'+(current??'—')+'</strong><small>Inicial · '+(reference??'—')+'</small></div>'
  }
  const changes=list=>list.map(change=>
    '<div class="guardianChange"><strong>'+esc(change.title)+'</strong><div>'+esc(change.items)+'</div><small>'+esc(change.why)+'</small></div>').join('')
  target.innerHTML='<div class="guardianBanner">'+icon('safety',22)+'<span><strong>'+
    (info.busy?'A verificar…':'Ativo nesta sessão')+'</strong><small>'+
    (info.last?'Referência · '+time(info.reference.at)+' · Última leitura · '+time(info.last.at):'A preparar a referência.')+
    '</small></span>'+button('Check','Verificar','secondary',info.busy)+'</div>'+
    '<div class="guardianValues">'+values('processes','Programas')+values('connections','Ligações TCP')+values('listeners','Portas')+values('startup','Arranque')+'</div>'+
    (info.problem?'<p>Algumas leituras estão indisponíveis. O sinal — indica dados em falta.</p>':'')+
    (info.last?'<div class="guardianTitle">Desde a referência</div>'+(changes(info.current)||
      '<small>Sem alterações a assinalar nos dados comparáveis.</small>'):'')+
    (info.notices.length?'<div class="guardianTitle">Histórico da sessão</div>'+info.notices.map(entry=>
      '<details><summary>'+time(entry.at)+' · '+esc(entry.changes[0].title)+'</summary>'+changes(entry.changes)+'</details>').join(''):'')+
    '<p class="guardianFoot">Os avisos assinalam diferenças que podem ter causas normais. Esta observação é parcial e não substitui a proteção do sistema.</p>'+
    '<div class="bar">'+button('Reset','Nova referência','secondary',info.busy)+button('Stop','Desativar e esquecer','secondary red')+'</div>'
}
function guardianAction(op){
  if(op==='guardianCheck'||op==='guardianStop')return guardianRefresh(op)
  if(!['guardianStart','guardianReset'].includes(op))return
  const reset=op==='guardianReset'
  confirmAction(reset?'Criar nova referência?':'Ativar o Guardian nesta sessão?',
    reset?'A nova leitura substitui a referência anterior e apaga o histórico da sessão.':
      'Autorizas a consulta local dos programas, contagens TCP, portas em escuta e itens de arranque a cada cinco minutos? A observação termina ao bloquear o cofre ou sair.',
    reset?'Substituir':'Ativar nesta sessão',async()=>{
      await rpc(op,{confirmed:true})
      if(state&&modal.open)await guardianPanel()
    })
}
document.addEventListener('visibilitychange',()=>{
  if(!document.hidden&&modal.open&&modal.dataset.kind==='guardian')perform(()=>guardianRefresh('guardianRead'))
})
