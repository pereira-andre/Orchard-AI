'use strict'

// A base de dados do Orchard é o único armazenamento persistente desta área.
let smartTimer, smartLast='', smartReady=false, smartPosition=-1, smartVolatile=null, smartWriting=null

function smartReset(){
  clearTimeout(smartTimer)
  smartReady=false
  smartLast=''
  smartPosition=-1
  smartWriting=null
  smartVolatile=null
}
async function smartEnter(){
  smartReset()
  if(state.prefs.saveDrafts)try{
    const restored=await rpc('smartResume')
    const valid=(r)=>project(r.pid)&&(!r.cid||chat(r.cid)?.pid===r.pid)
    for(const entry of restored.drafts)if(valid(entry)&&entry.key===(entry.cid||'new'+entry.pid))
      drafts.set(entry.key,{text:entry.body,docs:[]})
    const dest=restored.session
    if(dest&&valid(dest)&&!chat(dest.cid)?.archived){
      const rows=dest.cid?await rpc('turns',{cid:dest.cid}):[]
      // A pessoa escolhe de novo as ferramentas e os anexos.
      pid=dest.pid
      cid=dest.cid
      turns=rows
      agent=programmer=false
      smartPosition=dest.position
    }
  }catch{showToast('Não foi possível retomar a sessão guardada.')}
  smartReady=true
}
function smartRestorePosition(){
  if(smartPosition<0)return
  thread.scrollTop=smartPosition
  scrolling=thread.scrollHeight-thread.scrollTop-thread.clientHeight<70
  $('#down').hidden=scrolling
  smartPosition=-1
}
function smartSchedule(){
  if(!smartReady||!state?.prefs?.saveDrafts||sending)return
  clearTimeout(smartTimer)
  smartTimer=setTimeout(smartFlush,400)
}
function smartFlush(){
  clearTimeout(smartTimer)
  if(!smartReady||!state?.prefs?.saveDrafts||sending||!project()||(cid&&!chat()))return smartWriting
  const d=draft()
  const body=d.entry||/^\s*\/(web|terminal|cmd|lixo|pasta|mover|copiar)\b/i.test(d.text)?'':d.text
  const position=scrolling?-1:Math.max(0,Math.round(thread.scrollTop))
  const payload={pid,cid,body,position}, key=JSON.stringify(payload)
  if(key===smartLast)return smartWriting
  smartLast=key
  smartWriting=rpc('smartSaveSession',payload).then(res=>{
    if(!res.saved&&state&&smartLast===key)showToast('Retira dados de acesso para guardar este rascunho.')
  }).catch(()=>{
    if(!state||smartLast!==key)return
    smartLast=''
    showToast('Não consegui guardar a sessão. Verifica o espaço disponível.')
  })
  return smartWriting
}
window.addEventListener('pagehide',smartFlush)
document.addEventListener('visibilitychange',()=>{
  if(document.hidden){
    smartFlush()
    if(smartVolatile)smartEndPrivate()
  }
})

