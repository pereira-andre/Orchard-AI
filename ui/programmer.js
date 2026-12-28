'use strict'
let programmer=false

// Reconhece só pedidos explícitos no rascunho local. Não consulta os ficheiros.
function suggestedMode(d){
  if(agent||programmer||busy||sending||mic||d.ignoreMode||d.docs.length||d.book||d.team||d.entry)return ''
  const text=d.text.trimStart().slice(0,320).normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase()
    .replace(/^(?:por favor[,\s]+)?(?:(?:podes|consegues|poderias)\s+)?/,'')
  if(/\b(?:nao|apenas|explica\w*|sem (?:alterar|editar|executar|mexer|gravar))\b/.test(text))return ''
  const edit=/^(?:implementa|corrig[ei]|melhora|altera|refatora|atualiza|edita|adiciona|cria|escreve|executa|corre)r?\b/.test(text)
  const code=/\b(?:codigo|funcao|metodo|classe|testes?|bug|erro|compilacao|componente|funcionalidade)\b|\.(?:py|js|ts|jsx|tsx|swift|java|cpp|html|css|go|php|sql|sh)\b/.test(text)
  if(edit&&code)return 'programmer'
  const operation=/^(?:le|lista|procura|mostra|abr[ei]|cria|edita|altera|organiza|copia|move|renomeia|apaga|executa|corre)r?\b/.test(text)
  if(operation&&/\b(?:ficheiros?|pastas?|diretorios?|terminal|comandos?)\b/.test(text))return 'agent'
  return ''
}

function showModeSuggestion(d){
  const row=$('#modeSuggestion'),mode=suggestedMode(d)
  row.hidden=!mode
  const button=row.querySelector('[data-a=tryMode]')
  if(!mode)return
  button.title=project().folder?'Mudar de modo sem enviar':'Escolher a pasta antes de mudar de modo'
  if(button.dataset.id===mode)return
  const code=mode==='programmer',name=code?'Programador':'Agente'
  row.querySelector('span').textContent=code?'Editar e testar numa cópia':'Trabalhar com ficheiros e comandos'
  button.dataset.id=mode
  button.textContent='Usar '+name
}

