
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
  document.documentElement.dataset.theme=theme==='system'?(dark.matches?'dark':'light'):theme
}
dark.onchange=()=>state&&applyTheme()
async function prefs(fields){
  state.prefs=await rpc('prefs',{prefs:fields})
  applyTheme()
  navigation()
}
function navigation(){
  const p=project(), c=chat()
  document.body.classList.toggle('collapsed',!state.prefs.sidebar)
  $('#projects').innerHTML=state.projects.map(row=>`<div class="row ${row.id===pid?'active':''}"><button data-a="project" data-id="${row.id}" title="${esc(row.folder||row.name)}">${icon('folder',17)}<span class="ell">${esc(row.name)}</span></button><button data-a="editProject" data-id="${row.id}" title="Editar projeto" class="icon">${icon('more',16)}</button></div>`).join('')
  const entries=state.chats.filter(c=>c.pid===pid)
  $('#chats').innerHTML=entries.map(row=>`<div class="row ${row.id===cid?'active':''}"><button data-a="chat" data-id="${row.id}" title="${esc(row.title)}">${busy?.cid===row.id?'<i class="spinner"></i>':''}<span class="ell">${esc(row.title)}</span></button><button data-a="chatMenu" data-id="${row.id}" title="Opções da conversa" class="icon">${icon('more',16)}</button></div>`).join('')||'<div class="placeholder">As conversas deste projeto ficam guardadas aqui.</div>'
  $('#crumb').innerHTML=icon('folder',16)+`<span class="ell">${esc(p.name)}</span>`
  $('#chatTitle').textContent=c?.title||'Nova conversa'
  $('#chatMenu').hidden=!c
  const model=$('#model'), id=state.prefs.model
  const label=state.models.length?modelLabel(id):'Sem modelos'
  model.innerHTML=icon('cpu',16)+`<span class="ell">${esc(label)}</span>`+icon('chev',14)
  model.title=state.models.length?[label,modelDetail(id)].filter(Boolean).join(' · '):'Nenhum modelo instalado'
  model.disabled=!!busy||sending||!state.models.length
}
function fit(){
  box.style.height='0px'
  box.style.height=box.scrollHeight+'px'
  $('main').classList.toggle('tall',box.scrollHeight>132||!!draft()?.docs.length)
}
function composer(){
  const d=draft()
  $('#attachments').innerHTML=d.docs.map((f,i)=>`<span class="file" title="${esc(f.name)}">${f.id?icon('doc',15):'<i class="spinner"></i>'}<span class="ell">${esc(f.name)}</span><button class="icon" title="Remover" data-a="remove" data-id="${i}">${icon('x',15)}</button></span>`).join('')
  $('#mode').classList.toggle('agent',agent)
  $('#mode').innerHTML=icon(programmer?'code':agent?'agent':'chat',16)+(programmer?'Programador':agent?'Agente':'Conversa')+icon('chev',13)
  $('#hint').innerHTML=`<span class="local"></span>`+(agent?'Agente · Confirma cada alteração antes de gravar':'A correr neste Mac')
  toolState(d)
  programmerState()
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
  fit()
}
function renderMarkdown(text){
  return md.render(text).replace(/<pre><code( class="language-([^"]+)")?>/g,(_,cl,lang)=>`<div class="codehead">${lang||'Código'}<button data-a="copyCode" class="icon" title="Copiar código">${icon('copy',15)}</button></div><pre><code>`)
}
function turnHTML(t,index){
  const m=t.meta||{}
  if(t.role==='user'){
    return `<article class="user"><div class="docs">${(m.docs||[]).map(d=>`<span class="file" title="${d.chars} caracteres">${icon('doc',15)}<span class="ell">${esc(d.name)}</span></span>`).join('')}</div><div class="bubble">${esc(t.text)}</div></article>`
  }
  const live=!!t.live
  const tool=(a,i,label,cls='')=>`<button title="${label}" class="icon ${cls}" data-a="${a}" data-id="${t.id}">${icon(i,16)}</button>`
  const steps=m.steps?.length?`<details class="steps"><summary>${m.steps.length===1?'1 operação':m.steps.length+' operações'}</summary>${m.steps.map(s=>`<p>${esc(s)}</p>`).join('')}</details>`:''
  let actions=''
  if(!live){
    const voice=speaking===t.id
    if(t.text)actions+=tool('copy','copy','Copiar resposta')+tool('speak',voice?'stop':'audio',voice?'Parar leitura':'Ouvir resposta',voice?'playing':'')
    if(index===turns.length-1&&!m.written&&!m.installed&&!m.terminal&&!busy)actions+=tool('retry','retry','Gerar de novo')
    if(t.text&&state.prefs.webhook)actions+=tool('automate','n8n','Enviar para o n8n')
    const thought=m.thoughtSeconds==null?'':' · Raciocinou '+(m.thoughtSeconds<1?'menos de 1':Math.round(m.thoughtSeconds))+' s'
    actions+=`<span class="metrics" title="${Number(m.tokens||0)} tokens">${esc(modelLabel(m.model))}${thought}${m.tps?' · '+Number(m.tps).toLocaleString('pt-PT')+' tokens/s':''}</span>`
  }
  return `<article class="assistant" data-turn="${esc(t.id)}" ${live?'id="live"':''}><img class="avatar" alt="Orchard AI" src="mark.svg"><div>${steps}${commandView(m.terminal,live)}<div class="markdown">${renderMarkdown(t.text)}</div>${live&&!t.text?`<div class="progress">${esc(t.status)}</div>`:''}${live&&busy.proposal?'<button data-a="review" class="secondary">Rever pedido</button>':''}${m.stopped?'<div class="notice">Resposta interrompida.</div>':''}${m.error?`<div class="error">${esc(m.error)}</div>`:''}${(m.notes||[]).map(n=>`<div class="notice">${esc(n)}</div>`).join('')}${programReport(m)}${sourcesView(m)}<div class="actions">${actions}</div></div></article>`
}
function goEnd(){
  scrolling=true
  thread.scrollTop=thread.scrollHeight
  $('#down').hidden=true
}
thread.onscroll=()=>{
  scrolling=thread.scrollHeight-thread.scrollTop-thread.clientHeight<70
  $('#down').hidden=scrolling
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
    el.innerHTML=renderMarkdown(turn.text)
    if(scrolling)goEnd()
    turn.nextPaint=performance.now()+(turn.text.length>16000?180:turn.text.length>4000?100:40)
  }
  const delay=(turn.nextPaint||0)-performance.now()
  if(delay>0)paintTimer=setTimeout(paint,delay)
  else paint()
}
function messages(bottom=false){
  clearTimeout(paintTimer)
  paintTimer=null
  document.body.classList.toggle('empty',!cid)
  $('#messages').innerHTML=turns.map(turnHTML).join('')+(current()?turnHTML(busy):'')
  if(bottom||scrolling)goEnd()
}
function render(bottom=false){
  navigation();messages(bottom);composer()
  if(bottom)goEnd()
}
async function openChat(id=null,folder=pid){
  if(sending)return
  if(mic)throw Error('Termina o ditado antes de mudar de conversa.')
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
  const programming=!operation&&(retry?!!turns.at(-1)?.meta.programmer:programmer)
  if(programming&&!project().folder)return projectDialog(pid,'programmer')
  if(!project().folder&&!operation&&!retry&&(d.entry===RUN||(!d.entry&&/^\/(terminal|cmd|lixo|pasta|mover|copiar)\s/i.test(d.text.trim()))))return projectDialog(pid,'folder')
  const model=state.prefs.model, old=cid||'new'+pid
  sending=true
  box.disabled=true
  try{
    const res=await rpc('send',{model,cid,pid,text:operation||d.text,entry:operation||programming?'':(d.entry||''),docs:retry||operation?[]:d.docs.map(f=>f.id),agent:agent||programming,programmer:programming,retry})
    if(!retry){
      drafts.delete(old)
      if(operation)drafts.set(res.cid,d)
    }
    state=res.state;cid=res.cid;turns=res.turns
    busy={cid,live:true,text:'',status:'A iniciar…',meta:{model,agent:agent||programming,programmer:programming,steps:[]}}
  }finally{sending=false;box.disabled=false;render(true);box.focus()}
}
async function stop(){
  if(!busy)return
  if(busy.proposal)return decide(false)
  await rpc('stop',{cid:busy.cid})
}
function receiveEvent(e){
  if(e.event==='backendError'){busy=null;sending=false;if(state)render();showToast(e.error);return}
  if(!state)return
  if(e.event==='idle'){state.loaded=null;return}
  if(e.event==='new'||e.event==='settings'){
    if(!modal.open)perform(()=>action(e.event));return
  }
  if(e.event==='drop'){
    if(modal.open)showToast('Fecha esta janela antes de anexar ficheiros.')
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
        area.textContent=t.output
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
      if(current())turns.push(e.turn)
      if(modal.open&&modal.dataset.kind==='review')modal.close()
      state.loaded=e.turn.meta.stopped?null:busy.meta.model
      if(busy.meta.programmer)perform(refreshRecovery)
      busy=null;render()
      return
  }
  if(current())messages()
}
window.receive=e=>{
  if(e.event){receiveEvent(e);return}
  const p=pending.get(e.id)
  if(!p)return
  pending.delete(e.id)
  if(e.error)p.reject(Error(e.error));else p.resolve(e.result)
}


