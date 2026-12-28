'use strict'
let hubFile=null, hubTimer=null, hubNonce=0
const hubButton=(name,label,css='secondary',id='')=>'<button class="'+css+'" data-oaction="'+name+'" data-ref="'+esc(id)+'">'+label+'</button>'
const hubBack=()=>hubButton('home','Ferramentas')
const hubDate=stamp=>new Date(stamp).toLocaleString('pt-PT',{dateStyle:'short',timeStyle:'short'})
function hubReset(){
  ++hubNonce
  clearTimeout(hubTimer)
  hubFile=null
  $('#hubBadge').hidden=true
  $('#workPane')?.remove()
  document.body.classList.remove('hasWork')
}
function hubEvent(e){
  if(e.event==='phoneExpired'||e.event==='flowNotice'||e.event==='extensionError'){
    if(state){
      $('#hubBadge').hidden=false
      if(!modal.open)showToast(e.message||'Terminou a ligação ao telemóvel.')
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
    ['work','pen','Área de trabalho','Editar, pré-visualizar e exportar'],
    ['smart','brain','Conversas e equipa','Prompts, memória e subagentes'],
    ['flows','clock','Regras do projeto','Pastas, faturas e pesquisas'],
    ['activity','retry','Atividade e permissões','Ver acessos e desfazer ações'],
    ['access','mic','Voz e atalhos','Ditar, transcrever e ligar aplicações'],
    ['guardian','safety','Guardian','Alterações neste computador'],
    ['phone','globe','Orchard Remote','Ligar um telemóvel ao projeto'],
    ['care','lock','Manutenção','Cópias, atualizações e diagnóstico']]
  hubDialog('Ferramentas','<div class="hubGrid">'+items.map(([a,i,t,s])=>hubButton(a,icon(i,21)+'<span>'+t+'<small>'+s+'</small></span>','hubCard')).join('')+
    '</div><div class="hubRow"><small>'+icon('folder',14)+' '+esc(project().name)+'</small>'+hubButton('search','Pesquisar nos anexos','hubLink')+'</div>')
}
async function hubActivity(){
  const mine=pid, nonce=hubNonce
  const [events,link,guard,flows,routines]=await Promise.all([rpc('hubList',{pid}),rpc('remoteStatus'),rpc('guardianState'),rpc('flowList',{pid}),rpc('routineList')])
  if(!state||mine!==pid||nonce!==hubNonce)return
  const perm=(id,text,note)=>hubButton(id,'<span>'+text+'<small>'+esc(note)+'</small></span>'+icon('arrow',15),'hubCard')
  hubDialog('Atividade e permissões','<p>'+esc(project().name)+' · Os pedidos de terminal e Internet têm autorização de utilização única.</p><div class="hubGrid">'+
    perm('agents','Automatizações',routines.items.filter(x=>x.pid===pid&&x.enabled).length+' ativas neste projeto')+
    perm('flows','Regras do projeto',flows.filter(x=>x.enabled).length+' ativas neste projeto')+
    perm('phone','Remote',link.running?'Ligação aberta · rever acessos':'Desligado')+
    perm('guardian','Guardian',guard.enabled?'Observação ativa':'Desligado')+
    perm('care','Manutenção','Ver cópias e atualizações')+perm('access','Voz e atalhos','Rever integrações desta sessão')+
    '</div><div class="hubRow"><strong>Histórico do projeto</strong>'+hubButton('clear','Limpar','hubLink')+'</div>'+
    '<small>Até 200 ações recentes no computador. Podes desfazer até 20 operações de ficheiros compatíveis. Os comandos e o envio para o Lixo não têm reversão automática.</small>'+
    (events.map(i=>'<div class="hubRow"><div><strong>'+esc(i.label)+'</strong><small>'+esc(i.detail)+'</small><small>'+hubDate(i.created)+' · '+esc(i.state)+'</small></div>'+(i.reversible?hubButton('undo','Desfazer','secondary',i.id):'')+'</div>').join('')||'<p>Ainda não há operações registadas.</p>')+
    '<div class="bar">'+hubBack()+'</div>')
}
function hubSearch(){
  hubDialog('Pesquisar nos anexos','<p>Texto dos ficheiros anexados às conversas de '+esc(project().name)+'.</p><input autofocus id="hubSearch" maxlength="120" placeholder="Termos ou nome do ficheiro"><div class="bar">'+hubBack()+hubButton('doSearch','Pesquisar','primary')+'</div><div id="hubHits"></div>')
  $('#hubSearch').onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();e.stopPropagation();perform(hubFind)}}
}
async function hubFind(){
  const el=$('#hubHits')
  const rows=await rpc('hubSearch',{pid,term:$('#hubSearch').value.trim()})
  el.innerHTML=rows.map(r=>hubButton('jump','<span>'+esc(r.name)+' · '+esc(r.title)+'<small>'+esc(r.text)+'</small></span>','hubCard',JSON.stringify([r.cid,r.mid]))).join('')||'<p>Sem resultados.</p>'
}
function hubReview(r,kind){
  const button=kind==='flow'?'Autorizar e ativar':kind==='undo'?'Confirmar reposição':'Guardar'
  const scope=pid
  hubDialog(r.title,'<pre class="review">'+esc(r.detail)+'</pre><div class="bar">'+hubButton('cancelGrant','Cancelar')+hubButton('grant',button,'primary')+'</div>')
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
        if(!outcome?.saved){modal.close();showToast('Exportação cancelada.');return}
        result.message='Documento exportado.'
      }
      if(kind==='flow')await hubFlows()
      else if(kind==='undo')await hubActivity()
      else{
        hubFile.original=hubFile.text
        modal.close();showToast(result.message)
      }
    })
  }
}
function hubFlowsForm(){
  hubDialog('Nova regra do projeto','<small>'+esc(project().name)+' · '+esc(project().folder||'Associa uma pasta ao projeto antes de autorizar.')+'</small>'+
    '<label for="flowKind">Origem e tarefa</label><select id="flowKind"><option value="folder">Resumir documentos de uma pasta</option><option value="invoices">Extrair valores de faturas</option><option value="news">Pesquisar na Internet e comparar resultados</option><option value="site">Ler texto de uma página HTTPS</option><option value="duplicates">Procurar documentos duplicados</option></select>'+
    '<label for="flowInput" id="flowLabel">Pasta relativa ao projeto</label><input id="flowInput" maxlength="400" value=".">'+
    '<label for="flowCondition">Condição opcional</label><input id="flowCondition" maxlength="100" placeholder="Só se contiver esta expressão">'+
    '<div class="line"><div class="fill"><label for="flowSchedule">Quando</label><select id="flowSchedule"><option value="once">Uma vez, agora</option><option value="interval">Por intervalo</option><option value="daily">Diariamente</option><option value="weekly">Semanalmente</option></select></div><div class="fill"><label for="flowFormat">Resultado</label><select id="flowFormat"><option value="notice">Aviso no Orchard</option><option value="pdf">Aviso e PDF</option><option value="xlsx">Aviso e Excel</option><option value="md">Aviso e Markdown</option></select></div></div>'+
    '<div id="flowInterval" hidden><label for="flowMinutes">Agora e depois de quantos minutos?</label><input type="number" id="flowMinutes" min="15" max="10080" value="60"></div>'+
    '<div id="flowAt" hidden><label for="flowTime">Primeira execução · hora local</label><input type="datetime-local" id="flowTime"></div>'+
    '<label class="hubCheck" id="flowCopy" hidden><input type="checkbox" id="flowOrganize">Copiar para pastas por ano e mês, mantendo os originais</label>'+
    '<label class="hubCheck"><input id="flowNew" type="checkbox" checked>Só novidades após a primeira verificação</label><small id="flowHint"></small>'+
    '<div class="bar">'+hubButton('flows','Voltar')+hubButton('checkFlow','Rever autorização','primary')+'</div>')
  const update=()=>{
    const kind=$('#flowKind').value
    $('#flowLabel').textContent=kind==='news'?'Termos públicos de pesquisa':kind==='site'?'URL HTTPS público':'Pasta relativa ao projeto'
    $('#flowInput').value=['site','news'].includes(kind)?'':'.'
    $('#flowInput').placeholder=kind==='news'?'Ex. inteligência artificial em Portugal':kind==='site'?'https://exemplo.pt':'Ex. Faturas'
    $('#flowCopy').hidden=kind!=='invoices'
    $('#flowFormat').value=kind==='invoices'?'xlsx':'notice'
    $('#flowHint').textContent=({news:'Compara os excertos com a pesquisa anterior. A frequência aplica-se aos pedidos de rede.',site:'Página pública sem sessão nem execução de scripts.',invoices:'Confirma os valores extraídos. PDFs digitalizados sem texto ficam assinalados.',duplicates:'Compara o conteúdo dos ficheiros. Nenhum original é apagado.',folder:'Extrai passagens relevantes de até 50 documentos na pasta. Sem subpastas.'})[kind]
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
  hubDialog('Regras do projeto','<div class="hubRow"><small>'+esc(project().name)+' · Regras deste projeto</small>'+hubButton('newFlow','Nova regra','primary')+'</div>'+
    '<p>Os relatórios e avisos aparecem aqui. As regras usam o segundo plano autorizado em Automatizações. O computador tem de estar acordado e o cofre desbloqueado.</p>'+
    (list.map(r=>'<details class="hubRule"><summary>'+esc(r.label)+(r.history.some(h=>h.unread)?' · Por ler':'')+
      '<small>'+esc(r.source)+' · '+(r.running?'Em execução':r.enabled?'Próxima · '+hubDate(r.due):'Inativa')+'</small></summary>'+
      '<small>'+esc(r.format==='notice'?'Aviso no Orchard':r.format.toUpperCase())+(r.condition?' · Contém «'+esc(r.condition)+'»':'')+(r.organize?' · Cópias mensais':'')+'</small>'+
      '<div class="bar">'+(r.enabled?hubButton('runFlow','Executar agora','secondary',r.rid):'')+(r.enabled||r.running?hubButton('pauseFlow','Parar','secondary',r.rid):'')+hubButton('removeFlow','Revogar e apagar','danger',r.rid)+'</div>'+
      (r.history.length?hubButton('readFlow','Marcar como lido','hubLink',r.rid):'')+
      r.history.map(h=>'<details><summary>'+hubDate(h.created)+(h.unread?' · Por ler':'')+'</summary><pre class="review">'+esc(h.report)+'</pre></details>').join('')+'</details>').join('')||
      '<div class="hubEmpty">'+icon('clock',26)+'<b>Ainda não há regras</b><small>Experimenta resumir uma pasta ou receber uma tabela de faturas.</small></div>')+
    '<div class="bar">'+hubBack()+hubButton('flows','Atualizar')+'</div>')
}
async function hubPhone(){
  const nonce=hubNonce, status=await rpc('remoteStatus')
  if(!state||nonce!==hubNonce)return
  if(status.running){
    hubDialog('Orchard Remote','<p>'+esc(project(status.pid)?.name)+' · '+Math.ceil(status.remaining/60)+' min restantes</p>'+
      '<small>Abre no telemóvel</small><pre class="review">'+esc(status.address)+'</pre>'+
      (!status.paired?'<small>Código de utilização única · expira em 5 minutos</small><div class="hubCode">'+esc(status.code.match(/.{4}/g).join(' '))+'</div>':'<p>Dispositivo emparelhado</p>')+
      '<p>Confirma o certificado HTTPS antes de introduzir o código. Se não conseguires verificar a impressão digital de um certificado local, termina a sessão e usa uma ligação com certificado de confiança.</p><small>SHA-256</small><pre class="review">'+esc(status.fingerprint)+'</pre>'+
      '<small>'+status.caps.map(k=>({chat:'Conversa',books:'Documentos ativos',agents:'Automatizações',approve:'Aprovações'})[k]).join(' · ')+'</small>'+
      '<div class="bar">'+hubBack()+hubButton('endPhone','Terminar ligação','danger')+'</div>')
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
  hubDialog('Orchard Remote','<p>Partilha apenas o projeto <b>'+esc(project().name)+'</b> com um telemóvel. A sessão termina ao bloquear o cofre, sair ou após oito horas.</p>'+
    '<label for="phoneMode">Ligação HTTPS privada</label><select id="phoneMode">'+(support.tailscale?'<option value="tailscale">Tailscale · rede privada</option>':'')+'<option value="local">Rede privada · certificado temporário</option><option value="certificate">Certificado próprio</option></select>'+
    '<div id="phoneAddr"><label for="phoneIP">Endereço IPv4 deste computador</label><input id="phoneIP" list="addresses" value="'+esc(support.addresses[0]||'')+'"><datalist id="addresses">'+support.addresses.map(ip=>'<option value="'+esc(ip)+'">').join('')+'</datalist></div><small id="phoneHint"></small>'+
    [['chat','Conversar · a nova conversa fica no projeto'],['books','Ler os documentos ativos da biblioteca'],['agents','Consultar avisos, marcar como lido e pausar automatizações'],['approve','Rever e aprovar pesquisas, gravações e organização de ficheiros neste projeto']].map(([key,title])=>'<label class="hubCheck"><input type="checkbox" name="remoteCap" value="'+key+'" '+(key==='chat'?'checked':'')+'>'+title+'</label>').join('')+
    '<small>Abre a porta 8443 apenas na interface escolhida. Mantém a aplicação aberta. Sem terminal, instalações ou acesso a outras conversas.</small>'+
    '<div class="bar">'+hubBack()+hubButton('startPhone','Autorizar e ligar','primary')+'</div>')
  function hint(){
    const mode=$('#phoneMode').value
    $('#phoneAddr').hidden=mode==='tailscale'
    $('#phoneHint').textContent=mode==='tailscale'?'Pede um certificado ao Tailscale. O nome DNS do computador ficará no registo público dos certificados.':mode==='local'?'Usa a mesma rede privada ou VPN. Confirma a impressão digital no telemóvel. Para ligação com certificado de confiança, usa Tailscale com HTTPS ou certificado próprio.':'Coloca cert.pem e key.pem em '+support.folder+'. Usa um certificado válido para o IP escolhido.'
  }
  $('#phoneMode').onchange=hint;hint()
}
const hubFormats={docx:'Word',xlsx:'Excel',pptx:'PowerPoint',pdf:'PDF',md:'Markdown',html:'HTML',svg:'SVG',mmd:'Mermaid',csv:'CSV',txt:'Texto'}
function hubOpenEditor(text){
  if(programmer)throw Error('Muda para Conversa para trabalhar na pasta original.')
  if(hubFile&&hubFile.text!==hubFile.original&&(hubFile.pid!==pid||typeof text==='string')){
    if(!confirm('Descartar as alterações não guardadas na área de trabalho?'))return
  }
  if(modal.open)modal.close()
  if(!hubFile||hubFile.pid!==pid||typeof text==='string'){
    const original=text??''
    hubFile={pid,text:original,original,format:'docx',name:'Documento'}
  }
  const f=hubFile
  $('#workPane')?.remove()
  const pane=document.createElement('section')
  pane.id='workPane'
  pane.setAttribute('aria-label','Área de trabalho')
  pane.innerHTML='<div class="hubRow"><strong>'+icon('pen',16)+' Área de trabalho</strong>'+hubButton('closeWork',icon('x'),'icon')+'</div>'+
    '<small class="ell">'+esc(project().name)+' · '+esc(project().folder||'Escolhe o destino ao guardar')+'</small>'+
    '<div class="workFile"><input id="workName" aria-label="Nome do ficheiro" maxlength="125" value="'+esc(f.name)+'">'+
    '<select aria-label="Formato do documento" id="workFormat">'+Object.entries(hubFormats).map(([v,n])=>'<option value="'+v+'">'+n+'</option>').join('')+'</select></div>'+
    '<div class="workTabs">'+hubButton('write','Editar','hubLink')+hubButton('preview','Pré-visualizar','hubLink')+hubButton('compare','Comparar','hubLink')+'</div>'+
    '<textarea id="workText" spellcheck="true" maxlength="120000" placeholder="Escreve aqui ou abre a área de trabalho sob uma resposta."></textarea>'+
    '<div id="workPreview" hidden></div><small id="workHint"></small>'+
    '<div class="hubRow">'+hubButton('resetWork','Repor texto','hubLink')+hubButton('saveWork','Guardar como…','primary')+'</div>'
  document.body.append(pane);document.body.classList.add('hasWork')
  $('#workFormat').value=f.format
  $('#workText').value=f.text
  $('#workName').oninput=e=>{f.name=e.target.value}
  $('#workText').oninput=e=>{f.text=e.target.value}
  const change=()=>{
    f.format=$('#workFormat').value
    $('#workHint').textContent=({xlsx:'Uma linha por registo. Separa colunas com ; ou tabulações.',csv:'Uma linha por registo. Separa colunas com ; ou tabulações.',
       pptx:'Separa os diapositivos com --- numa linha ou começa cada um com # Título.',html:'Pré-visualização estática sem scripts, estilos ou pedidos externos.',svg:'Pré-visualização estática de formas simples. Sem ligações ou scripts.',mmd:'Fluxogramas simples, uma ligação por linha. Ex. A[Receber] --> B[Rever]',pdf:'Texto ocidental, até 100 páginas.'})[f.format]||'Texto editável · Fechar a aplicação descarta alterações não guardadas.'
    hubPreview('write')
  }
  $('#workFormat').onchange=change
  change()
  $('#workText').focus()
}
function hubStatic(text,svg){
  // O fragmento permanece inerte. Reconstruir apenas elementos e atributos permitidos.
  const allowed=new Set((svg?'svg g line circle rect path polygon polyline ellipse text tspan':'h1 h2 h3 h4 h5 p b i em strong u ol ul li blockquote table tbody thead tr th td code pre span hr br div section article header footer').split(' '))
  const temp=document.createElement('template')
  temp.innerHTML=text
  let count=0
  function clean(parent,depth=0){
    if(depth>32||count>2500)throw Error('Pré-visualização demasiado complexa.')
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
  if(!entries.length||entries.length>48)throw Error('Indica até 48 ligações, uma por linha.')
  const names=new Map()
  const lines=entries.map(value=>{
    const m=value.match(/^([\w-]+)(?:\[([^\]]+)\])?\s*-->\s*([\w-]+)(?:\[([^\]]+)\])?\s*;?$/)
    if(!m)throw Error('Usa uma ligação por linha, por exemplo A[Pedido] --> B[Revisão].')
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
    display.innerHTML='<small>Amostra · primeiras 200 linhas</small><table>'+lines.map(l=>'<tr>'+l.split(delimiter).slice(0,128).map(v=>'<td>'+esc(v)+'</td>').join('')+'</tr>').join('')+'</table>'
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
      $('#err').textContent='A preparar a ligação privada…'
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
      if(key==='removeFlow')return confirmAction('Apagar regra e histórico?','Os ficheiros criados ficam na pasta. As ações pendentes serão canceladas.','Apagar',performAction,true)
      if(key==='pauseFlow')return confirmAction('Parar esta regra?','Para voltar a executar, cria uma nova autorização.','Parar',performAction)
      return performAction()
    }
    case 'activity':return hubActivity()
    case 'undo':return hubReview(await rpc('hubReview',{kind:'undo',pid,event:Number(id)}),'undo')
    case 'clear':return confirmAction('Limpar histórico de operações?','Perdes a opção de desfazer estas ações. Os ficheiros e as conversas ficam intactos.','Limpar',async()=>{await rpc('hubClear',{pid,confirmed:true});return hubActivity()},true)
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
    case 'closeWork':$('#workPane')?.remove();document.body.classList.remove('hasWork');return
    case 'write':case 'compare':case 'preview':return hubPreview(key)
    case 'resetWork':
      if(hubFile.text===hubFile.original)return
      return confirmAction('Repor o texto inicial?','As alterações do editor serão descartadas.','Repor',()=>{
        hubFile.text=hubFile.original;$('#workText').value=hubFile.original;hubPreview('write');modal.close()
      })
    case 'saveWork':{
      if(programmer||hubFile.pid!==pid)throw Error('Volta ao projeto original em modo Conversa para guardar.')
      const {format,text}=hubFile, filename=hubFile.name.trim()
      if(!filename)throw Error('Indica um nome para o documento.')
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