function modeMenu(el){
  const folder=project().folder
  const items=[
    ['chatMode','chat','Conversa','','Usar mensagens e anexos',!agent],
    ['agentMode','agent','Agente','',folder?'Ficheiros, terminal e pesquisa com autorização':'Associar uma pasta para começar',agent&&!programmer],
    ['programMode','code','Programador','',folder?'Editar e testar numa cópia isolada':'Escolher a pasta e trabalhar numa cópia',programmer]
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
  $('#welcome h1').textContent=programmer?(orchard?'O que queres melhorar no Orchard?':'O que queres desenvolver?'):'Como te posso ajudar?'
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
  verify.textContent=orchard?'Testar e compilar':'Correr testes'
  box.placeholder=orchard?'Descreve uma melhoria para o Orchard AI…':'Descreve o que queres alterar ou corrigir no projeto…'
  $('#hint').innerHTML='<span class="local"></span> Testes sem rede · Revê as alterações antes de as aplicar'
}

function modelNotes({spec,overview,review}){
  const fields=[
    ['Objetivo',spec?.goal],
    ['Critérios de aceitação',spec?.criteria],
    ['Como verificar',spec?.verification],
    ['Resumo',overview],
    ['Revisão final',review]
  ]
  const notes=fields.filter(([,text])=>typeof text==='string'&&text.trim()).map(([label,text])=>
    `<div class="notice"><strong>${label}</strong></div><div class="value">${esc(text)}</div>`).join('')
  if(!notes)return ''
  return `<details class="modelNotes" style="padding:10px 13px;background:var(--code);border-radius:10px;font-size:13px">
    <summary>${icon('chat',15)} <strong>Análise do modelo</strong></summary>${notes}</details>`
}

function checksView(checks){
  if(!checks?.length)return ''
  return `<div class="checks"><div class="reviewLabel" style="padding:9px 13px;border-bottom:1px solid var(--line)">${icon('terminal',15)} Verificações automáticas</div>`+checks.map(c=>{
    const verdict=c.ok?'Passou':'Falhou'
    return `<details><summary><span class="${c.ok?'pass':'red'}">${icon(c.ok?'check':'x',14)} ${verdict}</span> ${esc(c.name)}</summary><pre class="review" dir="ltr">${esc(c.output||'Sem saída.')}</pre></details>`
  }).join('')+'</div>'
}

function programReport(m){
  if(!m.programmer)return ''
  const notes=modelNotes(m)
  if(!notes&&!m.checks?.length&&!m.changed?.length)return ''
  const files=(m.changed||[]).map(name=>`<li>${esc(name)}</li>`).join('')
  return `<details class="programReport"><summary>${icon('code',15)} Relatório do Programador</summary>
    ${files?`<div class="fieldname">${m.written?'Ficheiros alterados':'Ficheiros na cópia'}</div><ul>${files}</ul>`:''}
    ${checksView(m.checks)}
    ${notes?`<div style="margin:3px 13px 10px">${notes}</div>`:''}</details>`
}

function programReview(p){
  let title,label,body,warning,decline='Recusar'
  const folder=(name,path)=>`<span class="fieldname">${name}</span><div class="value projectPath" dir="ltr">${icon('folder',15)} ${esc(path)}</div>`
  const summary=text=>text?`<p class="value">${esc(text)}</p>`:''
  if(p.kind==='program_start'&&p.readOnly){
    title='Ler ficheiros do projeto?'
    label='Autorizar leitura'
    body=summary(p.summary)+folder('Pasta de origem',p.root)
    warning='O Orchard só pode ler os ficheiros desta pasta. Não executa comandos nem testes e não altera ficheiros.'
  }else if(p.kind==='program_start'){
    title='Trabalhar numa cópia do projeto?'
    label='Autorizar esta tarefa'
    body=summary(p.summary)+folder('Pasta de origem',p.root)
    if(p.commands?.length)body+=`<span class="fieldname">Verificações locais que podem ser repetidas</span><ol class="plan">${p.commands.map(step=>`<li>${esc(step)}</li>`).join('')}</ol>`
    warning='Os testes e as correções decorrem sem rede, numa cópia isolada. Antes de alterar o projeto ou instalar uma aplicação, o Orchard pede nova confirmação.'
  }else if(p.kind==='program_changes'){
    const count=p.files.length, tests=new Set(p.testChanges||[])
    title='Rever '+(count===1?'1 ficheiro':count+' ficheiros')
    label='Aplicar ao projeto'
    body=folder('Pasta de destino',p.root)+checksView(p.checks)
    body+='<div class="changes">'+p.files.map((f,i)=>{
      const test=tests.has(f.path)
      const kind=test?'<strong>Teste alterado</strong>':f.created?'Novo':'Alterado'
      return `<details ${i===0||test?'open':''}><summary><span class="value">${esc(f.path)}</span> <span class="kind">${kind}</span></summary><pre class="review" dir="ltr">${diffLines(f.diff)}</pre></details>`
    }).join('')+'</div>'+modelNotes(p)
    warning=tests.size?'Revê as diferenças e confirma que os testes alterados preservam as verificações originais.':'Revê as diferenças e os resultados das verificações.'
    warning+=' O Orchard guarda uma cópia dos originais antes de aplicar o conjunto.'+(p.orchard?' A instalação da aplicação é confirmada à parte.':'')
  }else if(p.kind==='program_install'){
    title='Instalar a nova versão do Orchard AI?'
    label='Instalar aplicação'
    decline='Manter a versão atual'
    body=summary(p.summary)+(p.root?folder('Código de origem',p.root):'')+folder('Aplicação',p.path)
    if(p.compiledOnly)body+=checksView(p.checks)
    warning=(p.compiledOnly?'':'O código já foi aplicado ao projeto. ')+'A instalação substitui a aplicação no Mac. Depois de fechares o Orchard com ⌘Q, volta a abri-lo em três minutos. Se o arranque falhar ou o tempo acabar, a versão anterior será reposta.'
  }else throw Error('Proposta de programação desconhecida.')
  dialog(title,`<div class="programReview">${body}</div><div class="consentNote">${icon('safety',17)}<span>${warning}</span></div>
    <div class="bar"><button class="secondary" data-a="decline">${decline}</button><button class="primary" data-a="approve">${label}</button></div>`,'review',true)
  modal.querySelector('[data-a="decline"]').focus({preventScroll:true})
}

function recoverySettings(){
  const item=(action,name,value)=>value?`<div class="line"><small class="fill">${esc(value)}</small><button class="secondary" data-a="${action}" ${busy?'disabled':''}>${name}</button></div>`:''
  const rows=item('restoreCode','Repor código',state.previousCode)+item('restoreApp','Repor aplicação',state.previousApp)
  return `<div id="recovery">${rows?'<label>Recuperação do Programador</label>'+rows:''}</div>`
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
  const title=app?'Repor a aplicação anterior?':'Desfazer a última alteração ao código?'
  const explanation=app?'A versão anterior substitui a aplicação instalada. O código do projeto mantém-se. Fecha e volta a abrir o Orchard depois da reposição.':'O Orchard repõe os ficheiros anteriores e remove os que criou nessa alteração. A aplicação instalada mantém-se.'
  dialog(title,`<p class="value">${esc(description)}</p><p>${explanation}</p>
    <div class="bar"><button class="secondary" data-a="close">Cancelar</button><button class="primary" data-a="recover" data-id="${action}">${app?'Repor aplicação':'Repor código'}</button></div>`,'recovery')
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
