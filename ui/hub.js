'use strict'
let hubFile=null, hubTimer=null, hubNonce=0
const hubButton=(name,label,css='secondary',id='')=>'<button class="'+css+'" data-oaction="'+name+'" data-ref="'+esc(id)+'">'+label+'</button>'
const hubBack=()=>hubButton('home',uiText('Ferramentas','Tools'))
const hubDate=stamp=>new Date(stamp).toLocaleString(uiLocale(),{dateStyle:'short',timeStyle:'short'})
// The workspace lives in memory per project. Only opted-in edits go to the
// history database. No project folder or destination path is restored here.
const workspaces=new Map()
function workspaceDirty(f){return !!f&&f.text!==f.original}
function workspacePending(){
  return [...workspaces.values()].filter(f=>workspaceDirty(f)&&(!state?.prefs?.saveDrafts||f.stored!==f.version))
}
function workspaceStatus(f){
  const line=$('#workSaveState')
  if(!line||f!==hubFile)return
  line.textContent=!workspaceDirty(f)?'':
    !state?.prefs?.saveDrafts?uiText('Só nesta sessão · guarda antes de sair','This session only · save before quitting'):
    f.stored===f.version?uiText('Rascunho local guardado','Local draft saved'):
    f.problem||uiText('A guardar rascunho…','Saving draft…')
}
function workspaceForget(){
  for(const f of workspaces.values()){
    clearTimeout(f.timer)
    f.stored=-1
    f.problem=''
    workspaceStatus(f)
  }
}
function workspaceDrop(id){
  const f=workspaces.get(id)
  if(f)clearTimeout(f.timer)
  workspaces.delete(id)
  if(hubFile===f){
    hubFile=null
    $('#workPane')?.remove()
    document.body.classList.remove('hasWork')
  }
}
function workspaceFlush(f){
  clearTimeout(f.timer)
  if(!state?.prefs?.saveDrafts||workspaces.get(f.pid)!==f||f.stored===f.version)return
  if(f.writing===f.version)return f.write
  const version=f.writing=f.version
  const data=workspaceDirty(f)?{pid:f.pid,body:f.text,original:f.original,name:f.name,format:f.format}:{pid:f.pid,discard:true}
  f.write=rpc('smartSaveWorkspace',data).then(result=>{
    if(workspaces.get(f.pid)!==f||f.version!==version||!state?.prefs?.saveDrafts)return
    if(result.saved)f.stored=version
    else f.problem=uiText('Só nesta sessão · retira os comandos ou dados de acesso.','This session only · remove commands or credentials.')
  }).catch(()=>{
    if(workspaces.get(f.pid)===f&&f.version===version)
      f.problem=uiText('Rascunho por guardar · verifica o espaço disponível.','Draft not saved · check available space.')
  }).finally(()=>{
    if(f.writing===version){f.writing=null;f.write=null}
    if(workspaces.get(f.pid)===f)workspaceStatus(f)
  })
  return f.write
}
async function workspaceFlushAll(){
  await Promise.all([...workspaces.values()].map(workspaceFlush))
  return workspacePending().length===0
}
function workspaceEdited(f,immediate=false){
  clearTimeout(f.timer)
  f.version++
  f.problem=''
  workspaceStatus(f)
  if(state?.prefs?.saveDrafts){
    if(immediate)return workspaceFlush(f)
    f.timer=setTimeout(()=>workspaceFlush(f),400)
  }
}
window.addEventListener('pagehide',workspaceFlushAll)
document.addEventListener('visibilitychange',()=>{if(document.hidden)workspaceFlushAll()})

