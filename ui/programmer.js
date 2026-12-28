'use strict'
let programmer=false

// Reconhece só pedidos explícitos no rascunho local. Não consulta os ficheiros.
function suggestedMode(d){
  if(agent||programmer||busy||sending||mic||d.ignoreMode||d.docs.length||d.book||d.team||d.entry)return ''
  const text=d.text.trimStart().slice(0,320).normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase()
    .replace(/^(?:por favor[,\s]+)?(?:(?:podes|consegues|poderias)\s+)?/,'')
    .replace(/^(?:please[,\s]+)?(?:(?:can|could|would) you\s+)?(?:please[,\s]+)?/,'')
  if(/\b(?:nao|apenas|explica\w*|sem (?:alterar|editar|executar|mexer|gravar)|not|don['’]t|only|explain|without)\b/.test(text))return ''
  const edit=/^(?:implementa|corrig[ei]|melhora|altera|refatora|atualiza|edita|adiciona|cria|escreve|executa|corre)r?\b/.test(text)
  const change=/^(?:implement|fix|improve|change|refactor|update|edit|add|create|write|run|build)\b/.test(text)
  const code=/\b(?:codigo|funcao|metodo|classe|testes?|bug|erro|compilacao|componente|funcionalidade|code|function|method|class|tests?|error|build|component|feature)\b|\.(?:py|js|ts|jsx|tsx|swift|java|cpp|html|css|go|php|sql|sh)\b/.test(text)
  if((edit||change)&&code)return 'programmer'
  const operation=/^(?:le|lista|procura|mostra|abr[ei]|cria|edita|altera|organiza|copia|move|renomeia|apaga|executa|corre)r?\b/.test(text)
  const manage=/^(?:read|list|search|find|show|open|create|edit|change|organize|organise|copy|move|rename|delete|execute|run)\b/.test(text)
  if((operation||manage)&&/\b(?:ficheiros?|pastas?|diretorios?|terminal|comandos?|files?|folders?|director(?:y|ies)|commands?)\b/.test(text))return 'agent'
  return ''
}

function showModeSuggestion(d){
  const row=$('#modeSuggestion'),mode=suggestedMode(d)
  row.hidden=!mode
  const button=row.querySelector('[data-a=tryMode]')
  if(!mode)return
  button.title=project().folder?uiText('Mudar de modo sem enviar','Switch modes without sending'):uiText('Escolher a pasta antes de mudar de modo','Choose a folder before switching modes')
  if(button.dataset.id===mode)return
  const code=mode==='programmer',name=code?uiText('Programador','Developer'):uiText('Agente','Agent')
  row.querySelector('span').textContent=code?uiText('Editar e testar numa cópia','Edit and test in a copy'):uiText('Trabalhar com ficheiros e comandos','Work with files and commands')
  button.dataset.id=mode
  button.textContent=uiText('Usar ','Use ')+name
}

function modeMenu(el){
  const folder=project().folder
  const items=[
    ['chatMode','chat',uiText('Conversa','Chat'),'',uiText('Usar mensagens e anexos','Use messages and attachments'),!agent],
    ['agentMode','agent',uiText('Agente','Agent'),'',folder?uiText('Ficheiros, terminal e pesquisa com autorização','Files, terminal and web search with your approval'):uiText('Associar uma pasta para começar','Link a folder to get started'),agent&&!programmer],
    ['programMode','code',uiText('Programador','Developer'),'',folder?uiText('Editar e testar numa cópia isolada','Edit and test in an isolated copy'):uiText('Escolher a pasta e trabalhar numa cópia','Choose a folder and work in a copy'),programmer]
  ]
  menu(el,items,true)
}

function selectMode(mode){
  if(busy||sending)return
  if(mode!=='chat'&&!project().folder)return projectDialog(pid,mode==='programmer'?'programmer':true)
  agent=mode!=='chat'
  programmer=mode==='programmer'
  draft().entry=''
  composer()
  box.focus()
}
async function chooseOrchard(){
  if(!state.orchardSource||busy||sending)return
  const res=await rpc('orchardProject')
  state=res
  await openChat(null,res.prefs.project)
  selectMode('programmer')
}

function programmerState(){
  document.body.classList.toggle('programming',programmer)
  $('#web').hidden=$('#terminal').hidden=programmer
  $('#programBar').hidden=!programmer
  const folder=project().folder, orchard=folder&&folder===state.orchardSource
  $('#welcome h1').textContent=programmer?(orchard?uiText('O que queres melhorar no Orchard?','What would you like to improve in Orchard?'):uiText('O que queres desenvolver?','What would you like to build?')):uiText('Como te posso ajudar?','How can I help?')
  box.spellcheck=!programmer
  if(!programmer)return
  const label=$('#programFolder'),model=$('#programBar button')
  label.textContent=folder.split('/').pop()
  label.title=folder
  model.hidden=state.prefs.autoModel||!state.models.includes('9')||state.prefs.model.startsWith('9')
  model.disabled=!!busy||sending
  const verify=$('[data-a=programCheck]')
  verify.hidden=!!draft().text.trim()||!!draft().docs.length
  verify.disabled=!!busy||sending||!!mic
  verify.textContent=orchard?uiText('Testar e compilar','Test and build'):uiText('Correr testes','Run tests')
  box.placeholder=orchard?uiText('Descreve uma melhoria para o Orchard AI…','Describe an improvement to Orchard AI…'):uiText('Descreve o que queres alterar ou corrigir no projeto…','Describe what you want to change or fix in the project…')
  $('#hint').innerHTML=`<span class="local"></span> ${uiText('Testes sem rede · Revê as alterações antes de as aplicar','Offline tests · Review changes before applying them')}`
}

function modelNotes({spec,overview,review}){
  const fields=[
    [uiText('Objetivo','Goal'),spec?.goal],
    [uiText('Critérios de aceitação','Acceptance criteria'),spec?.criteria],
    [uiText('Como verificar','How to verify'),spec?.verification],
    [uiText('Resumo','Summary'),overview],
    [uiText('Revisão final','Final review'),review]
  ]
  const notes=fields.filter(([,text])=>typeof text==='string'&&text.trim()).map(([label,text])=>
    `<div class="notice"><strong>${label}</strong></div><div class="value">${esc(text)}</div>`).join('')
  if(!notes)return ''
  return `<details class="modelNotes" style="padding:10px 13px;background:var(--code);border-radius:10px;font-size:13px">
    <summary>${icon('chat',15)} <strong>${uiText('Análise do modelo','Model analysis')}</strong></summary>${notes}</details>`
}

function checksView(checks){
  if(!checks?.length)return ''
  return `<div class="checks"><div class="reviewLabel" style="padding:9px 13px;border-bottom:1px solid var(--line)">${icon('terminal',15)} ${uiText('Verificações automáticas','Automated checks')}</div>`+checks.map(c=>{
    const verdict=c.ok?uiText('Passou','Passed'):uiText('Falhou','Failed')
    return `<details><summary><span class="${c.ok?'pass':'red'}">${icon(c.ok?'check':'x',14)} ${verdict}</span> ${esc(c.name)}</summary><pre class="review" dir="ltr">${esc(c.output||uiText('Sem saída.','No output.'))}</pre></details>`
  }).join('')+'</div>'
}

function programReport(m){
  if(!m.programmer)return ''
  const notes=modelNotes(m)
  if(!notes&&!m.checks?.length&&!m.changed?.length)return ''
  const files=(m.changed||[]).map(name=>`<li>${esc(name)}</li>`).join('')
  return `<details class="programReport"><summary>${icon('code',15)} ${uiText('Relatório do Programador','Developer report')}</summary>
    ${files?`<div class="fieldname">${m.written?uiText('Ficheiros alterados','Changed files'):uiText('Ficheiros na cópia','Files in the copy')}</div><ul>${files}</ul>`:''}
    ${checksView(m.checks)}
    ${notes?`<div style="margin:3px 13px 10px">${notes}</div>`:''}</details>`
}

function programReview(p){
  let title,label,body,warning,decline=uiText('Recusar','Decline')
  const folder=(name,path)=>`<span class="fieldname">${name}</span><div class="value projectPath" dir="ltr">${icon('folder',15)} ${esc(path)}</div>`
  const summary=text=>text?`<p class="value">${esc(text)}</p>`:''
  if(p.kind==='program_start'&&p.readOnly){
    title=uiText('Ler ficheiros do projeto?','Read project files?')
    label=uiText('Autorizar leitura','Allow reading')
    body=summary(p.summary)+folder(uiText('Pasta de origem','Source folder'),p.root)
    warning=uiText('O Orchard só pode ler os ficheiros desta pasta. Não executa comandos nem testes e não altera ficheiros.','Orchard can only read files in this folder. It will not run commands or tests, or change any files.')
  }else if(p.kind==='program_start'){
    title=uiText('Trabalhar numa cópia do projeto?','Work in a copy of the project?')
    label=uiText('Autorizar esta tarefa','Allow this task')
    body=summary(p.summary)+folder(uiText('Pasta de origem','Source folder'),p.root)
    if(p.commands?.length)body+=`<span class="fieldname">${uiText('Verificações locais que podem ser repetidas','Local checks that may run more than once')}</span><ol class="plan">${p.commands.map(step=>`<li>${esc(step)}</li>`).join('')}</ol>`
    warning=uiText('Os testes e as correções decorrem sem rede, numa cópia isolada. Antes de alterar o projeto ou instalar uma aplicação, o Orchard pede nova confirmação.','Tests and fixes run offline in an isolated copy. Orchard will ask again before changing your project or installing an app.')
  }else if(p.kind==='program_changes'){
    const count=p.files.length, tests=new Set(p.testChanges||[])
    title=uiText('Rever ','Review ')+(count===1?uiText('1 ficheiro','1 file'):count+uiText(' ficheiros',' files'))
    label=uiText('Aplicar ao projeto','Apply to project')
    body=folder(uiText('Pasta de destino','Destination folder'),p.root)+checksView(p.checks)
    body+='<div class="changes">'+p.files.map((f,i)=>{
      const test=tests.has(f.path)
      const kind=test?`<strong>${uiText('Teste alterado','Modified test')}</strong>`:f.created?uiText('Novo','New'):uiText('Alterado','Modified')
      return `<details ${i===0||test?'open':''}><summary><span class="value">${esc(f.path)}</span> <span class="kind">${kind}</span></summary><pre class="review" dir="ltr">${diffLines(f.diff)}</pre></details>`
    }).join('')+'</div>'+modelNotes(p)
    warning=tests.size?uiText('Revê as diferenças e confirma que os testes alterados preservam as verificações originais.','Review the differences and confirm that modified tests preserve the original checks.'):uiText('Revê as diferenças e os resultados das verificações.','Review the differences and check results.')
    warning+=uiText(' O Orchard guarda uma cópia dos originais antes de aplicar o conjunto.',' Orchard backs up the originals before applying the changes.')+(p.orchard?uiText(' A instalação da aplicação é confirmada à parte.',' Installing the app requires separate approval.'):'')
  }else if(p.kind==='program_install'){
    title=uiText('Instalar a nova versão do Orchard AI?','Install the new version of Orchard AI?')
    label=uiText('Instalar aplicação','Install app')
    decline=uiText('Manter a versão atual','Keep current version')
    body=summary(p.summary)+(p.root?folder(uiText('Código de origem','Source code'),p.root):'')+folder(uiText('Aplicação','Application'),p.path)
    if(p.compiledOnly)body+=checksView(p.checks)
    warning=(p.compiledOnly?'':uiText('O código já foi aplicado ao projeto. ','The changes have already been applied to the project. '))+uiText('A instalação substitui a aplicação no Mac. Depois de fechares o Orchard com ⌘Q, volta a abri-lo em três minutos. Se o arranque falhar ou o tempo acabar, a versão anterior será reposta.','Installation replaces the app on this computer. After quitting Orchard with ⌘Q, reopen it within three minutes. If startup fails or time runs out, the previous version will be restored.')
  }else throw Error(uiText('Proposta de programação desconhecida.','Unknown development proposal.'))
  dialog(title,`<div class="programReview">${body}</div><div class="consentNote">${icon('safety',17)}<span>${warning}</span></div>
    <div class="bar"><button class="secondary" data-a="decline">${decline}</button><button class="primary" data-a="approve">${label}</button></div>`,'review',true)
  modal.querySelector('[data-a="decline"]').focus({preventScroll:true})
}

function recoverySettings(){
  const item=(action,name,value)=>value?`<div class="line"><small class="fill">${esc(value)}</small><button class="secondary" data-a="${action}" ${busy?'disabled':''}>${name}</button></div>`:''
  const rows=item('restoreCode',uiText('Repor código','Restore code'),state.previousCode)+item('restoreApp',uiText('Repor aplicação','Restore app'),state.previousApp)
  return `<div id="recovery">${rows?`<label>${uiText('Recuperação do Programador','Developer recovery')}</label>`+rows:''}</div>`
}
async function refreshRecovery(){
  const saved=await rpc('init')
  state.loaded=saved.loaded
  state.previousCode=saved.previousCode
  state.previousApp=saved.previousApp
  if(modal.open&&modal.dataset.kind==='settings')$('#recovery').outerHTML=recoverySettings()
}
function confirmRecovery(action){
  if(busy||sending)return
  const app=action==='restoreApp'
  const description=app?state.previousApp:state.previousCode
  if(!description)return
  const title=app?uiText('Repor a aplicação anterior?','Restore the previous app?'):uiText('Desfazer a última alteração ao código?','Undo the last code change?')
  const explanation=app?uiText('A versão anterior substitui a aplicação instalada. O código do projeto mantém-se. Fecha e volta a abrir o Orchard depois da reposição.','The previous version will replace the installed app. Your project code stays intact. Quit and reopen Orchard after restoring.'):uiText('O Orchard repõe os ficheiros anteriores e remove os que criou nessa alteração. A aplicação instalada mantém-se.','Orchard will restore the previous files and remove files created by that change. The installed app stays intact.')
  dialog(title,`<p class="value">${esc(description)}</p><p>${explanation}</p>
    <div class="bar"><button class="secondary" data-a="close">${uiText('Cancelar','Cancel')}</button><button class="primary" data-a="recover" data-id="${action}">${app?uiText('Repor aplicação','Restore app'):uiText('Repor código','Restore code')}</button></div>`,'recovery')
  modal.querySelector('.secondary').focus({preventScroll:true})
}
async function restoreVersion(action){
  if(busy||sending||modal.dataset.kind!=='recovery'||!['restoreApp','restoreCode'].includes(action))return
  const result=await rpc(action)
  state=result.state
  modal.close()
  render()
  showToast(result.message)
}