const smartStarIcon='<svg aria-hidden="true" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><path d="m12 2.8 2.8 6.1 6.6.7-4.9 4.7 1.3 6.6-5.8-3.3-5.8 3.3 1.3-6.6-4.9-4.7 6.6-.7z"/></svg>'
const smartBranchIcon='<svg aria-hidden="true" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><circle cx="6" cy="5" r="2.5"/><circle cx="6" cy="19" r="2.5"/><circle cx="18" cy="5" r="2.5"/><path d="M6 8v8m12-8c0 7-12 3-12 8"/></svg>'
function smartIcon(key,id,label,graphic,active){
  return '<button class="icon" title="'+esc(label)+'" aria-label="'+esc(label)+'" data-a="smart'+key+'" data-id="'+esc(id)+'"'+
    (active==null?'':' aria-pressed="'+!!active+'"')+'>'+graphic+'</button>'
}
function smartEdit(t){
  return smartIcon('Edit',t.id,'Editar o pedido num novo ramo',icon('new',15))
}
function smartAnswer(t){
  return smartIcon('Star',t.id,t.meta?.starred?'Remover dos favoritos':'Guardar nos favoritos',smartStarIcon,!!t.meta?.starred)+
    smartIcon('Branch',t.id,'Criar ramo a partir desta resposta',smartBranchIcon)
}
function smartReport(meta){
  const sections=(meta.steps||[]).map((label,i)=>{
    const text=meta.reports?.[i]?.text
    return '<div class="smartReport">'+esc(label)+(text?'<div class="value">'+esc(text)+'</div>':'')+'</div>'
  })
  return sections.length?'<details class="steps"><summary>Equipa local · '+esc(meta.steps.at(-1))+'</summary>'+sections.join('')+'</details>':''
}
function smartComposer(d){
  smartSchedule()
  if((agent||programmer||d.entry)&&d.team)delete d.team
  if(d.team){
    $('#toolsNote').hidden=false
    $('#toolsNote').innerHTML=icon('agent',15)+' Equipa de '+(d.team==='code'?'programação':'análise')+' · Próximo pedido '+
      '<button class="icon" data-a="smartCancelTeam" title="Retirar equipa">'+icon('x',15)+'</button>'
  }
}
function smartIdle(){
  if(busy||mic||sending||creating||smartVolatile)throw Error('Termina primeiro a tarefa ou o ditado.')
}
function smartCard(key,graphic,title,info){
  return '<button class="smartCard" data-a="smart'+key+'">'+graphic+
    '<span><strong>'+esc(title)+'</strong><small>'+esc(info)+'</small></span></button>'
}
function smartPanel(){
  smartIdle()
  const resume=!!state.prefs.saveDrafts
  dialog('Conversas e equipa',
    '<div class="smartCards">'+
    smartCard('Team',icon('agent'),'Equipa local','Investigar, preparar, rever e validar.')+
    smartCard('Private',icon('lock'),'Conversa temporária','Só texto, sem histórico ou memórias.')+
    smartCard('Prompts',icon('doc'),'Instruções guardadas','Reutiliza pedidos neste projeto.')+
    smartCard('Stars',smartStarIcon,'Respostas favoritas','Volta a uma mensagem guardada.')+
    '</div><div class="smartSetting"><span><strong>Retomar sessão</strong><small>Guarda o texto dos rascunhos, a conversa e a posição de leitura. Os anexos por enviar e os comandos ficam de fora.</small></span>'+
    '<button data-a="smartSession" class="secondary" aria-pressed="'+resume+'">'+(resume?'Desativar':'Ativar')+'</button></div>'+
    '<div class="smartSetting"><span><strong>Contexto longo</strong><small>Após 22 mensagens em Conversa, o Orchard acrescenta excertos anteriores relacionados com o pedido.</small></span></div>'+
    '<div id="smartSuggestions" aria-live="polite"></div>','smart',true)
  if(!cid||!state.prefs.memoryEnabled)return
  const panel=$('#smartSuggestions')
  return rpc('smartList',{pid,cid}).then(data=>{
    if(!panel.isConnected||!modal.open||!data.suggestions.length)return
    panel.innerHTML='<strong>Queres guardar na memória?</strong><small>Escolhe uma sugestão para rever o texto e confirmar onde fica guardado.</small>'+
      data.suggestions.map((t,i)=>'<button data-a="smartSuggestion" data-id="'+i+'"><span>'+esc(t)+'</span>'+icon('arrow',15)+'</button>').join('')
  })
}
function smartTeamPanel(){
  dialog('Equipa local',
    '<p>O mesmo modelo trabalha em quatro etapas, uma de cada vez. A equipa recebe o contexto da conversa e propõe um resultado. Só o modo Programador aplica alterações autorizadas e executa testes.</p>'+
    '<ol class="smartStages"><li>Investigar os dados fornecidos</li><li>Preparar a resposta ou o código</li><li>Rever erros e casos limite</li><li>Validar e entregar a versão final</li></ol>'+
    '<div class="smartCards">'+smartCard('Analysis',icon('doc'),'Análise','Documentos, decisões e redação.')+
    smartCard('Code',icon('code'),'Programação','Propor código e testes.')+'</div>'+
    '<small>Aplica-se ao próximo pedido. O processamento demora mais. Podes interromper com Esc e consultar os resultados de cada etapa na conversa.</small>'+
    '<div class="bar"><button class="secondary" data-a="smartPanel">Voltar</button></div>','smart',true)
}
async function smartItems(kind){
  const prompts=kind==='Prompts'
  dialog(prompts?'Instruções guardadas':'Respostas favoritas',
    '<small>'+esc(project().name)+'</small><div class="smartItems" id="smartItems" aria-live="polite">A carregar…</div>'+
    '<div class="bar"><button data-a="smartPanel" class="secondary">Voltar</button>'+
    (prompts?'<button data-a="smartCreate" class="primary">Nova instrução</button>':'')+'</div>','smart',true)
  const panel=$('#smartItems')
  const data=await rpc('smartList',{pid,cid})
  if(!panel.isConnected||!modal.open)return
  const entries=prompts?data.prompts:data.stars
  panel.innerHTML=entries.map(row=>
    '<div><button data-a="'+(prompts?'smartUse':'smartJump')+'" data-id="'+esc(row.id)+'" data-chat="'+esc(row.cid)+'"><strong>'+esc(row.title)+'</strong><small>'+esc(row.body.slice(0,190))+'</small></button>'+
    (prompts?smartIcon('Update',row.id,'Editar instrução',icon('new',16))+smartIcon('DeletePrompt',row.id,'Eliminar instrução',icon('trash',16)):
      smartIcon('RemoveStar',row.id,'Remover dos favoritos',icon('x',16)))+'</div>'
  ).join('')||'<p>'+(prompts?'Guarda uma instrução frequente para a inserir sem a enviar.':'Usa a estrela junto de uma resposta para a guardar aqui.')+'</p>'
}
function smartPromptForm(row){
  form(row?'Editar instrução':'Nova instrução',
    '<label for="smartTitle">Nome</label><input autofocus id="smartTitle" maxlength="80" placeholder="Ex. Rever texto">'+
    '<label for="smartText">Instrução</label><textarea rows="7" maxlength="12000" id="smartText"></textarea>'+
    '<small>Disponível em '+esc(project().name)+'. Evita dados de acesso e informação sensível.</small>'+
    '<div class="bar"><button class="secondary" data-a="smartPrompts">Voltar</button><button class="primary" data-a="submit">Guardar</button></div>',
    async()=>{
      await rpc('smartSavePrompt',{pid,promptId:row?.id,title:$('#smartTitle').value,body:$('#smartText').value})
      if(state&&modal.open)await smartItems('Prompts')
    },'smart',true)
  $('#smartTitle').value=row?.title||''
  $('#smartText').value=row?.body||draft().text
}
function smartBranch(mid,edit){
  smartIdle()
  const source=cid
  confirmAction(edit?'Editar num novo ramo?':'Criar um novo ramo?',
    'A conversa original fica intacta. Só será copiado o texto '+(edit?'anterior ao pedido. Podes corrigir e reenviar a mensagem.':'até esta resposta.')+
    ' Os anexos, referências, comandos executados e autorizações ficam no original.',edit?'Editar pedido':'Criar ramo',
    async()=>{
      const result=await rpc('smartBranch',{pid,cid:source,mid,edit})
      if(!state||cid!==source)return
      state=result.state
      if(edit)drafts.set(result.cid,{text:result.text,docs:[]})
      await openChat(result.cid)
      box.focus()
    })
}