function hidePopup(){popup.hidden=true;popup.innerHTML=''}
function menu(anchor,items,above=false){
  popup.innerHTML=items.map(([a,i,name,id='',info='',check=false])=>`<button data-a="${a}" data-id="${esc(id)}" class="${a==='delete'?'red':''}">${icon(i,16)}<span>${name}${info?`<small>${info}</small>`:''}</span>${check?icon('check',16):''}</button>`).join('')
  popup.hidden=false
  const b=anchor.getBoundingClientRect(),h=popup.offsetHeight,w=popup.offsetWidth
  popup.style.left=Math.max(9,Math.min(innerWidth-w-12,b.left))+'px'
  popup.style.top=Math.max(9,Math.min(innerHeight-h-12,(above||b.bottom+h+10>innerHeight)?b.top-h-6:b.bottom+6))+'px'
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
  form(id?'Editar projeto':'Novo projeto',`
    <label for="pname">Nome</label>
    <input autofocus id="pname" value="${esc(p.name)}" maxlength="48" placeholder="Ex. Viagens">
    <label for="folder">Pasta no Mac${activate?'':' · opcional'}</label>
    <div class="line"><input id="folder" readonly value="${esc(p.folder)}" placeholder="Sem pasta associada">${fixed?'<button class="secondary" data-a="clearFolder">Desassociar</button>':'<button class="secondary" data-a="folder">Escolher</button><button class="icon" data-a="clearFolder" title="Desassociar pasta">'+icon('x',15)+'</button>'}</div>
    <small>${fixed?'O histórico está associado a esta pasta. Para usar outra, cria um projeto.':'O Agente pode consultar esta pasta e propor edições. Cada gravação precisa da tua confirmação.'}</small>
    <label for="notes">Instruções do projeto</label><textarea rows="4" id="notes" placeholder="O que deve o Qwen ter em conta em todas as conversas deste projeto?" maxlength="1800">${esc(p.notes)}</textarea>
    ${bar('submit',id?'Guardar':'Criar projeto',false,del)}`,async()=>{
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
function settings(){
  const p=state.prefs
  form('Definições',`
    <div class="line">
      <div class="fill modelField"><label for="pmodel">Modelo local</label><select id="pmodel" aria-describedby="modelDetail" ${state.models.length?'':'disabled'}>${state.models.map(m=>`<option value="${esc(m)}" ${m===p.model?'selected':''}>${esc(modelLabel(m))}</option>`).join('')||'<option value="">Sem modelos</option>'}</select></div>
      <div class="fill"><label for="theme">Aspeto</label><select id="theme">${[['system','Sistema'],['light','Claro'],['dark','Escuro']].map(([id,t])=>`<option value="${id}" ${p.theme===id?'selected':''}>${t}</option>`).join('')}</select></div>
    </div>
    <small id="modelDetail"></small>
    <label for="instructions">Instruções pessoais</label><textarea id="instructions" maxlength="1600" rows="3" placeholder="Ex. Responde em português europeu e usa exemplos curtos.">${esc(p.instructions)}</textarea>
    <small>Aplicam-se a todas as conversas neste Mac.</small>
    <label for="hook">Automatização local com n8n · opcional</label>
    <input id="hook" maxlength="230" placeholder="/webhook/orchard" value="${esc(p.webhook)}">
    <small>Apenas o caminho do fluxo na porta 5678. Cada envio requer confirmação. Deixa vazio para desativar.</small>
    <label>Dados e memória</label>
    <small>O histórico e o texto dos anexos ficam em ~/Library/Application Support/Orchard AI. O modelo é libertado após 5 minutos de inatividade.</small>
    ${recoverySettings()}
    ${bar('submit','Guardar',false,'<button data-a="unload" class="secondary" '+(busy?'disabled':'')+'>Libertar memória</button><div class="fill"></div>')}`,
    async()=>{
      const fields={theme:$('#theme').value,webhook:$('#hook').value,instructions:$('#instructions').value}
      if(!$('#pmodel').disabled)fields.model=$('#pmodel').value
      await prefs(fields)
      modal.close();render();box.focus()
    },'settings')
  const selector=$('#pmodel')
  selector.onchange=()=>{$('#modelDetail').textContent=modelDetail(selector.value)}
  selector.onchange()
}
function search(){
  dialog('Pesquisar conversas','<input autofocus id="query" placeholder="Pesquisar em todos os projetos…" maxlength="250"><div id="results"></div>','search')
  const field=$('#query')
  async function find(){
    const query=field.value
    const list=await rpc('search',{query})
    if(!field.isConnected||query!==field.value)return
    $('#results').innerHTML=list.map(c=>`<button class="result" data-a="chat" data-id="${c.id}">${icon('chat',17)}<span>${esc(c.title)}<small>${esc(project(c.pid).name)}</small></span></button>`).join('')||'<div class="placeholder">Não há conversas para mostrar.</div>'
  }
  field.oninput=()=>perform(find); perform(find)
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
  if(!state)return
  if(mic&&['new','settings','search','addProject','editProject','chatMenu','project','orchardProject','programMode'].includes(a))throw Error('Termina primeiro o ditado.')
  const findTurn=()=>turns.find(t=>t.id===id)
  const button=async(fn)=>{
    el.disabled=true
    try{await fn()}finally{el.disabled=false}
  }
  switch(a){
    case 'sidebar':return prefs({sidebar:!state.prefs.sidebar})
    case 'close':modal.close();box.focus();break
    case 'submit':return button(submitDialog)
    case 'new':
      if(!cid&&(draft().text.trim()||draft().docs.length)&&!mic){
        confirmAction('Novo rascunho','Descartar a mensagem que ainda não enviaste?','Descartar',()=>{dropDraft('new'+pid);return openChat()})
      }else await openChat()
      break
    case 'settings':settings();break
    case 'search':search();break
    case 'unload':await rpc('unload');state.loaded=null;el.disabled=true;el.textContent='Memória livre';break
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
      confirmAction('Eliminar projeto?',`O projeto «${project(id).name}» e todo o seu histórico serão apagados. Os ficheiros da pasta ficam no Mac.`, 'Eliminar',async()=>{
        const chats=state.chats.filter(c=>c.pid===id)
        state=await rpc('deleteProject',{pid:id})
        chats.forEach(c=>dropDraft(c.id));dropDraft('new'+id)
        modal.close()
        if(id===pid)await openChat(null,state.prefs.project)
        else navigation()
      },true);break
    case 'chatMenu':
      menu(el,[['rename','new','Mudar nome',id||cid],['delete','trash','Apagar conversa',id||cid]]);break
    case 'rename':
      form('Mudar nome',`<input autofocus id="name" value="${esc(chat(id).title)}" maxlength="110">${bar('submit','Guardar')}`,async()=>{
        state=await rpc('rename',{cid:id,title:$('#name').value});modal.close();navigation()
      });$('#name').select();break
    case 'delete':
      confirmAction('Apagar conversa?',`A conversa «${chat(id).title}» e os respetivos anexos serão apagados do histórico.`, 'Apagar',async()=>{
        state=await rpc('delete',{cid:id});dropDraft(id);modal.close()
        if(id===cid)await openChat()
        else navigation()
      },true);break
    case 'model':
      menu(el,state.models.map(m=>['chooseModel','cpu',esc(modelLabel(m)),m,esc(modelDetail(m)),state.prefs.model===m]));break
    case 'chooseModel':await prefs({model:id});composer();box.focus();break
    case 'programCheck':
      if(!programmer||busy||sending||draft().text.trim()||draft().docs.length)return
      draft().text=project().folder===state.orchardSource?'/compilar':'/testar'
      return send()
    case 'programModel':return button(async()=>{await prefs({model:'9'});composer();box.focus()})
    case 'thinking':
      await prefs({thinking:!state.prefs.thinking})
      composer();box.focus();break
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
  if(e.key==='Escape'){
    if(!popup.hidden){hidePopup();return}
    if(modal.open)return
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
document.onmousedown=e=>{
  if(!popup.contains(e.target))hidePopup()
  if(e.button===0&&e.target.closest('.dragbar')&&!e.target.closest('button'))post({action:'drag'})
}
document.onclick=e=>{
  const el=e.target.closest('button[data-a]')
  if(!el||el.disabled)return
  if(['approve','visit','recover'].includes(el.dataset.a)&&!e.isTrusted&&!window.webkit.messageHandlers.test)return
  if(popup.contains(el))hidePopup()
  perform(()=>action(el.dataset.a,el.dataset.id,el))
}
window.onresize=()=>{hidePopup();if(state)fit()}
window.onblur=hidePopup
$$('[data-i]').forEach(i=>i.innerHTML=icon(i.dataset.i))
perform(async()=>{
  state=await rpc('init',{newWindow:true})
  pid=state.prefs.project
  applyTheme()
  render(true);box.focus()
  await rpc('healthy')
  if(!state.models.length)showToast('Não encontrei os modelos locais. Verifica a pasta dos modelos Qwen.')
})

