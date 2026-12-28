
'use strict'
const $=q=>document.querySelector(q), $$=q=>[...document.querySelectorAll(q)]
const esc=v=>String(v??'').replace(/[<>&"']/g,c=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;',"'":'&#39;'}[c]))
const md=window.markdownit({html:false,linkify:false,typographer:false,breaks:true}).disable(['image','link','autolink'])
const modal=$('#modal'), box=$('#prompt'), popup=$('#popup'), thread=$('#thread')
const pending=new Map(), drafts=new Map(), dark=matchMedia('(prefers-color-scheme: dark)')
let number=0, toastTimer, state, pid, cid=null, turns=[], busy=null, sending=false, agent=false, speaking=null, mic=null, gener=0, scrolling=true
const post=data=>window.webkit.messageHandlers.orchard.postMessage(data)
function rpc(action,params={}){
  return new Promise((resolve,reject)=>{
    const id=String(++number)
    pending.set(id,{resolve,reject})
    post({action,id,...params})
  })
}
function showToast(msg){
  if(modal.open){ $('#err').textContent=msg; return }
  const t=$('#toast')
  clearTimeout(toastTimer)
  t.hidden=false
  t.textContent=msg
  toastTimer=setTimeout(()=>t.hidden=true,4800)
}
function failure(e){ showToast(e?.message||String(e)) }
async function perform(fn){try{await fn()}catch(err){failure(err)}}
function project(id=pid){return state.projects.find(p=>p.id===id)}
function chat(id=cid){return state.chats.find(c=>c.id===id)}
function modelLabel(id){
  return state.catalog?.[id]?.label||(/^[49]$/.test(id)?'Qwen3.5 '+id+'B':id||'Qwen3.5')
}
function modelDetail(id){return state.catalog?.[id]?.detail||''}
function current(){return busy&&busy.cid===cid}
function draft(){
  const key=cid||'new'+pid
  if(!drafts.has(key))drafts.set(key,{text:'',docs:[]})
  return drafts.get(key)
}
function dropDraft(key){
  const d=drafts.get(key)
  if(d){d.gone=true; d.docs.filter(f=>f.id).forEach(f=>rpc('discard',{doc:f.id})); drafts.delete(key)}
}
function applyTheme(){
  const theme=state.prefs.theme
  document.documentElement.dataset.size=state.prefs.fontSize||'normal'
  document.documentElement.dataset.theme=theme==='system'?(dark.matches?'dark':'light'):theme
}
dark.onchange=()=>state&&applyTheme()
function displayPreparation(){
  if(!state)return
  const msg=state.preparation
  const text=msg?.state==='loading'?'A preparar '+modelLabel(msg.model)+'…':
    msg?.state==='error'?msg.text:state.loaded?modelLabel(state.loaded)+' · Em memória':
      state.platform==='desktop'&&!state.prefs.preloadModel?'Sem preparação, o Ollama pode reutilizar o modelo durante até 90 segundos.':
      'O modelo será carregado quando for necessário.'
  const line=$('#modelLoadState')
  if(line)line.textContent=text
  const model=$('#model')
  model.classList.toggle('preparing',msg?.state==='loading')
  model.setAttribute('aria-busy',String(msg?.state==='loading'))
  model.title=msg?.state==='loading'?text:model.dataset.label||model.textContent
}
function preparePreferred(){
  if(!state?.prefs.preloadModel||!state.models.includes(state.prefs.model)||busy||sending)return
  rpc('preload').catch(()=>{if(state)showToast('O modelo será carregado no primeiro pedido.')})
}
async function prefs(fields){
  state.prefs=await rpc('prefs',{prefs:fields})
  if(state.modelManager&&Array.isArray(state.prefs.modelHidden))state.modelManager.hidden=state.prefs.modelHidden
  applyTheme()
  navigation()
  if(fields.preloadModel||fields.model)preparePreferred()
}
function navigation(){
  routineBadge(state.routines)
  $('#lockNow').hidden=!state.vault?.encrypted
  const p=project(), c=chat()
  document.body.classList.toggle('collapsed',!state.prefs.sidebar)
  $('#projects').innerHTML=state.projects.map(row=>`<div class="row ${row.id===pid?'active':''}"><button data-a="project" data-id="${row.id}" title="${esc(row.folder||row.name)}">${icon('folder',17)}<span class="ell">${esc(row.name)}</span></button><button data-a="editProject" data-id="${row.id}" title="Editar projeto" class="icon">${icon('more',16)}</button></div>`).join('')
  const entries=state.chats.filter(c=>c.pid===pid&&!c.archived)
  $('#chats').innerHTML=entries.map(row=>`<div class="row ${row.id===cid?'active':''}"><button data-a="chat" data-id="${row.id}" title="${esc(row.title)}">${busy?.cid===row.id?'<i class="spinner"></i>':row.pinned?icon('pin',13):''}<span class="ell">${esc(row.title)}</span></button><button data-a="chatMenu" data-id="${row.id}" title="Opções da conversa" class="icon">${icon('more',16)}</button></div>`).join('')||'<div class="placeholder">As conversas deste projeto ficam guardadas aqui.</div>'
  $('#crumb').innerHTML=icon('folder',16)+`<span class="ell">${esc(p.name)}</span>`
  $('#chatTitle').textContent=(c?.archived?'Arquivo · ':'')+(c?.title||'Nova conversa')
  $('#chatMenu').hidden=!c
  const model=$('#model'), id=state.prefs.model
  const auto=state.prefs.autoModel&&state.models.length
  const label=auto?'Automático':state.models.length?modelLabel(id):'Sem modelos'
  model.innerHTML=icon(auto?'wand':'cpu',16)+`<span class="ell">${esc(label)}</span>`+icon('chev',14)
  model.dataset.label=auto?automaticHint:state.models.length?[label,modelDetail(id)].filter(Boolean).join(' · '):'Nenhum modelo instalado'
  model.disabled=!!busy||sending
  displayPreparation()
}
function fit(){
  box.style.height='0px'
  box.style.height=box.scrollHeight+'px'
  $('main').classList.toggle('tall',box.scrollHeight>132||!!draft()?.docs.length)
}
function booksChanged(scope,rows){
  if(!state||!project(scope))return
  const enabled=rows.filter(b=>b.enabled)
  state.bookCounts[scope]=enabled.length
  for(const [id,d] of drafts){
    if(d.book&&(id==='new'+scope||chat(id)?.pid===scope)&&!enabled.some(b=>b.id===d.book.id)){
      delete d.book
      d.skipBooks=true
    }
  }
  if(scope===pid)composer()
}
function askBook(row){
  if(busy||sending||mic)throw Error('Termina primeiro a tarefa em curso.')
  const d=draft()
  agent=programmer=false
  d.entry=''
  d.skipBooks=false
  d.book={id:row.id,name:row.name}
  composer()
  box.focus()
}
function bookComposer(d){
  const n=state.bookCounts?.[pid]||0, control=$('#useBooks')
  const normal=!agent&&!programmer&&!d.entry
  control.hidden=!normal||!n||!!d.book
  control.disabled=!!busy||sending
  control.setAttribute('aria-pressed',String(!d.skipBooks))
  control.title=(d.skipBooks?'Incluir':'Ignorar')+' a biblioteca na próxima mensagem · '+n+(n===1?' documento ativo':' documentos ativos')
  control.setAttribute('aria-label',control.title)
  if(d.book&&normal){
    $('#attachments').insertAdjacentHTML('afterbegin',`<span id="bookFocus" class="file" title="Perguntar sobre ${esc(d.book.name)}">${icon('book',15)}<span class="ell">${esc(d.book.name)}</span><button data-a="clearBook" class="icon" title="Retirar documento desta pergunta" aria-label="Retirar documento desta pergunta">${icon('x',15)}</button></span>`)
    box.placeholder='O que queres saber sobre este documento?'
  }
}
function composer(){
  const d=draft()
  $('#attachments').innerHTML=d.docs.map((f,i)=>`<span class="file" title="${esc(f.name)}">${f.thumb?thumbnail(f.thumb):f.id?icon('doc',15):'<i class="spinner"></i>'}<span class="ell">${esc(f.name)}</span><button class="icon" title="Remover" data-a="remove" data-id="${i}">${icon('x',15)}</button></span>`).join('')
  $('#mode').classList.toggle('agent',agent)
  $('#mode').innerHTML=icon(programmer?'code':agent?'agent':'chat',16)+(programmer?'Programador':agent?'Agente':'Conversa')+icon('chev',13)
  $('#hint').innerHTML=`<span class="local"></span>`+(agent?'Agente · Confirma cada alteração antes de gravar':'A correr neste Mac')
  toolState(d)
  programmerState()
  bookComposer(d)
  if(!d.entry&&d.docs.some(f=>f.thumb)){
    const vision=['4','9'].includes(state.prefs.model)||state.catalog?.[state.prefs.model]?.capabilities?.includes('vision')
    $('#toolsNote').textContent=state.prefs.autoModel?'Seleção automática · A análise de imagens requer um modelo com visão.':vision?'Imagens e texto · Análise local':'Este modelo usa apenas o texto reconhecido. Escolhe o 4B ou 9B original para ver as imagens.'
    $('#toolsNote').hidden=false
  }
  const go=$('#send'), running=current()
  go.innerHTML=icon(running?'stop':'send',20)
  go.title=running?'Parar (Esc)':'Enviar (↵)'
  go.disabled=sending||(!running&&(!!busy||!!mic||(!d.text.trim()&&(programmer||!!d.entry||!d.docs.length))||d.docs.some(f=>!f.id)))
  $('#mode').disabled=!!busy||sending
  if(busy&&!running)$('#hint').innerHTML='<button data-a="ongoing">Ver resposta em curso ↗</button>'
  $('#mic').classList.toggle('listening',mic?.state==='recording')
  $('#mic').innerHTML=icon(mic?.state==='recording'?'stop':'mic')
  $('#mic').disabled=!!mic&&mic.state!=='recording'
  $('#mic').title=mic?'Terminar ditado':'Ditar em português'
  if(!mic)$('#recordTime').textContent=''
  if(box.value!==d.text)box.value=d.text
  smartComposer(d)
  showModeSuggestion(d)
  fit()
}
function renderMarkdown(text){
  return md.render(text).replace(/<pre><code( class="language-([^"]+)")?>/g,(_,cl,lang)=>`<div class="codehead">${lang||'Código'}<button data-a="copyCode" class="icon" title="Copiar código">${icon('copy',15)}</button></div><pre><code>`)
}
function answerHTML(t){
  const html=renderMarkdown(t.text)
  const refs=t.meta?.references
  if(!refs?.length||!html.includes('[D'))return html
  // Só texto corrente. Código, URLs e nomes não são controlos da aplicação.
  const template=document.createElement('template')
  template.innerHTML=html
  const walker=document.createTreeWalker(template.content,NodeFilter.SHOW_TEXT)
  const nodes=[]
  while(walker.nextNode()){
    const n=walker.currentNode
    if(!n.parentElement?.closest('pre,code,button,a')&&n.data.includes('[D'))nodes.push(n)
  }
  for(const n of nodes){
    const fragment=document.createDocumentFragment()
    let last=0
    for(const m of n.data.matchAll(/https?:\/\/\S+|\[D([1-4])\]/g)){
      if(!m[1])continue
      const index=Number(m[1])-1, ref=refs[index]
      if(!ref)continue
      fragment.append(n.data.slice(last,m.index))
      const button=document.createElement('button')
      button.className='citationLink'
      button.dataset.a='bookSource'
      button.dataset.id=t.id
      button.dataset.index=String(index)
      button.textContent='D'+m[1]
      button.title=ref.name+' · '+bookLocator(ref)
      button.setAttribute('aria-label','Abrir referência '+button.textContent+' · '+button.title)
      fragment.append(button)
      last=m.index+m[0].length
    }
    if(last){fragment.append(n.data.slice(last));n.replaceWith(fragment)}
  }
  return template.innerHTML
}
function turnActions(t,index){
  const m=t.meta||{}
  const tool=(a,i,label,cls='')=>`<button title="${label}" class="icon ${cls}" data-a="${a}" data-id="${esc(t.id)}">${icon(i,16)}</button>`
  let actions=''
  const voice=speaking===t.id
  if(t.text&&!m.art&&!m.artDeleted)actions+=tool('copy','copy','Copiar resposta')+tool('speak',voice?'stop':'audio',voice?'Parar leitura':'Ouvir resposta',voice?'playing':'')
  if(index===turns.length-1&&!m.written&&!m.installed&&!m.terminal&&!busy)actions+=tool('retry','retry','Gerar de novo')
  if(t.text&&!m.art&&!m.artDeleted)actions+=tool('remember','brain','Guardar na memória')
  if(t.text&&!m.art&&!m.artDeleted)actions+=smartAnswer(t)+tool('openWork','pen','Abrir na área de trabalho')
  if(m.art)actions+=tool('artSave','download','Guardar imagem')
  if(t.text&&state.prefs.webhook)actions+=tool('automate','n8n','Enviar para o n8n')
  const thought=m.thoughtSeconds==null?'':' · Raciocinou '+(m.thoughtSeconds<1?'menos de 1':Math.round(m.thoughtSeconds))+' s'
  const metric=`${m.art?esc(m.art.style)+' · '+m.art.width+' × '+m.art.height:m.artDeleted?'Galeria':esc(modelLabel(m.model))}${thought}${m.tps?' · '+Number(m.tps).toLocaleString('pt-PT')+' tokens/s':''}`
  actions+=m.selection?`<details class="metrics chosenModel"><summary title="Porquê este modelo?">${icon('wand',13)}${metric}${icon('chev',13)}</summary><span>${esc(m.selection)}</span></details>`:
    `<span class="metrics" title="${Number(m.tokens||0)} tokens">${metric}</span>`
  return actions
}
function turnHTML(t,index){
  const m=t.meta||{}
  if(t.role==='user'){
    return `<article class="user" data-turn="${esc(t.id)}"><div class="docs">${(m.docs||[]).map(attachmentView).join('')}</div><div class="bubble">${esc(t.text)}</div>${smartEdit(t)}</article>`
  }
  const live=!!t.live
  const steps=m.team?smartReport(m):m.steps?.length?`<details class="steps"><summary>${m.steps.length===1?'1 operação':m.steps.length+' operações'}</summary>${m.steps.map(s=>`<p>${esc(s)}</p>`).join('')}</details>`:''
  const actions=live?'':turnActions(t,index)
  return `<article class="assistant" data-turn="${esc(t.id)}" ${live?'id="live"':''}><img class="avatar" alt="Orchard AI" src="mark.svg"><div>${steps}${commandView(m.terminal,live)}<div class="markdown">${m.art?artView(m.art):answerHTML(t)}</div>${live&&!t.text?`<div class="progress">${esc(t.status)}</div>`:''}${live&&busy.proposal?'<button data-a="review" class="secondary">Rever pedido</button>':''}${m.stopped?'<div class="notice">Resposta interrompida.</div>':''}${m.error?`<div class="error">${esc(m.error)}</div>`:''}${(m.notes||[]).map(n=>`<div class="notice">${esc(n)}</div>`).join('')}${programReport(m)}${sourcesView(m)}${bookSources(m,t.id)}<div class="actions">${actions}</div></div></article>`
}
function goEnd(){
  scrolling=true
  thread.scrollTop=thread.scrollHeight
  $('#down').hidden=true
}
thread.onscroll=()=>{
  scrolling=thread.scrollHeight-thread.scrollTop-thread.clientHeight<70
  $('#down').hidden=scrolling
  smartSchedule()
}
// Os nós são as chaves fracas. Ao bloquear o cofre ou trocar de conversa,
// nenhuma lista paralela retém o histórico nem as imagens anteriores.
const visibleTurns=new WeakMap()
function actionState(t,index){
  return {turn:t,last:index===turns.length-1&&!busy,voice:speaking===t.id,
    webhook:!!state.prefs.webhook,starred:!!t.meta?.starred,label:modelLabel(t.meta?.model)}
}
function refreshActions(row,t,index,saved){
  if(t.role==='user')return
  const next=actionState(t,index)
  if(saved.last===next.last&&saved.voice===next.voice&&saved.webhook===next.webhook&&
      saved.starred===next.starred&&saved.label===next.label)return
  updateBlocks(row.querySelector('.actions'),fragment(turnActions(t,index)))
  visibleTurns.set(row,next)
}
function fragment(html){
  const template=document.createElement('template')
  template.innerHTML=html
  return template.content
}
// Atualiza apenas os blocos alterados da resposta em curso. Ao acrescentar
// texto, não substitui os nós com seleção, foco ou detalhes já abertos.
function updateBlocks(parent,source){
  let node=parent.firstChild
  for(const item of [...source.childNodes]){
    if(!node){parent.append(item);continue}
    if(node.isEqualNode(item)){node=node.nextSibling;continue}
    if(node.nodeType===3&&item.nodeType===3){
      if(item.data.startsWith(node.data))node.appendData(item.data.slice(node.length))
      else node.data=item.data
      node=node.nextSibling
      continue
    }
    const matches=n=>n.nodeName===item.nodeName&&n.nodeType===1&&
      n.getAttribute('class')===item.getAttribute('class')&&n.dataset.a===item.dataset.a
    let match=node
    while(match&&!matches(match))match=match.nextSibling
    if(!match){parent.insertBefore(item,node);continue}
    while(node!==match){const old=node;node=node.nextSibling;old.remove()}
    node=match.nextSibling
    if(match.localName==='details')item.open=match.open
    if(match.cloneNode(false).isEqualNode(item.cloneNode(false)))updateBlocks(match,item)
    else match.replaceWith(item)
  }
  while(node){const old=node;node=node.nextSibling;old.remove()}
}
function refreshLive(row,t,index){
  const next=fragment(turnHTML(t,index)).firstElementChild
  updateBlocks(row,next)
  if(!t.live){
    row.removeAttribute('id')
    row.dataset.turn=t.id
    visibleTurns.set(row,actionState(t,index))
  }
}
let paintTimer=null
function appendDelta(turn,text){
  turn.text+=text
  if(!current()||paintTimer!==null)return
  const paint=()=>{
    if(busy!==turn||!current())return
    paintTimer=null
    const el=$('#live .markdown')
    if(!el)return
    $('#live .progress')?.remove()
    updateBlocks(el,fragment(renderMarkdown(turn.text)))
    if(scrolling)goEnd()
    turn.nextPaint=performance.now()+(turn.text.length>16000?180:turn.text.length>4000?100:40)
  }
  const delay=(turn.nextPaint||0)-performance.now()
  if(delay>0)paintTimer=setTimeout(paint,delay)
  else paint()
}
function messages(bottom=false,completed=null){
  clearTimeout(paintTimer)
  paintTimer=null
  document.body.classList.toggle('empty',!cid)
  const list=$('#messages'), live=current()?busy:null
  const length=turns.length+(live?1:0)
  let row=list.firstElementChild, index=0
  const same=row&&visibleTurns.get(row)?.turn===(turns[0]||live)
  // O serviço devolve apenas as novas mensagens ao enviar. O prefixo
  // inalterado conserva os nós, incluindo o estado dos controlos nativos.
  for(;row&&index<length;index++){
    const t=turns[index]||live, saved=visibleTurns.get(row)
    if(t===completed&&row.id==='live')refreshLive(row,t,index)
    else if(saved?.turn!==t)break
    else if(t===live)refreshLive(row,t,index)
    else refreshActions(row,t,index,saved)
    row=row.nextElementSibling
  }
  let images=!!completed?.meta?.art
  if(row){
    images=true
    while(list.lastElementChild!==row)list.lastElementChild.remove()
    row.remove()
  }
  if(index<length){
    const added=turns.slice(index)
    if(live)added.push(live)
    const previous=list.lastElementChild
    list.insertAdjacentHTML('beforeend',added.map((t,i)=>turnHTML(t,index+i)).join(''))
    row=previous?previous.nextElementSibling:list.firstElementChild
    for(const t of added){
      if(t.meta?.art)images=true
      visibleTurns.set(row,actionState(t,index++))
      row=row.nextElementSibling
    }
  }
  if(images)watchImages()
  if(scrolling||bottom&&!same)goEnd()
}
function render(bottom=false,completed=null){
  if(typeof hubFile!=='undefined'&&hubFile&&hubFile.pid!==pid&&$('#workPane')){
    $('#workPane').remove();document.body.classList.remove('hasWork')
  }
  navigation();messages(bottom,completed);composer()
  if(bottom&&scrolling)goEnd()
}
async function openChat(id=null,folder=pid){
  if(sending)return
  if(mic)throw Error('Termina o ditado antes de mudar de conversa.')
  smartFlush()
  hidePopup()
  if(modal.open)modal.close()
  if(speaking){rpc('stopSpeak');speaking=null}
  const sequence=++gener
  const dest=id?chat(id).pid:folder
  let data=id?await rpc('turns',{cid:id}):[]
  if(sequence!==gener)return
  if(dest!==pid){agent=false;pid=dest;perform(()=>prefs({project:pid}))}
  cid=id;turns=data
  programmer=!!(project().folder&&(current()?busy.meta.programmer:turns.at(-1)?.meta.programmer))
  agent=programmer||!!(current()&&busy.meta.agent&&project().folder)
  if(programmer)draft().entry=''
  render(true);box.focus()
  if(current()&&busy.proposal)review()
}
async function attach(paths){
  const d=draft()
  if(!paths?.length)return
  const remaining=6-d.docs.length
  if(paths.length>remaining)showToast('Podes anexar até seis ficheiros por mensagem.')
  for(const path of paths.slice(0,remaining)){
    const f={name:path.split('/').pop()}
    d.docs.push(f)
    composer()
    perform(async()=>{
      try{
        const res=await rpc('attach',{path})
        if(d.gone||!d.docs.includes(f)){await rpc('discard',{doc:res.id});return}
        Object.assign(f,res)
      }catch(e){d.docs=d.docs.filter(v=>v!==f);throw Error(f.name+' — '+e.message)}
      finally{if(d===draft()){composer();box.focus()}}
    })
  }
}
async function send(retry=false,operation=''){
  if(busy||sending||mic)return
  const d=draft()
  if(!operation&&!retry&&(!d.text.trim()&&(programmer||d.entry||!d.docs.length)||d.docs.some(v=>!v.id)))return
  if(retry){
    const target=turns.at(-1), original=turns.at(-2)?.meta||target?.meta||{}
    const code=!!original.programmer, tools=code||!!original.agent
    if(programmer!==code||agent!==tools){
      const mode=code?'Programador':tools?'Agente':'Conversa'
      const scope=tools?'O modo '+mode+' pode consultar a pasta «'+project().folder+'». Continuas a confirmar as alterações.':'O pedido original foi feito sem acesso de Agente à pasta.'
      confirmAction('Repetir em '+mode+'?',scope+' A nova resposta vai substituir a anterior.','Repetir em '+mode,async()=>{
        if(busy||sending||target!==turns.at(-1))throw Error('A conversa mudou. Volta a abri-la.')
        modal.close()
        if(tools&&!project().folder)return projectDialog(pid,code?'programmer':true)
        programmer=code;agent=tools;composer()
        await send(true)
      })
      modal.querySelector('[data-a=close].secondary')?.focus()
      return
    }
  }
  if(programmer&&operation)throw Error('Sai do Programador para atuar na pasta original.')
  const programming=!operation&&programmer
  if(!state.prefs.autoModel&&state.catalog?.[state.prefs.model]?.engine==='LocalMaxxer'&&(agent||programming||operation||d.entry))
    throw Error('O LocalMaxxer é para texto em Conversa e na Mesa. Escolhe outro modelo para usar ferramentas.')
  if(programming&&!project().folder)return projectDialog(pid,'programmer')
  if(!project().folder&&!operation&&!retry&&(d.entry===RUN||(!d.entry&&/^\/(terminal|cmd|lixo|pasta|mover|copiar)\s/i.test(d.text.trim()))))return projectDialog(pid,'folder')
  const model=state.prefs.model, old=cid||'new'+pid
  const team=!operation&&!retry&&!agent&&!d.entry?d.team||null:null
  smartFlush()
  sending=true
  box.disabled=true
  try{
    const book=!retry&&!operation&&!agent&&!d.entry?d.book?.id:null
    const knownCount=turns.length-(retry?2:0)
    const knownLast=turns[knownCount-1]?.id||null
    const res=await rpc('send',{model,cid,pid,team,knownCount,knownLast,retryId:retry?turns.at(-1).id:null,book:book||null,useLibrary:!d.skipBooks,text:operation||d.text,entry:operation||programming?'':(d.entry||''),docs:retry||operation?[]:d.docs.map(f=>f.id),agent:agent||programming,programmer:programming,retry})
    if(!retry){
      drafts.delete(old)
      if(operation)drafts.set(res.cid,d)
    }
    state=res.state;cid=res.cid
    if(res.appendTurn){
      turns.length=knownCount
      turns.push(res.appendTurn)
    }else turns=res.turns
    busy={cid,live:true,text:'',status:'A iniciar…',meta:{model:res.model||model,selection:res.selection,agent:agent||programming,programmer:programming,steps:[]}}
    busy.meta.team=turns.at(-1)?.meta?.team
  }finally{sending=false;box.disabled=false;render(true);box.focus()}
}
async function stop(){
  if(!busy)return
  if(busy.proposal)return decide(false)
  await rpc('stop',{cid:busy.cid})
}
function receiveEvent(e){
  if(e.event==='mesa')return mesa.event(e)
  if(mesa.active()&&['drop','new','settings'].includes(e.event))return
  if(e.event==='backendError')mesa.close()
  if(smartEvent(e))return
  if(e.event==='guardianNotice'&&state)return guardianNotice(e)
  if(typeof accessEvent==='function')accessEvent(e)
  if(typeof hubEvent==='function'&&hubEvent(e))return
  if(e.event==='benchmarkProgress')return modelTests.progress(e)
  if(e.event==='modelManagerProgress')return modelManager.progress(e)
  if(e.event==='backendError'){modelTests.reset();modelManager.reset()}
  if(e.event==='backendError'&&state?.vault?.encrypted){showLock({available:true});return}
  if(e.event==='routineError'&&state){state.routines=null;routineBadge(null);showToast(e.error);return}
  if(e.event==='routine'){if(state)routineEvent(e);return}
  if(e.event==='backendError'){busy=null;sending=false;if(state)render();showToast(e.error);return}
  if(!state)return
  if(e.event==='notificationError'){
    const hint=$('#routinePermissionStatus')
    if(modal.open&&hint)hint.textContent=e.message
    else if(!modal.open)showToast(e.message)
    return
  }
  if(e.event==='openRoutines'||e.event==='showRoutineSettings'){
    if(!modal.open&&!document.querySelector('dialog[open]')&&!mic&&!busy?.proposal)
      perform(()=>openRoutines(e.event==='showRoutineSettings'?'settings':'unread'))
    return
  }
  if(e.event==='preload'){
    if(!state)return
    state.preparation=e.state==='ready'?null:e
    state.loaded=e.state==='ready'?e.model:null
    displayPreparation()
    if(e.state==='error'&&e.text&&!modal.open&&!busy)showToast(e.text)
    return
  }
  if(e.event==='idle'){
    if(state){state.loaded=null;state.preparation=null;displayPreparation()}
    return
  }
  if(e.event==='new'||e.event==='settings'){
    if(!modal.open&&!modelTests.visible()&&!modelManager.visible())perform(()=>action(e.event));return
  }
  if(e.event==='drop'){
    if(modal.open||modelTests.visible()||modelManager.visible())showToast('Fecha esta janela antes de anexar ficheiros.')
    else perform(()=>attach(e.paths))
    return
  }
  if(e.event==='speechEnded'){speaking=null;messages();return}
  if(!busy||busy.cid!==e.cid)return
  switch(e.event){
    case 'status':
      busy.status=e.text
      if(current()&&$('#live .progress'))$('#live .progress').textContent=e.text
      return
    case 'step':busy.meta.steps.push(e.text);busy.text='';break
    case 'replace':busy.text=e.text;break
    case 'delta':return appendDelta(busy,e.text)
    case 'working':
    case 'evidence':
      busy.proposal=null
      if(modal.open&&modal.dataset.kind==='review')modal.close()
      Object.assign(busy.meta,e.records)
      busy.status=e.text||'A preparar a resposta…'
      break
    case 'output':{
      const t=busy.meta.terminal
      if(t)t.output+=e.text
      const area=$('#live .output')
      if(current()&&area&&t){
        if(area.firstChild)area.firstChild.appendData(e.text)
        else area.textContent=t.output
        area.scrollTop=area.scrollHeight
        if(scrolling)goEnd()
      }
      return
    }
    case 'proposal':
      busy.text=''
      busy.proposal=e.proposal
      busy.status='A aguardar a tua confirmação'
      if(current()&&(!modal.open||modal.dataset.kind==='review'))review()
      break
    case 'end':
      const completed=current()?e.turn:null
      if(completed)turns.push(completed)
      if(modal.open&&modal.dataset.kind==='review')modal.close()
      const lastModel=e.turn.meta.model||busy.meta.model
      state.loaded='loaded' in e?e.loaded:(e.turn.meta.stopped||state.platform==='desktop'||lastModel?.startsWith('ollama:')?null:lastModel)
      if(!state.preparation||state.preparation.state!=='loading')state.preparation=null
      displayPreparation()
      if(busy.meta.programmer)perform(refreshRecovery)
      busy=null;render(false,completed)
      return
  }
  if(current()){
    const row=$('#live')
    if(!row||visibleTurns.get(row)?.turn!==busy)return messages()
    clearTimeout(paintTimer);paintTimer=null
    refreshLive(row,busy,turns.length)
    if(scrolling)goEnd()
  }
}
window.receive=e=>{
  if(e.event){receiveEvent(e);return}
  const p=pending.get(e.id)
  if(!p)return
  pending.delete(e.id)
  if(e.error)p.reject(Error(e.error));else p.resolve(e.result)
}


let menuAnchor=null
function hidePopup(restore=false){
  const anchor=menuAnchor
  menuAnchor=null
  anchor?.setAttribute('aria-expanded','false')
  popup.hidden=true
  popup.replaceChildren()
  if(restore===true)anchor?.focus({preventScroll:true})
}
function menuKey(e){
  if(e.isComposing||e.altKey||e.ctrlKey||e.metaKey)return false
  if(popup.hidden){
    if(['ArrowDown','ArrowUp'].includes(e.key)&&e.target.matches?.('button[aria-haspopup=menu]')){
      e.preventDefault()
      e.target.click()
      if(!popup.hidden&&e.key==='ArrowUp')popup.lastElementChild?.focus()
      return true
    }
    return false
  }
  if(e.key==='Escape'||e.key==='Tab'){
    if(e.key==='Escape')e.preventDefault()
    hidePopup(true)
    return true
  }
  if(!popup.contains(e.target))return false
  const items=Array.from(popup.children),i=items.indexOf(e.target),n=items.length
  const next={ArrowDown:(i+1)%n,ArrowUp:(i+n-1)%n,Home:0,End:n-1}[e.key]
  if(!items[next])return false
  e.preventDefault()
  items[next].focus()
  return true
}
function menu(anchor,items,above=false){
  hidePopup()
  menuAnchor=anchor
  anchor.setAttribute('aria-expanded','true')
  popup.setAttribute('aria-label',anchor.getAttribute('aria-label')||anchor.title||anchor.textContent)
  popup.innerHTML=items.map(([a,i,name,id='',info='',check=false])=>{
    const radio=['chatMode','agentMode','programMode','chooseAuto','chooseModel'].includes(a)
    const role=radio?'role="menuitemradio" aria-checked="'+check+'"':'role="menuitem"'
    return `<button tabindex="-1" ${role} data-a="${a}" data-id="${esc(id)}" class="${a==='delete'?'red':''}">${icon(i,16)}<span>${name}${info?`<small>${info}</small>`:''}</span>${check?icon('check',16):''}</button>`
  }).join('')
  popup.hidden=false
  const b=anchor.getBoundingClientRect(),h=popup.offsetHeight,w=popup.offsetWidth
  popup.style.left=Math.max(9,Math.min(innerWidth-w-12,b.left))+'px'
  const top=(above||b.bottom+h+10>innerHeight)?b.top-h-6:b.bottom+6
  popup.style.top=Math.max(9,Math.min(innerHeight-h-12,top))+'px'
  const active=popup.querySelector('[aria-checked=true]')||popup.firstElementChild
  active?.focus()
}
function dialog(title,content,kind='',wide=false){
  hidePopup()
  modal.className=wide?'wide':''
  modal.dataset.kind=kind
  modal.innerHTML=`<div class="dialogTitle"><h2>${esc(title)}</h2><button class="icon" data-a="close" title="Fechar">${icon('x')}</button></div>${content}<div id="err" role="alert"></div>`
  if(!modal.open)modal.showModal()
  modal.scrollTop=0
  modal.querySelector('[autofocus]')?.focus()
}
const bar=(a,title,del=false,extra='')=>`<div class="bar">${extra}<button class="secondary" data-a="close">Cancelar</button><button class="${del?'danger':'primary'}" data-a="${a}">${title}</button></div>`
let submitDialog=null
function form(title,content,fn,kind='',wide=false){
  submitDialog=fn
  dialog(title,content,kind,wide)
}
function confirmAction(title,text,label,fn,del=false){
  form(title,`<p>${esc(text)}</p>${bar('submit',label,del)}`,fn)
}
function projectDialog(id,activate=false){
  const p=id?project(id):{name:'',notes:'',folder:''}
  const fixed=p.folder&&state.chats.some(c=>c.pid===id)
  const del=id&&id!=='personal'?`<button class="icon red" title="Eliminar projeto" data-a="deleteProject" data-id="${id}">${icon('trash',17)}</button><div class="fill"></div>`:''
  const code=activate==='programmer'
  const help=code?'O Programador edita e testa numa cópia isolada, sem rede. Revê as diferenças e decide se as queres aplicar à pasta original.':
    'O Agente pode consultar esta pasta e propor edições. Cada gravação precisa da tua confirmação.'
  form(code?'Escolher pasta para o Programador':id?'Editar projeto':'Novo projeto',`
    <label for="pname">Nome</label>
    <input ${code?'':'autofocus'} id="pname" value="${esc(p.name)}" maxlength="48" placeholder="Ex. Viagens">
    <label for="folder">Pasta no Mac${activate?'':' · opcional'}</label>
    <div class="line"><input id="folder" readonly value="${esc(p.folder)}" placeholder="Sem pasta associada">${fixed?'<button class="secondary" data-a="clearFolder">Desassociar</button>':'<button class="secondary" data-a="folder" '+(code?'autofocus':'')+'>Escolher</button><button class="icon" data-a="clearFolder" title="Desassociar pasta">'+icon('x',15)+'</button>'}</div>
    <small>${fixed?'O histórico está associado a esta pasta. Para usar outra, cria um projeto.':help}</small>
    <label for="notes">Instruções do projeto</label><textarea rows="4" id="notes" placeholder="O que deve o Qwen ter em conta em todas as conversas deste projeto?" maxlength="1800">${esc(p.notes)}</textarea>
    ${bar('submit',code?'Associar e continuar':id?'Guardar':'Criar projeto',false,del)}`,async()=>{
      const folder=$('#folder').value
      if(activate&&!folder)throw Error('Escolhe a pasta de trabalho do projeto.')
      const res=await rpc('project',{pid:id||null,name:$('#pname').value,notes:$('#notes').value,folder})
      state=res;modal.close()
      if(res.prefs.project!==pid)await openChat(null,res.prefs.project)
      if(!folder)agent=programmer=false
      if(activate===true||activate==='programmer')return selectMode(activate==='programmer'?'programmer':'agent')
      render();box.focus()
      if(activate==='terminal')chooseEntry(RUN)
      if(activate==='files')fileDialog()
    },'project')
}
function review(){
  if(current()&&busy.proposal)reviewAction(busy.proposal)
}
async function decide(accept){
  if(!busy?.proposal||busy.deciding)return
  const turn=busy,proposal=turn.proposal
  turn.deciding=true
  try{
    await rpc('decide',{cid:turn.cid,token:proposal.token,accept})
    // O serviço pode já ter enviado a proposta de instalação, com outro token.
    if(busy===turn&&turn.proposal===proposal){
      if(modal.open&&modal.dataset.kind==='review')modal.close()
      turn.proposal=null
      if(current())messages()
    }
  }finally{turn.deciding=false}
}
async function toggleMic(){
  if(!mic){
    const job=mic={state:'starting',draft:draft()}
    composer()
    try{
      await rpc('record')
      job.state='recording'
      const start=Date.now()
      $('#recordTime').textContent='0 s'
      job.clock=setInterval(()=>{
        const n=Math.floor((Date.now()-start)/1000)
        $('#recordTime').textContent=n+' s'
        if(n>=25&&mic?.state==='recording')perform(toggleMic)
      },250)
    }catch(e){mic=null;throw e}
    finally{composer()}
  }else if(mic.state==='recording'){
    const job=mic
    clearInterval(job.clock)
    job.state='finishing';$('#recordTime').textContent='A transcrever…'
    composer()
    try{
      const text=await rpc('stopRecord')
      job.draft.text+=(job.draft.text?' ':'')+text
    }finally{mic=null;composer();box.focus()}
  }
}
function suggest(text){
  draft().entry=''
  if(!draft().text)draft().text=text
  composer();box.focus();box.setSelectionRange(box.value.length,box.value.length)
}
async function action(a,id,el){
  if(a.startsWith('vault'))return vaultAction(a,el)
  if(!state)return
  if(a.startsWith('smart'))return smartAction(a,id,el)
  if(a.startsWith('guardian'))return guardianAction(a)
  if(mic&&['new','settings','search','addProject','editProject','chatMenu','project','orchardProject','programMode'].includes(a))throw Error('Termina primeiro o ditado.')
  const findTurn=()=>turns.find(t=>t.id===id)
  const button=async(fn)=>{
    el.disabled=true
    try{await fn()}finally{el.disabled=false}
  }
  switch(a){
    case 'mesa':return mesa.open()
    case 'sidebar':return prefs({sidebar:!state.prefs.sidebar})
    case 'close':modal.close();box.focus();break
    case 'submit':return button(submitDialog)
    case 'new':
      if(!cid&&(draft().text.trim()||draft().docs.length||draft().book)&&!mic){
        confirmAction('Novo rascunho','Descartar a mensagem que ainda não enviaste?','Descartar',()=>{dropDraft('new'+pid);return openChat()})
      }else await openChat()
      break
    case 'openWork':return hubOpenEditor(findTurn().text)
    case 'center':return orchardCenter()
    case 'settings':settings();break
    case 'search':return showSearch()
    case 'searchBooks':return openBookshelf($('#query').value)
    case 'clearBook':delete draft().book;draft().skipBooks=true;composer();box.focus();break
    case 'useBooks':draft().skipBooks=!draft().skipBooks;composer();box.focus();break
    case 'archives':return showSearch(true)
    case 'remember':return memoryDialog(findTurn().text)
    case 'memories':return memoryDialog()
    case 'tools':return toolsMenu(el)
    case 'settingsTab':return settingsTab(id)
    case 'unload':
      await rpc('unload')
      state.loaded=null;state.preparation=null;displayPreparation()
      el.textContent='Pedido enviado'
      break
    case 'addProject':projectDialog(null);break
    case 'project':await openChat(null,id);break
    case 'chat':await openChat(id);break
    case 'editProject':projectDialog(id||pid);break
    case 'folder':{
      const folder=await rpc('pickFolder')
      if(folder&&$('#folder'))$('#folder').value=folder
      break
    }
    case 'clearFolder':
      $('#folder').value=''
      if(el.classList.contains('secondary')){
        el.disabled=true
        el.closest('.line').nextElementSibling.textContent='Guarda para retirar o acesso à pasta. O histórico mantém-se neste projeto.'
      }
      break
    case 'deleteProject':
      confirmAction('Eliminar projeto?',`O projeto «${project(id).name}» e as respetivas conversas, imagens, anexos, automatizações, biblioteca e memórias de projeto serão apagados. Os ficheiros da pasta ficam no Mac.`, 'Eliminar',async()=>{
        const chats=state.chats.filter(c=>c.pid===id)
        state=await rpc('deleteProject',{pid:id})
        chats.forEach(c=>dropDraft(c.id));dropDraft('new'+id)
        modal.close()
        if(id===pid)await openChat(null,state.prefs.project)
        else navigation()
      },true);break
    case 'chatMenu':
      return chatOptions(el,id||cid)
    case 'rename':
      form('Mudar nome',`<input autofocus id="name" value="${esc(chat(id).title)}" maxlength="110">${bar('submit','Guardar')}`,async()=>{
        state=await rpc('rename',{cid:id,title:$('#name').value});modal.close();navigation()
      });$('#name').select();break
    case 'delete':
      confirmAction('Apagar conversa?',`A conversa «${chat(id).title}», os anexos e as imagens criadas nesta conversa serão apagados.`, 'Apagar',async()=>{
        state=await rpc('delete',{cid:id});dropDraft(id);modal.close()
        if(id===cid)await openChat()
        else navigation()
      },true);break
    case 'model':return modelMenu(el)
    case 'chooseAuto':await prefs({autoModel:true});composer();box.focus();break
    case 'modelManager':return modelManager.open()
    case 'modelTests':return modelTests.open()
    case 'chooseModel':await prefs({model:id});composer();box.focus();break
    case 'programCheck':
      if(!programmer||busy||sending||draft().text.trim()||draft().docs.length)return
      draft().text=project().folder===state.orchardSource?'/compilar':'/testar'
      return send()
    case 'programModel':return button(async()=>{await prefs({model:'9'});composer();box.focus()})
    case 'thinking':
      await prefs({thinking:!state.prefs.thinking})
      composer();box.focus();break
    case 'tryMode':
      if(id&&id===suggestedMode(draft()))return selectMode(id)
      break
    case 'dismissMode':
      draft().ignoreMode=true
      showModeSuggestion(draft())
      box.focus()
      break
    case 'mode':return modeMenu(el)
    case 'chatMode':return selectMode('chat')
    case 'agentMode':return selectMode('agent')
    case 'programMode':return selectMode('programmer')
    case 'orchardProject':return chooseOrchard()
    case 'restoreCode':
    case 'restoreApp':return confirmRecovery(a)
    case 'recover':return button(()=>restoreVersion(id))
    case 'web':return chooseEntry(WEB)
    case 'terminal':return chooseEntry(RUN)
    case 'files':return fileDialog()
    case 'pickWeb':return chooseEntry(WEB)
    case 'pickTerminal':return chooseEntry(RUN)
    case 'copyOutput':await rpc('copy',{text:el.closest('.console').querySelector('.output').textContent});showToast('Saída copiada');break
    case 'visit':{
      const owner=el.closest('.assistant')
      const row=owner.id==='live'?busy:turns.find(t=>t.id===owner.dataset.turn)
      const src=row?.meta?.sources?.[Number(id)]
      if(src)await rpc('openSource',{url:src.url})
      break
    }
    case 'attach':return attach(await rpc('pickFiles'))
    case 'remove':{
      const f=draft().docs.splice(Number(id),1)[0];composer()
      if(f?.id)await rpc('discard',{doc:f.id})
      break
    }
    case 'summary':
      await attach(await rpc('pickFiles'))
      if(draft().docs.length)suggest('Resume o documento e destaca os pontos principais.')
      break
    case 'write':suggest('Ajuda-me a escrever um email sobre ');break
    case 'code':suggest('Explica como funciona este código e sugere melhorias.\n');break
    case 'feature':suggest('Implementa esta funcionalidade e acrescenta testes para o novo comportamento.\n');break
    case 'fix':suggest('Investiga e corrige o erro que ocorre quando ');break
    case 'tests':suggest('Adiciona testes que cubram os casos normais e os limites de ');break
    case 'mic':return toggleMic()
    case 'send':if(current())return stop();return send()
    case 'retry':return send(true)
    case 'ongoing':return openChat(busy.cid)
    case 'down':goEnd();break
    case 'review':review();break
    case 'approve':return button(()=>decide(true))
    case 'decline':return button(()=>decide(false))
    case 'copyCode':
    case 'copy':await rpc('copy',{text:a==='copy'?findTurn().text:el.closest('.codehead').nextElementSibling.textContent});showToast('Copiado');break
    case 'speak':
      if(speaking===id){await rpc('stopSpeak');speaking=null}
      else{await rpc('speak',{text:el.closest('.assistant').querySelector('.markdown').innerText});speaking=id}
      messages();break
    case 'automate':{
      const hook=state.prefs.webhook
      form('Enviar ao n8n?',`<p>O fluxo em <b>127.0.0.1:5678${esc(hook)}</b> receberá o texto abaixo. Confirma o destino e as ações do fluxo antes de enviar.</p><pre class="review">${esc(findTurn().text)}</pre>${bar('submit','Enviar ao n8n')}`,async()=>{
        await rpc('automate',{mid:id,hook});modal.close();showToast('Resposta entregue ao n8n local.')
      },'automation',true)
      break
    }
    default:
      if(a.startsWith('book'))return bookAction(a,id,el)
      if(a.startsWith('routine'))return routineAction(a,id,el)
      if(a.startsWith('lib'))return libraryAction(a,id,el)
      return studioAction(a,id,el)
  }
}
box.oninput=()=>{
  draft().text=box.value;composer()
  if(scrolling)goEnd()
}
box.onkeydown=e=>{
  if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){
    e.preventDefault();perform(()=>send())
  }
}
document.onkeydown=e=>{
  if(mesa.active())return
  if(!state){
    if(e.key==='Enter'&&e.target.id==='vaultPass'&&(e.isTrusted||window.webkit.messageHandlers.test))
      perform(()=>vaultAction('vaultUnlock'))
    return
  }
  if(!modal.open&&menuKey(e))return
  if(modal.open&&modal.dataset.kind==='vault'){
    if(vaultBusy){e.preventDefault();return}
    if(e.key==='Enter'){e.preventDefault();return}
  }
  if(!modal.open&&state.vault?.encrypted&&e.metaKey&&e.shiftKey&&e.key.toLowerCase()==='l'){
    e.preventDefault()
    if(e.isTrusted||window.webkit.messageHandlers.test)perform(()=>vaultAction('vaultLock'))
    return
  }
  if(e.key==='Escape'){
    if(!popup.hidden){hidePopup(true);return}
    if(modal.open){
      if(modal.dataset.kind==='creating'){e.preventDefault();perform(cancelCreation)}
      return
    }
    if(!busy&&draft().entry){chooseEntry('');return}
    if(mic?.state==='recording')perform(toggleMic)
    else if(current())perform(stop)
  }
  if(modal.open){
    if(e.key==='Enter'&&e.target.tagName==='INPUT'){
      e.preventDefault()
      modal.querySelector('#results button,button[data-a=submit]')?.click()
    }
    return
  }
  if(e.metaKey&&['k','o','b'].includes(e.key.toLowerCase())){
    e.preventDefault();perform(()=>action(({k:'search',o:'attach',b:'sidebar'})[e.key.toLowerCase()]))
  }
}
document.addEventListener('focusin',e=>{
  if(!popup.hidden&&!popup.contains(e.target)&&menuAnchor!==e.target)hidePopup()
})
document.onmousedown=e=>{
  if(!popup.contains(e.target))hidePopup()
  if(e.button===0&&e.target.closest('.dragbar')&&!e.target.closest('button'))post({action:'drag'})
}
document.onclick=e=>{
  const el=e.target.closest('button[data-a]')
  if(!el||el.disabled)return
  if((['approve','visit','recover','bookImport','bookDelete','bookToggle','bookAsk'].includes(el.dataset.a)||/^(routine|vault)/.test(el.dataset.a))&&!e.isTrusted&&!window.webkit.messageHandlers.test)return
  if(popup.contains(el))hidePopup(true)
  perform(()=>action(el.dataset.a,el.dataset.id,el))
}
window.onresize=()=>{hidePopup();if(state)fit()}
window.onblur=hidePopup
$$('[data-i]').forEach(i=>i.innerHTML=icon(i.dataset.i))
perform(async()=>{
  const initial=await rpc('init',{newWindow:true})
  if(initial.vault?.locked)showLock(initial.vault)
  else await enterOrchard(initial)
})