function smartEndPrivate(){
  const job=smartVolatile
  smartVolatile=null
  if(job?.cid)rpc('stop',{cid:job.cid}).catch(()=>{})
  if(job)job.rows=[]
  if(modal.dataset.kind==='smartPrivate'){
    if(modal.open)modal.close()
    modal.replaceChildren()
  }
}
function smartPrivatePanel(){
  smartIdle()
  if(!state.models.length)throw Error('Escolhe um modelo instalado.')
  const session=smartVolatile={rows:[],cid:null,sending:false}
  dialog('Conversa temporária',
    '<small>'+esc(modelLabel(state.prefs.model))+' · Só texto. Usa até seis trocas recentes e deixa de fora a biblioteca, memórias e ferramentas. Ao fechar, o Orchard descarta o conteúdo.</small>'+
    '<div id="smartThread" aria-live="polite"></div>'+
    '<label for="smartAsk">Mensagem</label><textarea rows="3" maxlength="12000" autocomplete="off" spellcheck="false" autofocus id="smartAsk" placeholder="Escreve aqui…"></textarea>'+
    '<div class="bar"><button class="secondary" data-a="smartEndPrivate">Fechar e descartar</button><button data-a="smartSend" class="primary">Enviar</button></div>',
    'smartPrivate',true)
  modal.addEventListener('close',()=>{if(smartVolatile===session)smartEndPrivate()},{once:true})
  $('#smartAsk').onkeydown=e=>{
    if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){
      e.preventDefault()
      if(!session.sending&&!session.cid)perform(smartSend)
    }
  }
}
function smartDraw(){
  const job=smartVolatile, panel=$('#smartThread')
  if(!job||!panel)return
  panel.innerHTML=job.rows.map((row,i)=>'<div class="'+(i%2?'smartReply':'smartQuestion')+'">'+esc(row)+'</div>').join('')
  if(job.cid){
    const live=document.createElement('div')
    live.className='smartReply'
    live.id='smartLive'
    live.textContent=job.live||'A preparar a resposta…'
    panel.append(live)
  }
  panel.scrollTop=panel.scrollHeight
  const button=$('[data-a=smartSend]')
  button.textContent=job.cid?'Parar':'Enviar'
  button.disabled=job.sending
}
async function smartSend(){
  const session=smartVolatile
  if(!session||session.sending||modal.dataset.kind!=='smartPrivate')return
  if(session.cid)return rpc('stop',{cid:session.cid})
  const text=$('#smartAsk').value.trim()
  if(!text)return
  session.sending=true
  $('#err').textContent=''
  smartDraw()
  try{
    const history=session.rows.slice(-12).map(s=>s.length<=2400?s:s.slice(0,1600)+' … '+s.slice(-780))
    const result=await rpc('smartPrivate',{model:state.prefs.model,history,text})
    if(session!==smartVolatile){rpc('stop',{cid:result.cid}).catch(()=>{});return}
    session.cid=result.cid
    session.live=''
    session.rows.push(text)
    $('#smartAsk').value=''
    $('#smartAsk').focus()
  }finally{session.sending=false;smartDraw()}
}
function smartEvent(e){
  if(e.event==='backendError'||e.event==='agentsHidden'){
    if(smartVolatile)smartEndPrivate()
    return false
  }
  if(typeof e.cid!=='string'||!e.cid.startsWith('volatile-'))return false
  const job=smartVolatile
  if(!job||job.cid!==e.cid||modal.dataset.kind!=='smartPrivate'||!modal.open)return true
  const panel=$('#smartThread'), live=$('#smartLive')
  if(e.event==='replace'){
    job.live=e.text
    live.textContent=e.text
    panel.scrollTop=panel.scrollHeight
  }else if(e.event==='delta'){
    if(!job.live)live.textContent=''
    job.live+=e.text
    live.append(document.createTextNode(e.text))
    panel.scrollTop=panel.scrollHeight
  }else if(e.event==='status'&&!job.live)live.textContent=e.text
  else if(e.event==='end'){
    job.cid=null
    if(e.turn.meta.error||e.turn.meta.stopped){
      $('#err').textContent=e.turn.meta.error||'Resposta interrompida.'
      if(!$('#smartAsk').value)$('#smartAsk').value=job.rows.at(-1)
      job.rows.pop()
    }else job.rows.push(e.turn.text)
    job.live=''
    state.loaded=null
    smartDraw()
  }
  return true
}
async function smartAction(a,id,el){
  if(a==='smartPrivate')return smartPrivatePanel()
  if(a==='smartSend')return smartSend()
  if(a==='smartEndPrivate')return smartEndPrivate()
  if(a==='smartPanel')return smartPanel()
  if(a==='smartTeam')return smartTeamPanel()
  if(a==='smartCancelTeam'){delete draft().team;composer();box.focus();return}
  if(a==='smartCode'||a==='smartAnalysis'){
    smartIdle()
    agent=programmer=false
    draft().entry=''
    draft().team=a==='smartCode'?'code':'analysis'
    modal.close();composer();box.focus();return
  }
  if(a==='smartSession'){
    const enabled=state.prefs.saveDrafts
    return confirmAction(enabled?'Desativar e esquecer a sessão?':'Retomar a sessão ao abrir?',
      enabled?'Os rascunhos guardados e a posição de leitura serão removidos. O texto atual continua na janela.':
       'O Orchard guarda localmente os rascunhos de texto, a conversa e a posição de leitura. '+
       (state.vault?.encrypted?'Ficam protegidos pelo cofre.':'O cofre está desligado. O texto ficará guardado sem encriptação adicional.'),
      enabled?'Desativar e esquecer':'Ativar',async()=>{
        clearTimeout(smartTimer)
        if(enabled){
          await rpc('smartForget')
          state.prefs.saveDrafts=false
          smartLast=''
        }else{
          await prefs({saveDrafts:true})
          await smartFlush()
        }
        await smartPanel()
      },enabled)
  }
  if(a==='smartEdit'||a==='smartBranch')return smartBranch(id,a==='smartEdit')
  if(a==='smartStar'||a==='smartRemoveStar'){
    const dest=a==='smartStar'?cid:el.closest('.smartItems>div').querySelector('[data-chat]').dataset.chat
    const starred=await rpc('smartStar',{pid,cid:dest,mid:id})
    const row=turns.find(t=>t.id===id)
    if(row){row.meta.starred=starred;messages()}
    if(a==='smartRemoveStar')return smartItems('Stars')
    return showToast(starred?'Resposta guardada nos favoritos.':'Resposta removida dos favoritos.')
  }
  if(a==='smartPrompts'||a==='smartStars')return smartItems(a.slice(5))
  if(a==='smartJump')return libraryJump(el.dataset.chat,id)
  if(a==='smartCreate')return smartPromptForm()
  if(a==='smartDeletePrompt')return confirmAction('Eliminar instrução?','A instrução será removida deste projeto.','Eliminar',async()=>{
    await rpc('smartRemovePrompt',{pid,promptId:id})
    await smartItems('Prompts')
  },true)
  if(a==='smartUpdate'||a==='smartUse'){
    const row=(await rpc('smartList',{pid,cid})).prompts.find(p=>p.id===id)
    if(!state||!modal.open||!el.isConnected||!row)return
    if(a==='smartUpdate')return smartPromptForm(row)
    const body=[draft().text,row.body].filter(Boolean).join('\n\n')
    if(body.length>12000)throw Error('Não cabe no rascunho. Reduz primeiro o texto.')
    draft().entry=''
    draft().text=body
    modal.close();composer();box.focus();return
  }
  if(a==='smartSuggestion')return memoryDialog(el.querySelector('span').textContent)
}
