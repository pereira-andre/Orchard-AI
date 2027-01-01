
const WEB='web_search', RUN='run_command'
function chooseEntry(kind){
  if(busy||sending||programmer)return
  let d=draft()
  const next=kind===d.entry?'':kind
  if(next===RUN&&!project().folder)return projectDialog(pid,'terminal')
  d.entry=next
  composer();box.focus()
}
function toolState(d){
  const web=d.entry===WEB, cmd=d.entry===RUN
  const think=$('#thinking')
  think.setAttribute('aria-pressed',String(state.prefs.thinking))
  think.disabled=!!busy||sending||cmd
  think.title=cmd?uiText('Os comandos diretos dispensam o modelo','Direct commands run without a model'):state.prefs.thinking?uiText('Desativar o raciocínio nas próximas respostas','Turn off reasoning for future replies'):uiText('Dar mais tempo ao Qwen para raciocinar antes de responder','Give the model more time to reason before replying')
  if(state.prefs.thinking&&!cmd&&!web&&!agent)$('#hint').innerHTML=`<span class="local"></span> ${uiText('Raciocínio local ativo · A resposta pode demorar mais','Local reasoning is on · Replies may take longer')}`
  $('#web').setAttribute('aria-pressed',String(web))
  $('#terminal').setAttribute('aria-pressed',String(cmd))
  $('#web').disabled=$('#terminal').disabled=!!busy||sending
  $('#compose').classList.toggle('shell',cmd)
  box.placeholder=web?uiText('O que queres pesquisar na Internet?','What would you like to search the web for?'):cmd?(state.platform==='desktop'?uiText('Comando, por exemplo, ls -lh','Command, e.g. ls -lh'):uiText('Comando zsh, por exemplo, ls -lh','zsh command, e.g. ls -lh')):uiText('Escreve uma mensagem ou arrasta um ficheiro…','Type a message or drop a file…')
  const note=web?uiText('Vais rever a pesquisa antes do envio.','Review your search before sending it.'):cmd?uiText('Confirma o comando antes de executar.','Confirm the command before running it.'):''
  $('#toolsNote').textContent=note+(note&&d.docs.length?uiText(' Os anexos ficam no rascunho para a próxima mensagem.',' Attachments will stay in the draft for your next message.'):'')
  $('#toolsNote').hidden=!note
  if(note)$('#hint').textContent=cmd?uiText('Terminal · Sem rede · ','Terminal · No network · ')+(project().folder||uiText('Escolhe uma pasta','Choose a folder')):uiText('O Qwen usa os excertos da pesquisa para responder.','The model uses search snippets to answer.')
  if(mic)$('#compose').classList.add('speaking')
  else $('#compose').classList.remove('speaking')
}
function commandView(c,live){
  if(!c)return ''
  let label=c.cancelled?uiText('Interrompido','Stopped'):c.timeout?uiText('Tempo esgotado','Timed out'):c.code==null?(live?uiText('A executar','Running'):uiText('Sem resultado','No output')):uiText('Código de saída ','Exit code ')+Number(c.code)
  return `<section class="console"><div class="codehead">${icon('terminal',15)}<span class="ell" title="${esc(c.cwd)}">${esc(c.cwd)}</span><div class="fill"></div><span class="${c.code?'red':''}">${label}</span><button class="icon" data-a="copyOutput" title="${uiText('Copiar saída','Copy output')}">${icon('copy',14)}</button></div><div class="cmdline"><b>$</b> <code>${esc(c.command)}</code></div><pre class="output">${esc(c.output)}</pre>${c.truncated?`<small>${uiText('A saída excedeu o limite de apresentação.','Output exceeds the display limit.')}</small>`:''}</section>`
}
function sourcesView(m){
  if(!m.sources?.length)return ''
  return `<div class="sources"><div class="sourceTitle">${icon('globe',15)}<span class="ell">${uiText('Fontes ·','Sources ·')} ${esc(m.query)}</span></div>${m.sources.map((row,i)=>{
    const site=new URL(row.url).hostname.replace(/^www\./,'')
    return `<div class="source"><button class="visit" title="${esc(row.url)}" data-a="visit" data-id="${i}"><span class="idx">${i+1}</span><span class="ell">${esc(row.title)}</span><small>${esc(site)}</small>${icon('external',14)}</button><details><summary title="${uiText('Ver excerto','View snippet')}">${icon('chev',14)}</summary><div>${esc(row.snippet)}</div></details></div>`
  }).join('')}</div>`
}
function diffLines(text){
  return esc(text).split('\n').map(l=>`<b class="${l.startsWith('+')?'add':l.startsWith('-')?'del':''}">${l||' '}</b>`).join('')
}
function reviewAction(p){
  if(p.kind?.startsWith('program_'))return programReview(p)
  let title,body,label,warning=''
  const item=(k,v)=>`<span class="fieldname">${esc(k)}</span><div class="value">${esc(v)}</div>`
  if(p.kind===WEB){
    title=uiText('Autorizar pesquisa na Internet?','Allow this web search?')
    label=uiText('Pesquisar uma vez','Search once')
    body=`<div class="reviewLabel">${icon('globe',16)} ${uiText('Pesquisa','Search')}</div><pre class="review">${esc(p.query)}</pre>${item(uiText('Motores de pesquisa','Search engines'),p.provider)}`
    warning=uiText('Só os termos acima serão enviados. Confirma que não incluem dados privados. O Qwen vai usar os títulos e excertos devolvidos.','Only the search terms above will be sent. Check them for private information. The model will use the returned titles and snippets.')
  }else if(p.kind===RUN){
    title=uiText('Executar este comando?','Run this command?')
    label=uiText('Executar uma vez','Run once')
    body=`<div class="reviewLabel">${icon('terminal',16)} ${state.platform==='desktop'?esc(p.engine||'Terminal'):'Terminal · zsh'}</div><pre class="review exact" dir="ltr">${esc(p.command)}</pre>${item(uiText('Pasta de trabalho','Working folder'),p.cwd)}`
    warning=state.platform==='desktop'&&p.warning?esc(p.warning):uiText('Sem rede nem privilégios de administrador. Este comando pode alterar ou apagar ficheiros do projeto de forma definitiva, sem cópia de segurança. A saída fica no histórico.','No network or administrator access. This command can permanently change or delete project files without a backup. Output is saved in your history.')
  }else if(p.kind==='manage_file'||p.kind==='trash_file'){
    const op=p.operation||'trash'
    label=({trash:uiText('Mover para o Lixo','Move to Trash'),mkdir:uiText('Criar pasta','Create folder'),move:uiText('Mover ficheiro','Move file'),copy:uiText('Copiar ficheiro','Copy file')})[op]
    title=label+'?'
    body=item(op==='mkdir'?uiText('Nova pasta','New folder'):uiText('Ficheiro','File'),p.absolute)
    if(p.destination)body+=item(uiText('Destino','Destination'),p.target)
    if(op!=='mkdir')body+=item(uiText('Tamanho','Size'),Number(p.size).toLocaleString(uiLocale())+' bytes')
    warning=op==='trash'?(state.platform==='desktop'?uiText('O ficheiro será movido para o Lixo do sistema e pode ser recuperado enquanto lá estiver.','The file will move to the system trash. You can restore it while it is there.'):uiText('O ficheiro será movido para o Lixo do Mac. Podes recuperá-lo no Finder enquanto estiver no Lixo.','The file will move to the Trash. You can restore it in Finder until the Trash is emptied.')):uiText('A operação será cancelada se o destino já existir.','The operation will be cancelled if the destination already exists.')
  }else{
    const diff=diffLines(p.diff)
    title=p.exists?uiText('Rever alteração','Review change'):uiText('Criar ficheiro','Create file')
    label=p.exists?uiText('Aplicar alteração','Apply change'):uiText('Criar ficheiro','Create file')
    body=`<p><b>${esc(p.path)}</b><small>${esc(project().folder)}</small></p><pre class="review">${p.exists?diff:esc(p.content)}</pre>`
    warning=p.exists?uiText('Será guardada uma cópia do original antes da substituição.','Orchard will back up the original before replacing it.'):uiText('O ficheiro só será criado se confirmares.','Orchard will create the file only after you confirm.')
  }
  dialog(title,`${body}<div class="consentNote">${icon('safety',17)}<span>${warning}</span></div><div class="bar"><button class="secondary" data-a="decline">${uiText('Recusar','Decline')}</button><button class="${p.kind==='trash_file'?'danger':'primary'}" data-a="approve">${label}</button></div>`,'review',true)
  modal.querySelector('[data-a="decline"]').focus({preventScroll:true})
}
function fileDialog(){
  if(programmer)throw Error(uiText('Muda para Conversa ou Agente para organizar os ficheiros da pasta original.','Switch to Chat or Agent to organize files in the original folder.'))
  if(!project().folder)return projectDialog(pid,'files')
  form(uiText('Organizar ficheiros','Organize files'),`<small class="value">${esc(project().folder)}</small><label for="operation">${uiText('Operação','Operation')}</label>
    <select id="operation"><option value="/pasta">${uiText('Criar pasta','Create folder')}</option><option value="/copiar">${uiText('Copiar ficheiro','Copy file')}</option><option value="/mover">${uiText('Mover ou mudar o nome','Move or rename')}</option><option value="/lixo">${uiText('Mover para o Lixo','Move to Trash')}</option></select>
    <label for="fromPath" id="fromLabel">${uiText('Nome da nova pasta','New folder name')}</label><input id="fromPath" autofocus placeholder="${uiText('Ex. Relatórios','e.g. Reports')}">
    <div hidden id="destination"><label for="toPath">${uiText('Caminho e nome de destino','Destination path and name')}</label><input id="toPath" placeholder="${uiText('Ex. Relatórios/novo.txt','e.g. Reports/new.txt')}"></div>
    <small>${uiText('Esta operação afeta a pasta original. Usa caminhos relativos e confere o destino antes de autorizar.','This operation affects the original folder. Use relative paths and check the destination before approving.')}</small>
    ${bar('submit',uiText('Rever operação','Review operation'))}`,async()=>{
      const from=$('#fromPath').value.trim(),to=$('#toPath').value.trim(),op=$('#operation').value
      if(!from||(!$('#destination').hidden&&!to))throw Error(uiText('Indica os caminhos da operação.','Enter the paths for this operation.'))
      if([from,to].some(t=>t.includes(' -> ')))throw Error(uiText('O nome não pode conter a sequência « -> ».','The name cannot contain “ -> ”.'))
      const englishOp={'/pasta':'/folder','/copiar':'/copy','/mover':'/move','/lixo':'/trash'}
      const msg=(uiEnglish()?englishOp[op]:op)+' '+from+($('#destination').hidden?'':' -> '+to)
      modal.close()
      await send(false,msg)
    },'manage')
  $('#operation').onchange=e=>{
    const op=e.target.value
    $('#destination').hidden=op!=='/mover'&&op!=='/copiar'
    $('#fromLabel').textContent=op==='/pasta'?uiText('Nome da nova pasta','New folder name'):uiText('Caminho do ficheiro','File path')
    $('#fromPath').placeholder=op==='/pasta'?uiText('Ex. Relatórios','e.g. Reports'):uiText('Ex. notas.txt','e.g. notes.txt')
  }
}

