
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
  think.title=cmd?'Os comandos diretos dispensam o modelo':state.prefs.thinking?'Desativar o raciocínio nas próximas respostas':'Dar mais tempo ao Qwen para raciocinar antes de responder'
  if(state.prefs.thinking&&!cmd&&!web&&!agent)$('#hint').innerHTML='<span class="local"></span> Raciocínio local ativo · A resposta pode demorar mais'
  $('#web').setAttribute('aria-pressed',String(web))
  $('#terminal').setAttribute('aria-pressed',String(cmd))
  $('#web').disabled=$('#terminal').disabled=!!busy||sending
  $('#compose').classList.toggle('shell',cmd)
  box.placeholder=web?'O que queres pesquisar na Internet?':cmd?'Comando zsh, por exemplo, ls -lh':'Escreve uma mensagem ou arrasta um ficheiro…'
  const note=web?'Vais rever a pesquisa antes do envio.':cmd?'Confirma o comando antes de executar.':''
  $('#toolsNote').textContent=note+(note&&d.docs.length?' Esta ação não usa os anexos.':'')
  $('#toolsNote').hidden=!note
  if(note)$('#hint').textContent=cmd?'Terminal · Sem rede · '+(project().folder||'Escolhe uma pasta'):'O Qwen usa os excertos da pesquisa para responder.'
  if(mic)$('#compose').classList.add('speaking')
  else $('#compose').classList.remove('speaking')
}
function commandView(c,live){
  if(!c)return ''
  let label=c.cancelled?'Interrompido':c.timeout?'Tempo esgotado':c.code==null?(live?'A executar':'Sem resultado'):'Código de saída '+Number(c.code)
  return `<section class="console"><div class="codehead">${icon('terminal',15)}<span class="ell" title="${esc(c.cwd)}">${esc(c.cwd)}</span><div class="fill"></div><span class="${c.code?'red':''}">${label}</span><button class="icon" data-a="copyOutput" title="Copiar saída">${icon('copy',14)}</button></div><div class="cmdline"><b>$</b> <code>${esc(c.command)}</code></div><pre class="output">${esc(c.output)}</pre>${c.truncated?'<small>A saída excedeu o limite de apresentação.</small>':''}</section>`
}
function sourcesView(m){
  if(!m.sources?.length)return ''
  return `<div class="sources"><div class="sourceTitle">${icon('globe',15)}<span class="ell">Fontes · ${esc(m.query)}</span></div>${m.sources.map((row,i)=>{
    const site=new URL(row.url).hostname.replace(/^www\./,'')
    return `<div class="source"><button class="visit" title="${esc(row.url)}" data-a="visit" data-id="${i}"><span class="idx">${i+1}</span><span class="ell">${esc(row.title)}</span><small>${esc(site)}</small>${icon('external',14)}</button><details><summary title="Ver excerto">${icon('chev',14)}</summary><div>${esc(row.snippet)}</div></details></div>`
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
    title='Autorizar pesquisa na Internet?'
    label='Pesquisar uma vez'
    body=`<div class="reviewLabel">${icon('globe',16)} Pesquisa</div><pre class="review">${esc(p.query)}</pre>${item('Motores de pesquisa',p.provider)}`
    warning='Só os termos acima serão enviados. Confirma que não incluem dados privados. O Qwen vai usar os títulos e excertos devolvidos.'
  }else if(p.kind===RUN){
    title='Executar este comando?'
    label='Executar uma vez'
    body=`<div class="reviewLabel">${icon('terminal',16)} Terminal · zsh</div><pre class="review exact" dir="ltr">${esc(p.command)}</pre>${item('Pasta de trabalho',p.cwd)}`
    warning='Sem rede nem privilégios de administrador. Este comando pode alterar ou apagar ficheiros do projeto de forma definitiva, sem cópia de segurança. A saída fica no histórico.'
  }else if(p.kind==='manage_file'||p.kind==='trash_file'){
    const op=p.operation||'trash'
    label=({trash:'Mover para o Lixo',mkdir:'Criar pasta',move:'Mover ficheiro',copy:'Copiar ficheiro'})[op]
    title=label+'?'
    body=item(op==='mkdir'?'Nova pasta':'Ficheiro',p.absolute)
    if(p.destination)body+=item('Destino',p.target)
    if(op!=='mkdir')body+=item('Tamanho',Number(p.size).toLocaleString('pt-PT')+' bytes')
    warning=op==='trash'?'O ficheiro será movido para o Lixo do Mac. Podes recuperá-lo no Finder enquanto estiver no Lixo.':'A operação será cancelada se o destino já existir.'
  }else{
    const diff=diffLines(p.diff)
    title=p.exists?'Rever alteração':'Criar ficheiro'
    label=p.exists?'Aplicar alteração':'Criar ficheiro'
    body=`<p><b>${esc(p.path)}</b><small>${esc(project().folder)}</small></p><pre class="review">${p.exists?diff:esc(p.content)}</pre>`
    warning=p.exists?'Será guardada uma cópia do original antes da substituição.':'O ficheiro só será criado se confirmares.'
  }
  dialog(title,`${body}<div class="consentNote">${icon('safety',17)}<span>${warning}</span></div><div class="bar"><button class="secondary" data-a="decline">Recusar</button><button class="${p.kind==='trash_file'?'danger':'primary'}" data-a="approve">${label}</button></div>`,'review',true)
  modal.querySelector('[data-a="decline"]').focus({preventScroll:true})
}
function fileDialog(){
  if(programmer)throw Error('Muda para Conversa ou Agente para organizar os ficheiros da pasta original.')
  if(!project().folder)return projectDialog(pid,'files')
  form('Organizar ficheiros',`<small class="value">${esc(project().folder)}</small><label for="operation">Operação</label>
    <select id="operation"><option value="/pasta">Criar pasta</option><option value="/copiar">Copiar ficheiro</option><option value="/mover">Mover ou mudar o nome</option><option value="/lixo">Mover para o Lixo</option></select>
    <label for="fromPath" id="fromLabel">Nome da nova pasta</label><input id="fromPath" autofocus placeholder="Ex. Relatórios">
    <div hidden id="destination"><label for="toPath">Caminho e nome de destino</label><input id="toPath" placeholder="Ex. Relatórios/novo.txt"></div>
    <small>Esta operação afeta a pasta original. Usa caminhos relativos e confere o destino antes de autorizar.</small>
    ${bar('submit','Rever operação')}`,async()=>{
      const from=$('#fromPath').value.trim(),to=$('#toPath').value.trim(),op=$('#operation').value
      if(!from||(!$('#destination').hidden&&!to))throw Error('Indica os caminhos da operação.')
      if([from,to].some(t=>t.includes(' -> ')))throw Error('O nome não pode conter a sequência « -> ».')
      const msg=op+' '+from+($('#destination').hidden?'':' -> '+to)
      modal.close()
      await send(false,msg)
    },'manage')
  $('#operation').onchange=e=>{
    const op=e.target.value
    $('#destination').hidden=op!=='/mover'&&op!=='/copiar'
    $('#fromLabel').textContent=op==='/pasta'?'Nome da nova pasta':'Caminho do ficheiro'
    $('#fromPath').placeholder=op==='/pasta'?'Ex. Relatórios':'Ex. notas.txt'
  }
}