function hubReset(){
  ++hubNonce
  clearTimeout(hubTimer)
  workspaceForget()
  workspaces.clear()
  hubFile=null
  $('#hubBadge').hidden=true
  $('#workPane')?.remove()
  document.body.classList.remove('hasWork')
}
function hubEvent(e){
  if(e.event==='phoneExpired'||e.event==='flowNotice'||e.event==='extensionError'){
    if(state){
      $('#hubBadge').hidden=false
      if(!modal.open)showToast(e.message||uiText('Terminou a ligação ao telemóvel.','Phone disconnected.'))
    }
    return true
  }
  if(e.event==='remoteDecision'&&busy?.cid===e.cid){
    busy.proposal=null
    if(modal.open&&modal.dataset.kind==='review')modal.close()
    return true
  }
  return false
}
function hubDialog(title,html,wide=true){
  ++hubNonce;clearTimeout(hubTimer)
  dialog(title,'<div class="hub">'+html+'</div>','hub',wide)
}
function orchardCenter(){
  $('#hubBadge').hidden=true
  const items=[
    ['work','pen',uiText('Área de trabalho','Workspace'),uiText('Editar, pré-visualizar e exportar','Edit, preview and export')],
    ['smart','brain',uiText('Conversas e equipa','Chats and teams'),uiText('Prompts, memória e subagentes','Prompts, memories and subagents')],
    ['flows','clock',uiText('Regras do projeto','Project rules'),uiText('Pastas, faturas e pesquisas','Folders, invoices and searches')],
    ['activity','retry',uiText('Atividade e permissões','Activity and permissions'),uiText('Ver acessos e desfazer ações','Review access and undo actions')],
    ['access','mic',uiText('Voz e atalhos','Voice and shortcuts'),uiText('Ditar, transcrever e ligar aplicações','Dictate, transcribe and connect apps')],
    ['guardian','safety','Guardian',uiText('Alterações neste computador','Changes on this computer')],
    ['phone','globe','Orchard Remote',uiText('Ligar um telemóvel ao projeto','Connect a phone to this project')],
    ['care','lock',uiText('Manutenção','Maintenance'),uiText('Cópias, atualizações e diagnóstico','Backups, updates and diagnostics')]]
  hubDialog(uiText('Ferramentas','Tools'),'<div class="hubGrid">'+items.map(([a,i,t,s])=>hubButton(a,icon(i,21)+'<span>'+t+'<small>'+s+'</small></span>','hubCard')).join('')+
    '</div><div class="hubRow"><small>'+icon('folder',14)+' '+esc(project().name)+'</small>'+hubButton('search',uiText('Pesquisar nos anexos','Search attachments'),'hubLink')+'</div>')
}
async function hubActivity(){
  const mine=pid, nonce=hubNonce
  const [events,link,guard,flows,routines]=await Promise.all([rpc('hubList',{pid}),rpc('remoteStatus'),rpc('guardianState'),rpc('flowList',{pid}),rpc('routineList')])
  if(!state||mine!==pid||nonce!==hubNonce)return
  const perm=(id,text,note)=>hubButton(id,'<span>'+text+'<small>'+esc(note)+'</small></span>'+icon('arrow',15),'hubCard')
  hubDialog(uiText('Atividade e permissões','Activity and permissions'),'<p>'+esc(project().name)+` ${uiText('· Os pedidos de terminal e Internet têm autorização de utilização única.','· Terminal and web requests need one-time approval.')}</p><div class="hubGrid">`+
    perm('agents',uiText('Automatizações','Automations'),routines.items.filter(x=>x.pid===pid&&x.enabled).length+uiText(' ativas neste projeto',' active in this project'))+
    perm('flows',uiText('Regras do projeto','Project rules'),flows.filter(x=>x.enabled).length+uiText(' ativas neste projeto',' active in this project'))+
    perm('phone','Remote',link.running?uiText('Ligação aberta · rever acessos','Connected · review access'):uiText('Desligado','Disconnected'))+
    perm('guardian','Guardian',guard.enabled?uiText('Observação ativa','Monitoring active'):uiText('Desligado','Disconnected'))+
    perm('care',uiText('Manutenção','Maintenance'),uiText('Ver cópias e atualizações','View backups and updates'))+perm('access',uiText('Voz e atalhos','Voice and shortcuts'),uiText('Rever integrações desta sessão','Review integrations for this session'))+
    `</div><div class="hubRow"><strong>${uiText('Histórico do projeto','Project history')}</strong>`+hubButton('clear',uiText('Limpar','Clean up'),'hubLink')+'</div>'+
    `<small>${uiText('Até 200 ações recentes no computador. Podes desfazer até 20 operações de ficheiros compatíveis. Os comandos e o envio para o Lixo não têm reversão automática.','Up to 200 recent actions on this computer. You can undo up to 20 supported file operations. Commands and moves to Trash cannot be undone automatically.')}</small>`+
    (events.map(i=>'<div class="hubRow"><div><strong>'+esc(i.label)+'</strong><small>'+esc(i.detail)+'</small><small>'+hubDate(i.created)+' · '+esc(i.state)+'</small></div>'+(i.reversible?hubButton('undo',uiText('Desfazer','Undo'),'secondary',i.id):'')+'</div>').join('')||`<p>${uiText('Ainda não há operações registadas.','No recorded actions yet.')}</p>`)+
    '<div class="bar">'+hubBack()+'</div>')
}
function hubSearch(){
  hubDialog(uiText('Pesquisar nos anexos','Search attachments'),`<p>${uiText('Texto dos ficheiros anexados às conversas de','Text from files attached to chats in')} `+esc(project().name)+`.</p><input autofocus id="hubSearch" maxlength="120" placeholder="${uiText('Termos ou nome do ficheiro','Search terms or file name')}"><div class="bar">`+hubBack()+hubButton('doSearch',uiText('Pesquisar','Search'),'primary')+'</div><div id="hubHits"></div>')
  $('#hubSearch').onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();e.stopPropagation();perform(hubFind)}}
}
async function hubFind(){
  const el=$('#hubHits')
  const rows=await rpc('hubSearch',{pid,term:$('#hubSearch').value.trim()})
  el.innerHTML=rows.map(r=>hubButton('jump','<span>'+esc(r.name)+' · '+esc(r.title)+'<small>'+esc(r.text)+'</small></span>','hubCard',JSON.stringify([r.cid,r.mid]))).join('')||`<p>${uiText('Sem resultados.','No results.')}</p>`
}
function hubReview(r,kind){
  const button=kind==='flow'?uiText('Autorizar e ativar','Allow and enable'):kind==='undo'?uiText('Confirmar reposição','Confirm restore'):uiText('Guardar','Save')
  const scope=pid
  hubDialog(r.title,'<pre class="review">'+esc(r.detail)+'</pre><div class="bar">'+hubButton('cancelGrant',uiText('Cancelar','Cancel'))+hubButton('grant',button,'primary')+'</div>')
  const grant=$('[data-oaction=grant]')
  grant.onclick=async e=>{
    if(!e.isTrusted&&!window.webkit.messageHandlers.test)return
    e.stopPropagation()
    if(grant.disabled||!state||pid!==scope)return
    grant.disabled=true
    await perform(async()=>{
      const result=await rpc('hubApply',{pid,confirmed:true,token:r.token})
      if(!state||pid!==scope)return
      if(result.choose){
        const outcome=await rpc('saveDocumentAs',{name:result.name,bytes:result.bytes})
        if(!outcome?.saved){modal.close();showToast(uiText('Exportação cancelada.','Export cancelled.'));return}
        result.message=uiText('Documento exportado.','Document exported.')
      }
      if(kind==='flow')await hubFlows()
      else if(kind==='undo')await hubActivity()
      else{
        hubFile.original=hubFile.text
        await workspaceEdited(hubFile,true)
        modal.close();showToast(result.message)
      }
    })
  }
}
function hubFlowsForm(){
  hubDialog(uiText('Nova regra do projeto','New project rule'),'<small>'+esc(project().name)+' · '+esc(project().folder||uiText('Associa uma pasta ao projeto antes de autorizar.','Link a folder to this project before granting permission.'))+'</small>'+
    `<label for="flowKind">${uiText('Origem e tarefa','Source and task')}</label><select id="flowKind"><option value="folder">${uiText('Resumir documentos de uma pasta','Summarize documents in a folder')}</option><option value="invoices">${uiText('Extrair valores de faturas','Extract invoice amounts')}</option><option value="news">${uiText('Pesquisar na Internet e comparar resultados','Search the web and compare results')}</option><option value="site">${uiText('Ler texto de uma página HTTPS','Read text from an HTTPS page')}</option><option value="duplicates">${uiText('Procurar documentos duplicados','Find duplicate documents')}</option></select>`+
    `<label for="flowInput" id="flowLabel">${uiText('Pasta relativa ao projeto','Folder relative to project')}</label><input id="flowInput" maxlength="400" value=".">`+
    `<label for="flowCondition">${uiText('Condição opcional','Optional condition')}</label><input id="flowCondition" maxlength="100" placeholder="${uiText('Só se contiver esta expressão','Only if it contains this phrase')}">`+
    `<div class="line"><div class="fill"><label for="flowSchedule">${uiText('Quando','When')}</label><select id="flowSchedule"><option value="once">${uiText('Uma vez, agora','Once, now')}</option><option value="interval">${uiText('Por intervalo','At intervals')}</option><option value="daily">${uiText('Diariamente','Daily')}</option><option value="weekly">${uiText('Semanalmente','Weekly')}</option></select></div><div class="fill"><label for="flowFormat">${uiText('Resultado','Result')}</label><select id="flowFormat"><option value="notice">${uiText('Aviso no Orchard','Notification in Orchard')}</option><option value="pdf">${uiText('Aviso e PDF','Notification and PDF')}</option><option value="xlsx">${uiText('Aviso e Excel','Notification and Excel')}</option><option value="md">${uiText('Aviso e Markdown','Notification and Markdown')}</option></select></div></div>`+
    `<div id="flowInterval" hidden><label for="flowMinutes">${uiText('Agora e depois de quantos minutos?','Run now and repeat every how many minutes?')}</label><input type="number" id="flowMinutes" min="15" max="10080" value="60"></div>`+
    `<div id="flowAt" hidden><label for="flowTime">${uiText('Primeira execução · hora local','First run · local time')}</label><input type="datetime-local" id="flowTime"></div>`+
    `<label class="hubCheck" id="flowCopy" hidden><input type="checkbox" id="flowOrganize">${uiText('Copiar para pastas por ano e mês, mantendo os originais','Copy to folders by year and month, keeping the originals')}</label>`+
    `<label class="hubCheck"><input id="flowNew" type="checkbox" checked>${uiText('Só novidades após a primeira verificação','Only new items after the first check')}</label><small id="flowHint"></small>`+
    '<div class="bar">'+hubButton('flows',uiText('Voltar','Back'))+hubButton('checkFlow',uiText('Rever autorização','Review permissions'),'primary')+'</div>')
  const update=()=>{
    const kind=$('#flowKind').value
    $('#flowLabel').textContent=kind==='news'?uiText('Termos públicos de pesquisa','Public search terms'):kind==='site'?uiText('URL HTTPS público','Public HTTPS URL'):uiText('Pasta relativa ao projeto','Folder relative to project')
    $('#flowInput').value=['site','news'].includes(kind)?'':'.'
    $('#flowInput').placeholder=kind==='news'?uiText('Ex. inteligência artificial em Portugal','e.g. artificial intelligence in Portugal'):kind==='site'?uiText('https://exemplo.pt','https://example.org'):uiText('Ex. Faturas','e.g. Invoices')
    $('#flowCopy').hidden=kind!=='invoices'
    $('#flowFormat').value=kind==='invoices'?'xlsx':'notice'
    $('#flowHint').textContent=({news:uiText('Compara os excertos com a pesquisa anterior. A frequência aplica-se aos pedidos de rede.','Compare snippets with the previous search. The frequency applies to network requests.'),site:uiText('Página pública sem sessão nem execução de scripts.','Public page without sign-in or running scripts.'),invoices:uiText('Confirma os valores extraídos. PDFs digitalizados sem texto ficam assinalados.','Verify extracted amounts. Scanned PDFs without text are flagged.'),duplicates:uiText('Compara o conteúdo dos ficheiros. Nenhum original é apagado.','Compare file contents. All originals stay intact.'),folder:uiText('Extrai passagens relevantes de até 50 documentos na pasta. Sem subpastas.','Extract relevant passages from up to 50 documents in the folder. Subfolders are excluded.')})[kind]
  }
  update()
  $('#flowKind').onchange=update
  $('#flowSchedule').onchange=e=>{
    $('#flowAt').hidden=!['weekly','daily'].includes(e.target.value)
    $('#flowInterval').hidden=e.target.value!=='interval'
  }
  const tomorrow=new Date();tomorrow.setDate(tomorrow.getDate()+1);tomorrow.setHours(9,0,0,0)
  $('#flowTime').value=new Date(tomorrow-tomorrow.getTimezoneOffset()*60000).toISOString().slice(0,16)
}
async function hubFlows(){
  const nonce=hubNonce, list=await rpc('flowList',{pid})
  if(!state||nonce!==hubNonce)return
  hubDialog(uiText('Regras do projeto','Project rules'),'<div class="hubRow"><small>'+esc(project().name)+` ${uiText('· Regras deste projeto','· Rules in this project')}</small>`+hubButton('newFlow',uiText('Nova regra','New rule'),'primary')+'</div>'+
    `<p>${uiText('Os relatórios e avisos aparecem aqui. As regras usam o segundo plano autorizado em Automatizações. O computador tem de estar acordado e o cofre desbloqueado.','Reports and notifications appear here. Rules use the background permission granted in Automations. The computer must be awake and the vault unlocked.')}</p>`+
    (list.map(r=>'<details class="hubRule"><summary>'+esc(r.label)+(r.history.some(h=>h.unread)?uiText(' · Por ler',' · Unread'):'')+
      '<small>'+esc(r.source)+' · '+(r.running?uiText('Em execução','Running'):r.enabled?uiText('Próxima · ','Next · ')+hubDate(r.due):uiText('Inativa','Inactive'))+'</small></summary>'+
      '<small>'+esc(r.format==='notice'?uiText('Aviso no Orchard','Notification in Orchard'):r.format.toUpperCase())+(r.condition?uiText(' · Contém «',' · Contains «')+esc(r.condition)+'»':'')+(r.organize?uiText(' · Cópias mensais',' · Monthly copies'):'')+'</small>'+
      '<div class="bar">'+(r.enabled?hubButton('runFlow',uiText('Executar agora','Run now'),'secondary',r.rid):'')+(r.enabled||r.running?hubButton('pauseFlow',uiText('Parar','Stop'),'secondary',r.rid):'')+hubButton('removeFlow',uiText('Revogar e apagar','Revoke and delete'),'danger',r.rid)+'</div>'+
      (r.history.length?hubButton('readFlow',uiText('Marcar como lido','Mark as read'),'hubLink',r.rid):'')+
      r.history.map(h=>'<details><summary>'+hubDate(h.created)+(h.unread?uiText(' · Por ler',' · Unread'):'')+'</summary><pre class="review">'+esc(h.report)+'</pre></details>').join('')+'</details>').join('')||
      '<div class="hubEmpty">'+icon('clock',26)+`<b>${uiText('Ainda não há regras','No rules yet')}</b><small>${uiText('Experimenta resumir uma pasta ou receber uma tabela de faturas.','Try summarizing a folder or receiving a table of invoices.')}</small></div>`)+
    '<div class="bar">'+hubBack()+hubButton('flows',uiText('Atualizar','Refresh'))+'</div>')
}
async function hubPhone(){
  const nonce=hubNonce, status=await rpc('remoteStatus')
  if(!state||nonce!==hubNonce)return
  if(status.running){
    hubDialog('Orchard Remote','<p>'+esc(project(status.pid)?.name)+' · '+Math.ceil(status.remaining/60)+` ${uiText('min restantes','min left')}</p>`+
      `<small>${uiText('Abre no telemóvel','Open on your phone')}</small><pre class="review">`+esc(status.address)+'</pre>'+
      (!status.paired?`<small>${uiText('Código de utilização única · expira em 5 minutos','One-time code · expires in 5 minutes')}</small><div class="hubCode">`+esc(status.code.match(/.{4}/g).join(' '))+'</div>':`<p>${uiText('Dispositivo emparelhado','Device paired')}</p>`)+
      `<p>${uiText('Confirma o certificado HTTPS antes de introduzir o código. Se não conseguires verificar a impressão digital de um certificado local, termina a sessão e usa uma ligação com certificado de confiança.','Verify the HTTPS certificate before entering your code. If you cannot verify a local certificate fingerprint, end the session and use a connection with a trusted certificate.')}</p><small>SHA-256</small><pre class="review">`+esc(status.fingerprint)+'</pre>'+
      '<small>'+status.caps.map(k=>({chat:uiText('Conversa','Chat'),books:uiText('Documentos ativos','Active documents'),agents:uiText('Automatizações','Automations'),approve:uiText('Aprovações','Approvals')})[k]).join(' · ')+'</small>'+
      '<div class="bar">'+hubBack()+hubButton('endPhone',uiText('Terminar ligação','Disconnect'),'danger')+'</div>')
    const opened=hubNonce
    const refresh=async()=>{
      if(!state||opened!==hubNonce||!modal.open)return
      const next=await rpc('remoteStatus')
      if(!state||opened!==hubNonce||!modal.open)return
      if(!next.running||status.paired!==next.paired||Math.ceil(status.remaining/60)!==Math.ceil(next.remaining/60))return hubPhone()
      hubTimer=setTimeout(()=>perform(refresh),3500)
    }
    hubTimer=setTimeout(()=>perform(refresh),3500)
    return
  }
  const support=await rpc('remoteInfo')
  if(!state||nonce!==hubNonce)return
  hubDialog('Orchard Remote',`<p>${uiText('Partilha apenas o projeto','Share only the project')} <b>`+esc(project().name)+`</b> ${uiText('com um telemóvel. A sessão termina ao bloquear o cofre, sair ou após oito horas.','with one phone. The session ends when you lock the vault, quit or reach eight hours.')}</p>`+
    `<label for="phoneMode">${uiText('Ligação HTTPS privada','Private HTTPS connection')}</label><select id="phoneMode">`+(support.tailscale?`<option value="tailscale">${uiText('Tailscale · rede privada','Tailscale · private network')}</option>`:'')+`<option value="local">${uiText('Rede privada · certificado temporário','Private network · temporary certificate')}</option><option value="certificate">${uiText('Certificado próprio','Custom certificate')}</option></select>`+
    `<div id="phoneAddr"><label for="phoneIP">${uiText('Endereço IPv4 deste computador','IPv4 address of this computer')}</label><input id="phoneIP" list="addresses" value="`+esc(support.addresses[0]||'')+'"><datalist id="addresses">'+support.addresses.map(ip=>'<option value="'+esc(ip)+'">').join('')+'</datalist></div><small id="phoneHint"></small>'+
    [['chat',uiText('Conversar · a nova conversa fica no projeto','Chat · the new chat stays in this project')],['books',uiText('Ler os documentos ativos da biblioteca','Read active library documents')],['agents',uiText('Consultar avisos, marcar como lido e pausar automatizações','View notifications, mark them as read and pause automations')],['approve',uiText('Rever e aprovar pesquisas, gravações e organização de ficheiros neste projeto','Review and approve web searches, file writes and file management in this project')]].map(([key,title])=>'<label class="hubCheck"><input type="checkbox" name="remoteCap" value="'+key+'" '+(key==='chat'?'checked':'')+'>'+title+'</label>').join('')+
    `<small>${uiText('Abre a porta 8443 apenas na interface escolhida. Mantém a aplicação aberta. Sem terminal, instalações ou acesso a outras conversas.','Opens port 8443 on the selected interface only. Keep the app open. No terminal, installations or access to other chats.')}</small>`+
    '<div class="bar">'+hubBack()+hubButton('startPhone',uiText('Autorizar e ligar','Allow and connect'),'primary')+'</div>')
  function hint(){
    const mode=$('#phoneMode').value
    $('#phoneAddr').hidden=mode==='tailscale'
    $('#phoneHint').textContent=mode==='tailscale'?uiText('Pede um certificado ao Tailscale. O nome DNS do computador ficará no registo público dos certificados.','Request a certificate from Tailscale. The computer’s DNS name will appear in the public certificate log.'):mode==='local'?uiText('Usa a mesma rede privada ou VPN. Confirma a impressão digital no telemóvel. Para ligação com certificado de confiança, usa Tailscale com HTTPS ou certificado próprio.','Use the same private network or VPN. Check the fingerprint on your phone. For a trusted certificate, use Tailscale with HTTPS or a custom certificate.'):uiText('Coloca cert.pem e key.pem em ','Place cert.pem and key.pem in ')+support.folder+uiText('. Usa um certificado válido para o IP escolhido.','. Use a certificate valid for the selected IP.')
  }
  $('#phoneMode').onchange=hint;hint()
}
const hubFormats={docx:'Word',xlsx:'Excel',pptx:'PowerPoint',pdf:'PDF',md:'Markdown',html:'HTML',svg:'SVG',mmd:'Mermaid',csv:'CSV',txt:uiText('Texto','Text')}
async function hubOpenEditor(text){
  if(programmer)throw Error(uiText('Muda para Conversa para trabalhar na pasta original.','Switch to Chat to work in the original folder.'))
  const scope=pid, nonce=hubNonce
  if(!workspaces.has(scope)&&state.prefs.saveDrafts){
    const row=await rpc('smartWorkspace',{pid:scope})
    if(!state||scope!==pid||nonce!==hubNonce||programmer)return
    if(row&&!workspaces.has(scope)&&state.prefs.saveDrafts&&Object.hasOwn(hubFormats,row.format)){
      workspaces.set(scope,{pid:scope,text:row.body,original:row.original,name:row.name,format:row.format,version:0,stored:0})
    }
  }
  const previous=workspaces.get(scope)
  if(typeof text==='string'&&workspaceDirty(previous)){
    return confirmAction(uiText('Substituir o rascunho?','Replace draft?'),
      uiText('O texto por guardar na área de trabalho deste projeto será substituído pela resposta.','The reply will replace the unsaved workspace draft in this project.'),
      uiText('Substituir','Replace'),async()=>{
        if(!state||scope!==pid||workspaces.get(scope)!==previous)return
        workspaceDrop(scope)
        hubEditor(text)
        await workspaceEdited(hubFile,true)
      },true)
  }
  hubEditor(text)
}
function hubEditor(text){
  if(modal.open)modal.close()
  if(!workspaces.has(pid)||typeof text==='string'){
    workspaceDrop(pid)
    const original=text??''
    workspaces.set(pid,{pid,text:original,original,format:'docx',name:uiText('Documento','Document'),version:0,stored:0})
  }
  const f=hubFile=workspaces.get(pid)
  $('#workPane')?.remove()
  const pane=document.createElement('section')
  pane.id='workPane'
  pane.setAttribute('aria-label',uiText('Área de trabalho','Workspace'))
  pane.innerHTML='<div class="hubRow"><strong>'+icon('pen',16)+` ${uiText('Área de trabalho','Workspace')}</strong>`+hubButton('closeWork',icon('x'),'icon')+'</div>'+
    '<small class="ell">'+esc(project().name)+' · '+esc(project().folder||uiText('Escolhe o destino ao guardar','Choose a destination when saving'))+'</small>'+
    `<div class="workFile"><input id="workName" aria-label="${uiText('Nome do ficheiro','File name')}" maxlength="125" value="`+esc(f.name)+'">'+
    `<select aria-label="${uiText('Formato do documento','Document format')}" id="workFormat">`+Object.entries(hubFormats).map(([v,n])=>'<option value="'+v+'">'+n+'</option>').join('')+'</select></div>'+
    '<div class="workTabs">'+hubButton('write',uiText('Editar','Edit'),'hubLink')+hubButton('preview',uiText('Pré-visualizar','Preview'),'hubLink')+hubButton('compare',uiText('Comparar','Compare'),'hubLink')+'</div>'+
    `<textarea id="workText" spellcheck="true" maxlength="120000" placeholder="${uiText('Escreve aqui ou abre a área de trabalho sob uma resposta.','Type here or open the workspace from a reply.')}"></textarea>`+
    '<div id="workPreview" hidden></div><small id="workHint"></small><small id="workSaveState" role="status"></small>'+
    '<div class="hubRow">'+hubButton('resetWork',uiText('Repor texto','Restore text'),'hubLink')+hubButton('saveWork',uiText('Guardar como…','Save as…'),'primary')+'</div>'
  document.body.append(pane);document.body.classList.add('hasWork')
  $('#workFormat').value=f.format
  $('#workText').value=f.text
  $('#workName').oninput=e=>{f.name=e.target.value;workspaceEdited(f)}
  $('#workText').oninput=e=>{f.text=e.target.value;workspaceEdited(f)}
  const change=()=>{
    const next=$('#workFormat').value
    if(f.format!==next){f.format=next;workspaceEdited(f)}
    $('#workHint').textContent=({xlsx:uiText('Uma linha por registo. Separa colunas com ; ou tabulações.','One record per line. Separate columns with semicolons or tabs.'),csv:uiText('Uma linha por registo. Separa colunas com ; ou tabulações.','One record per line. Separate columns with semicolons or tabs.'),
       pptx:uiText('Separa os diapositivos com --- numa linha ou começa cada um com # Título.','Separate slides with --- on its own line or start each with # Title.'),html:uiText('Pré-visualização estática sem scripts, estilos ou pedidos externos.','Static preview with no scripts, styles or external requests.'),svg:uiText('Pré-visualização estática de formas simples. Sem ligações ou scripts.','Static preview of simple shapes. No links or scripts.'),mmd:uiText('Fluxogramas simples, uma ligação por linha. Ex. A[Receber] --> B[Rever]','Simple flowcharts, one connection per line. Example A[Receive] --> B[Review]'),pdf:uiText('Texto ocidental, até 100 páginas.','Latin text, up to 100 pages.')})[f.format]||uiText('Texto editável. Guarda uma cópia para criar o ficheiro.','Editable text. Save a copy to create the file.')
    hubPreview('write')
  }
  $('#workFormat').onchange=change
  change()
  workspaceStatus(f)
  $('#workText').focus()
}
function hubStatic(text,svg){
  // O fragmento permanece inerte. Reconstruir apenas elementos e atributos permitidos.
  const allowed=new Set((svg?'svg g line circle rect path polygon polyline ellipse text tspan':'h1 h2 h3 h4 h5 p b i em strong u ol ul li blockquote table tbody thead tr th td code pre span hr br div section article header footer').split(' '))
  const temp=document.createElement('template')
  temp.innerHTML=text
  let count=0
  function clean(parent,depth=0){
    if(depth>32||count>2500)throw Error(uiText('Pré-visualização demasiado complexa.','Preview is too complex.'))
    const content=document.createDocumentFragment()
    for(const node of parent.childNodes){
      ++count
      if(node.nodeType===3){content.append(document.createTextNode(node.data));continue}
      const tag=node.localName
      if(!allowed.has(tag))continue
      const child=svg?document.createElementNS('http://www.w3.org/2000/svg',tag):document.createElement(tag)
      if(svg)for(const {name,value} of node.attributes){
        if(/^(d|x|y|rx|ry|x1|y1|x2|y2|cx|cy|r|viewBox|width|height|points|font-size|text-anchor|stroke|stroke-width|fill)$/.test(name)&&/^[\w#.,%+ -]+$/.test(value))child.setAttribute(name,value)
      }
      child.append(clean(node,depth+1));content.append(child)
    }
    return content
  }
  return clean(temp.content)
}
function hubDiagram(text){
  const entries=text.split('\n').map(l=>l.trim()).filter(l=>l&&!/^(flowchart|graph)\b/.test(l))
  if(!entries.length||entries.length>48)throw Error(uiText('Indica até 48 ligações, uma por linha.','Enter up to 48 connections, one per line.'))
  const names=new Map()
  const lines=entries.map(value=>{
    const m=value.match(/^([\w-]+)(?:\[([^\]]+)\])?\s*-->\s*([\w-]+)(?:\[([^\]]+)\])?\s*;?$/)
    if(!m)throw Error(uiText('Usa uma ligação por linha, por exemplo A[Pedido] --> B[Revisão].','Use one connection per line, such as A[Request] --> B[Review].'))
    if(m[2])names.set(m[1],m[2])
    if(m[4])names.set(m[3],m[4])
    return [m[1],m[3]]
  })
  return lines.map(([a,b])=>'<div class="workEdge"><span>'+esc(names.get(a)||a)+'</span>'+icon('arrow')+'<span>'+esc(names.get(b)||b)+'</span></div>').join('')
}
function hubPreview(mode){
  const f=hubFile, display=$('#workPreview'), field=$('#workText')
  field.hidden=mode!=='write';display.hidden=!field.hidden
  for(const b of $$('.workTabs button'))b.setAttribute('aria-pressed',String(b.dataset.oaction===mode))
  if(mode==='write')return
  const txt=f.text
  display.replaceChildren()
  if(mode==='compare'){
    const before=f.original.split('\n'),after=txt.split('\n'),output=[]
    for(let i=0;i<Math.max(before.length,after.length);i++){
      if(before[i]===after[i])output.push(' '+before[i])
      else{if(before[i]!==undefined)output.push('- '+before[i]);if(after[i]!==undefined)output.push('+ '+after[i])}
    }
    display.innerHTML='<pre class="review">'+diffLines(output.join('\n'))+'</pre>'
  }else if(['svg','html'].includes(f.format))display.append(hubStatic(txt,f.format==='svg'))
  else if(f.format==='mmd')display.innerHTML=hubDiagram(txt)
  else if(['csv','xlsx'].includes(f.format)){
    const lines=txt.split('\n').slice(0,200),delimiter=['\t',';','|',','].find(d=>lines[0].includes(d))||';'
    display.innerHTML=`<small>${uiText('Amostra · primeiras 200 linhas','Sample · first 200 lines')}</small><table>`+lines.map(l=>'<tr>'+l.split(delimiter).slice(0,128).map(v=>'<td>'+esc(v)+'</td>').join('')+'</tr>').join('')+'</table>'
  }else if(f.format==='pptx')display.innerHTML=txt.split(/^\s*---\s*$|(?=^#{1,2} )/m).filter(x=>x.trim()).map(s=>'<section class="workSlide">'+md.render(s)+'</section>').join('')
  else if(f.format==='txt')display.innerHTML='<pre>'+esc(txt)+'</pre>'
  else display.innerHTML=md.render(txt)
}
async function hubAction(key,id){
  switch(key){
    case 'home':return orchardCenter()
    case 'agents':return openRoutines()
    case 'care':return continuityPanel()
    case 'access':return accessPanel()
    case 'smart':return smartPanel()
    case 'guardian':return guardianPanel()
    case 'phone':return hubPhone()
    case 'startPhone':{
      const data={pid,mode:$('#phoneMode').value,address:$('#phoneIP').value.trim(),caps:$$('input[name=remoteCap]:checked').map(i=>i.value),confirmed:true}
      $('#err').textContent=uiText('A preparar a ligação privada…','Preparing private connection…')
      await rpc('remoteStart',data)
      if(state)return hubPhone()
      return
    }
    case 'endPhone':await rpc('remoteStop');return hubPhone()
    case 'flows':return hubFlows()
    case 'newFlow':return hubFlowsForm()
    case 'checkFlow':{
      const request={pid,kind:$('#flowKind').value,path:$('#flowInput').value.trim(),query:$('#flowInput').value.trim(),
        condition:$('#flowCondition').value.trim(),onlyNew:$('#flowNew').checked,format:$('#flowFormat').value,
        schedule:$('#flowSchedule').value,organize:$('#flowOrganize').checked,at:new Date($('#flowTime').value).getTime(),minutes:Number($('#flowMinutes').value)}
      return hubReview(await rpc('flowReview',request),'flow')
    }
    case 'runFlow':case 'pauseFlow':case 'removeFlow':case 'readFlow':{
      const action=({runFlow:'flowRun',pauseFlow:'flowPause',removeFlow:'flowRemove',readFlow:'flowRead'})[key]
      const performAction=async()=>{await rpc(action,{pid,rid:id,confirmed:true});return hubFlows()}
      if(key==='removeFlow')return confirmAction(uiText('Apagar regra e histórico?','Delete rule and history?'),uiText('Os ficheiros criados ficam na pasta. As ações pendentes serão canceladas.','Created files stay in the folder. Pending actions will be cancelled.'),uiText('Apagar','Delete'),performAction,true)
      if(key==='pauseFlow')return confirmAction(uiText('Parar esta regra?','Stop this rule?'),uiText('Para voltar a executar, cria uma nova autorização.','To run again, grant permission again.'),uiText('Parar','Stop'),performAction)
      return performAction()
    }
    case 'activity':return hubActivity()
    case 'undo':return hubReview(await rpc('hubReview',{kind:'undo',pid,event:Number(id)}),'undo')
    case 'clear':return confirmAction(uiText('Limpar histórico de operações?','Clear action history?'),uiText('Perdes a opção de desfazer estas ações. Os ficheiros e as conversas ficam intactos.','You will lose the option to undo these actions. Files and chats will stay intact.'),uiText('Limpar','Clean up'),async()=>{await rpc('hubClear',{pid,confirmed:true});return hubActivity()},true)
    case 'search':return hubSearch()
    case 'doSearch':return hubFind()
    case 'jump':{
      const [chatId,mid]=JSON.parse(id)
      modal.close()
      await openChat(chatId,pid)
      document.querySelector('[data-turn="'+CSS.escape(mid)+'"]')?.scrollIntoView({block:'center'})
      return
    }
    case 'work':return hubOpenEditor()
    case 'closeWork':workspaceFlush(hubFile);$('#workPane')?.remove();document.body.classList.remove('hasWork');return
    case 'write':case 'compare':case 'preview':return hubPreview(key)
    case 'resetWork':
      if(hubFile.text===hubFile.original)return
      return confirmAction(uiText('Repor o texto inicial?','Restore the original text?'),uiText('As alterações do editor serão descartadas.','Changes in the editor will be discarded.'),uiText('Repor','Restore'),()=>{
        hubFile.text=hubFile.original;$('#workText').value=hubFile.original;workspaceEdited(hubFile,true);hubPreview('write');modal.close()
      })
    case 'saveWork':{
      if(programmer||hubFile.pid!==pid)throw Error(uiText('Volta ao projeto original em modo Conversa para guardar.','Return to the original project in Chat mode to save.'))
      const {format,text}=hubFile, filename=hubFile.name.trim()
      if(!filename)throw Error(uiText('Indica um nome para o documento.','Enter a document name.'))
      const name=filename.toLowerCase().endsWith('.'+format)?filename:filename+'.'+format
      return hubReview(await rpc('hubReview',{kind:'export',format,pid,name,text,choose:!project().folder}),'export')
    }
    case 'cancelGrant':modal.close();await rpc('hubDiscard',{pid});return
  }
}
document.addEventListener('click',e=>{
  const el=e.target.closest('button[data-oaction]')
  if(!el||el.disabled||(!e.isTrusted&&!window.webkit.messageHandlers.test))return
  el.disabled=true
  perform(async()=>{try{await hubAction(el.dataset.oaction,el.dataset.ref)}finally{el.disabled=false}})
})
