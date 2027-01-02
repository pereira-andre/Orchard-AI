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
  }catch{showToast(uiText('Não foi possível retomar a sessão guardada.','Unable to resume the saved session.'))}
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
// A tool selection can be cleared by switching modes. Keep its text out of
// session storage until the user empties or discards the draft, even if
// session saving was off when they typed it.
function toolDraft(d){
  if(!d.text)d.toolText=false
  else if(d.entry||/^\s*\/(web|pesquisar|search|terminal|cmd|lixo|pasta|mover|copiar|trash|folder|move|copy|test|build|testar|compilar)\b/i.test(d.text))d.toolText=true
  return d.toolText
}
function smartFlush(){
  clearTimeout(smartTimer)
  if(!smartReady||!state?.prefs?.saveDrafts||sending||!project()||(cid&&!chat()))return smartWriting
  const d=draft()
  const body=toolDraft(d)?'':d.text
  const position=scrolling?-1:Math.max(0,Math.round(thread.scrollTop))
  const payload={pid,cid,body,position}, key=JSON.stringify(payload)
  if(key===smartLast)return smartWriting
  smartLast=key
  smartWriting=rpc('smartSaveSession',payload).then(res=>{
    if(!res.saved&&state&&smartLast===key)showToast(uiText('Retira comandos ou dados de acesso para guardar este rascunho.','Remove commands or credentials before saving this draft.'))
  }).catch(()=>{
    if(!state||smartLast!==key)return
    smartLast=''
    showToast(uiText('Não consegui guardar a sessão. Verifica o espaço disponível.','Unable to save the session. Check available disk space.'))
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
  return smartIcon('Edit',t.id,uiText('Editar o pedido num novo ramo','Edit request in a new branch'),icon('new',15))
}
function smartAnswer(t){
  return smartIcon('Star',t.id,t.meta?.starred?uiText('Remover dos favoritos','Remove from favorites'):uiText('Guardar nos favoritos','Add to favorites'),smartStarIcon,!!t.meta?.starred)+
    smartIcon('Branch',t.id,uiText('Criar ramo a partir desta resposta','Branch from this reply'),smartBranchIcon)
}
function smartReport(meta){
  const sections=(meta.steps||[]).map((label,i)=>{
    const text=meta.reports?.[i]?.text
    return '<div class="smartReport">'+esc(label)+(text?'<div class="value">'+esc(text)+'</div>':'')+'</div>'
  })
  return sections.length?`<details class="steps"><summary>${uiText('Equipa local ·','Local team ·')} `+esc(meta.steps.at(-1))+'</summary>'+sections.join('')+'</details>':''
}
function smartComposer(d){
  if(toolDraft(d)&&!d.entry&&!d.team&&state.prefs.saveDrafts&&$('#toolsNote').hidden){
    $('#toolsNote').hidden=false
    $('#toolsNote').textContent=uiText('Este rascunho de ferramenta é temporário. Limpa o texto para retomar a gravação.',
      'This tool draft is temporary. Clear the text to resume saving drafts.')
  }
  smartSchedule()
  if((agent||programmer||d.entry)&&d.team)delete d.team
  if(d.team){
    $('#toolsNote').hidden=false
    $('#toolsNote').innerHTML=icon('agent',15)+uiText(' Equipa de ',' Team for ')+(d.team==='code'?uiText('programação','coding'):uiText('análise','analysis'))+uiText(' · Próximo pedido ',' · Next request ')+
      `<button class="icon" data-a="smartCancelTeam" title="${uiText('Retirar equipa','Remove team')}">`+icon('x',15)+'</button>'
  }
}
function smartIdle(){
  if(busy||mic||sending||creating||smartVolatile)throw Error(uiText('Termina primeiro a tarefa ou o ditado.','Finish the current task or dictation first.'))
}
function smartCard(key,graphic,title,info){
  return '<button class="smartCard" data-a="smart'+key+'">'+graphic+
    '<span><strong>'+esc(title)+'</strong><small>'+esc(info)+'</small></span></button>'
}
function smartPanel(){
  smartIdle()
  const resume=!!state.prefs.saveDrafts
  dialog(uiText('Conversas e equipa','Chats and teams'),
    '<div class="smartCards">'+
    smartCard('Team',icon('agent'),uiText('Equipa local','Local team'),uiText('Investigar, preparar, rever e validar.','Research, draft, review and validate.'))+
    smartCard('Private',icon('lock'),uiText('Conversa temporária','Temporary chat'),uiText('Só texto, sem histórico ou memórias.','Text only, without history or memories.'))+
    smartCard('Prompts',icon('doc'),uiText('Instruções guardadas','Saved prompts'),uiText('Reutiliza pedidos neste projeto.','Reuse requests in this project.'))+
    smartCard('Stars',smartStarIcon,uiText('Respostas favoritas','Favorite replies'),uiText('Volta a uma mensagem guardada.','Return to a saved message.'))+
    `</div><div class="smartSetting"><span><strong>${uiText('Retomar sessão','Resume session')}</strong><small>${uiText('Guarda os rascunhos de conversa e da área de trabalho por projeto, a conversa e a posição de leitura. Os anexos por enviar e os comandos ficam de fora.','Saves chat and workspace drafts per project, the chat and reading position. Unsent attachments and commands are excluded.')}</small></span>`+
    '<button data-a="smartSession" class="secondary" aria-pressed="'+resume+'">'+(resume?uiText('Desativar','Disable'):uiText('Ativar','Enable'))+'</button></div>'+
    `<div class="smartSetting"><span><strong>${uiText('Contexto longo','Long context')}</strong><small>${uiText('Após 22 mensagens em Conversa, o Orchard acrescenta excertos anteriores relacionados com o pedido.','After 22 messages in Chat, Orchard adds earlier excerpts related to your request.')}</small></span></div>`+
    '<div id="smartSuggestions" aria-live="polite"></div>','smart',true)
  if(!cid||!state.prefs.memoryEnabled)return
  const panel=$('#smartSuggestions')
  return rpc('smartList',{pid,cid}).then(data=>{
    if(!panel.isConnected||!modal.open||!data.suggestions.length)return
    panel.innerHTML=`<strong>${uiText('Queres guardar na memória?','Save to memory?')}</strong><small>${uiText('Escolhe uma sugestão para rever o texto e confirmar onde fica guardado.','Choose a suggestion to review the text and confirm where to save it.')}</small>`+
      data.suggestions.map((t,i)=>'<button data-a="smartSuggestion" data-id="'+i+'"><span>'+esc(t)+'</span>'+icon('arrow',15)+'</button>').join('')
  })
}
function smartTeamPanel(){
  dialog(uiText('Equipa local','Local team'),
    `<p>${uiText('O mesmo modelo trabalha em quatro etapas, uma de cada vez. A equipa recebe o contexto da conversa e propõe um resultado. Só o modo Programador aplica alterações autorizadas e executa testes.','The same model works through four stages in order. The team receives the chat context and proposes a result. Only Developer mode can apply approved changes and run tests.')}</p>`+
    `<ol class="smartStages"><li>${uiText('Investigar os dados fornecidos','Research the supplied information')}</li><li>${uiText('Preparar a resposta ou o código','Draft the answer or code')}</li><li>${uiText('Rever erros e casos limite','Check for errors and edge cases')}</li><li>${uiText('Validar e entregar a versão final','Validate and deliver the final version')}</li></ol>`+
    '<div class="smartCards">'+smartCard('Analysis',icon('doc'),uiText('Análise','Analysis'),uiText('Documentos, decisões e redação.','Documents, decisions and writing.'))+
    smartCard('Code',icon('code'),uiText('Programação','Coding'),uiText('Propor código e testes.','Propose code and tests.'))+'</div>'+
    `<small>${uiText('Aplica-se ao próximo pedido. O processamento demora mais. Podes interromper com Esc e consultar os resultados de cada etapa na conversa.','Applies to the next request. Processing takes longer. Press Esc to stop and review the result of each stage in the chat.')}</small>`+
    `<div class="bar"><button class="secondary" data-a="smartPanel">${uiText('Voltar','Back')}</button></div>`,'smart',true)
}
async function smartItems(kind){
  const prompts=kind==='Prompts'
  dialog(prompts?uiText('Instruções guardadas','Saved prompts'):uiText('Respostas favoritas','Favorite replies'),
    '<small>'+esc(project().name)+`</small><div class="smartItems" id="smartItems" aria-live="polite">${uiText('A carregar…','Loading…')}</div>`+
    `<div class="bar"><button data-a="smartPanel" class="secondary">${uiText('Voltar','Back')}</button>`+
    (prompts?`<button data-a="smartCreate" class="primary">${uiText('Nova instrução','New prompt')}</button>`:'')+'</div>','smart',true)
  const panel=$('#smartItems')
  const data=await rpc('smartList',{pid,cid})
  if(!panel.isConnected||!modal.open)return
  const entries=prompts?data.prompts:data.stars
  panel.innerHTML=entries.map(row=>
    '<div><button data-a="'+(prompts?'smartUse':'smartJump')+'" data-id="'+esc(row.id)+'" data-chat="'+esc(row.cid)+'"><strong>'+esc(row.title)+'</strong><small>'+esc(row.body.slice(0,190))+'</small></button>'+
    (prompts?smartIcon('Update',row.id,uiText('Editar instrução','Edit prompt'),icon('new',16))+smartIcon('DeletePrompt',row.id,uiText('Eliminar instrução','Delete prompt'),icon('trash',16)):
      smartIcon('RemoveStar',row.id,uiText('Remover dos favoritos','Remove from favorites'),icon('x',16)))+'</div>'
  ).join('')||'<p>'+(prompts?uiText('Guarda uma instrução frequente para a inserir sem a enviar.','Save a frequent prompt to insert it without sending.'):uiText('Usa a estrela junto de uma resposta para a guardar aqui.','Use the star next to a reply to save it here.'))+'</p>'
}
function smartPromptForm(row){
  form(row?uiText('Editar instrução','Edit prompt'):uiText('Nova instrução','New prompt'),
    `<label for="smartTitle">${uiText('Nome','Name')}</label><input autofocus id="smartTitle" maxlength="80" placeholder="${uiText('Ex. Rever texto','e.g. Review text')}">`+
    `<label for="smartText">${uiText('Instrução','Prompt')}</label><textarea rows="7" maxlength="12000" id="smartText"></textarea>`+
    `<small>${uiText('Disponível em','Available in')} `+esc(project().name)+`${uiText('. Evita dados de acesso e informação sensível.','. Avoid credentials and sensitive information.')}</small>`+
    `<div class="bar"><button class="secondary" data-a="smartPrompts">${uiText('Voltar','Back')}</button><button class="primary" data-a="submit">${uiText('Guardar','Save')}</button></div>`,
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
  confirmAction(edit?uiText('Editar num novo ramo?','Edit in a new branch?'):uiText('Criar um novo ramo?','Create a new branch?'),
    uiText('A conversa original fica intacta. Só será copiado o texto ','The original chat stays intact. Only text will be copied ')+(edit?uiText('anterior ao pedido. Podes corrigir e reenviar a mensagem.','from before the request. You can edit and resend your message.'):uiText('até esta resposta.','up to this reply.'))+
    uiText(' Os anexos, referências, comandos executados e autorizações ficam no original.',' Attachments, references, executed commands and permissions stay in the original.'),edit?uiText('Editar pedido','Edit request'):uiText('Criar ramo','Create branch'),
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
  if(!state.models.length)throw Error(uiText('Escolhe um modelo instalado.','Choose an installed model.'))
  const session=smartVolatile={rows:[],cid:null,sending:false}
  dialog(uiText('Conversa temporária','Temporary chat'),
    '<small>'+esc(modelLabel(state.prefs.model))+` ${uiText('· Só texto. Usa até seis trocas recentes e deixa de fora a biblioteca, memórias e ferramentas. Ao fechar, o Orchard descarta o conteúdo.','· Text only. Uses up to six recent exchanges. Library, memories and tools are excluded. Closing the window discards the content.')}</small>`+
    '<div id="smartThread" aria-live="polite"></div>'+
    `<label for="smartAsk">${uiText('Mensagem','Message')}</label><textarea rows="3" maxlength="12000" autocomplete="off" spellcheck="false" autofocus id="smartAsk" placeholder="${uiText('Escreve aqui…','Type here…')}"></textarea>`+
    `<div class="bar"><button class="secondary" data-a="smartEndPrivate">${uiText('Fechar e descartar','Close and discard')}</button><button data-a="smartSend" class="primary">${uiText('Enviar','Send')}</button></div>`,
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
    live.textContent=job.live||uiText('A preparar a resposta…','Preparing a reply…')
    panel.append(live)
  }
  panel.scrollTop=panel.scrollHeight
  const button=$('[data-a=smartSend]')
  button.textContent=job.cid?uiText('Parar','Stop'):uiText('Enviar','Send')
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
      $('#err').textContent=e.turn.meta.error||uiText('Resposta interrompida.','Reply stopped.')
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
    return confirmAction(enabled?uiText('Desativar e esquecer a sessão?','Turn off and forget session?'):uiText('Retomar a sessão ao abrir?','Resume session at startup?'),
      enabled?uiText('Os rascunhos guardados e a posição de leitura serão removidos. O texto atual continua na janela.','Saved drafts and reading position will be removed. The current text stays in the window.'):
       uiText('O Orchard guarda localmente os rascunhos da conversa e da área de trabalho de cada projeto, a conversa e a posição de leitura. ','Orchard saves chat and workspace drafts per project, your chat and reading position locally. ')+
       (state.vault?.encrypted?uiText('Ficam protegidos pelo cofre.','Protected by the vault.'):uiText('O cofre está desligado. O texto ficará guardado sem encriptação adicional.','The vault is off. Text will be saved without additional encryption.')),
      enabled?uiText('Desativar e esquecer','Disable and forget'):uiText('Ativar','Enable'),async()=>{
        clearTimeout(smartTimer)
        if(enabled){
          await rpc('smartForget')
          state.prefs.saveDrafts=false
          workspaceForget()
          smartLast=''
        }else{
          await prefs({saveDrafts:true})
          await Promise.all([smartFlush(),workspaceFlushAll()])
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
    return showToast(starred?uiText('Resposta guardada nos favoritos.','Reply added to favorites.'):uiText('Resposta removida dos favoritos.','Reply removed from favorites.'))
  }
  if(a==='smartPrompts'||a==='smartStars')return smartItems(a.slice(5))
  if(a==='smartJump')return libraryJump(el.dataset.chat,id)
  if(a==='smartCreate')return smartPromptForm()
  if(a==='smartDeletePrompt')return confirmAction(uiText('Eliminar instrução?','Delete prompt?'),uiText('A instrução será removida deste projeto.','The prompt will be removed from this project.'),uiText('Eliminar','Delete'),async()=>{
    await rpc('smartRemovePrompt',{pid,promptId:id})
    await smartItems('Prompts')
  },true)
  if(a==='smartUpdate'||a==='smartUse'){
    const row=(await rpc('smartList',{pid,cid})).prompts.find(p=>p.id===id)
    if(!state||!modal.open||!el.isConnected||!row)return
    if(a==='smartUpdate')return smartPromptForm(row)
    const body=[draft().text,row.body].filter(Boolean).join('\n\n')
    if(body.length>12000)throw Error(uiText('Não cabe no rascunho. Reduz primeiro o texto.','This will not fit in the draft. Shorten the text first.'))
    draft().entry=''
    draft().text=body
    modal.close();composer();box.focus();return
  }
  if(a==='smartSuggestion')return memoryDialog(el.querySelector('span').textContent)
}
