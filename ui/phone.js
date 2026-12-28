'use strict'
const get=id=>document.getElementById(id)
// This isolated page has no access to the desktop preferences or browser storage.
let useEnglish=!/^pt(?:-|$)/i.test(navigator.language)
const uiText=(pt,en)=>useEnglish?en:pt
function pairingLanguage(){
  document.documentElement.lang=uiText('pt-PT','en')
  get('language').lang=uiText('en','pt-PT')
  get('language').textContent=uiText('English','Português')
  get('leave').textContent=uiText('Sair','Disconnect')
  document.querySelector('#pair h1').textContent=uiText('Ligar ao computador','Connect to your computer')
  document.querySelector('#pair p').textContent=uiText(
    'Confirma o endereço e o certificado no Orchard. Introduz o código de utilização única apresentado no computador.',
    'Verify the address and certificate in Orchard. Enter the one-time code shown on your computer.')
  get('code').setAttribute('aria-label',uiText('Código de ligação','Pairing code'))
  get('start').textContent=uiText('Emparelhar','Pair')
  get('question').placeholder=uiText('Mensagem para o modelo local','Message for the local model')
  get('send').textContent=uiText('Enviar','Send')
  get('alerts').textContent=alerts?uiText('Desativar avisos','Turn off notifications'):
    uiText('Avisar enquanto esta página estiver aberta','Notify me while this page is open')
  document.querySelector('footer').textContent=uiText(
    'Sessão privada por projeto · Ao recarregar ou sair, volta a emparelhar no computador.',
    'Private project session · Pair again on your computer after reloading or disconnecting.')
}
let session='', info={}, view='', previous='', alerts=false, book=null, page=0, polling=false
let generation=0, failures=0, expiry
pairingLanguage()
get('language').onclick=()=>{
  if(session||get('start').disabled)return
  useEnglish=!useEnglish
  get('error').textContent=''
  pairingLanguage()
}
function button(label,fn){
  const b=document.createElement('button')
  b.textContent=label
  b.onclick=async()=>{b.disabled=true;try{await fn()}catch(err){problem(err)}finally{b.disabled=false}}
  return b
}
function row(text,kind=''){
  const article=document.createElement('article')
  article.textContent=text
  article.className=kind
  return article
}
function problem(e){get('error').textContent=e.message||uiText('Sem ligação ao Orchard.','Cannot reach Orchard.')}
function clear(){
  ++generation
  clearTimeout(expiry)
  failures=0
  session='';info={};previous='';book=null;view=''
  for(const name of ['turns','list','excerpt','activity','project','nav','approve'])get(name).replaceChildren()
  get('code').value=get('question').value=''
  get('pair').hidden=false
  get('workspace').hidden=get('leave').hidden=true
}
async function request(op,fields={}){
  const token=session, seq=generation
  const response=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},
    body:JSON.stringify({op,...fields}),cache:'no-store',credentials:'omit',redirect:'error',signal:AbortSignal.timeout(14000)})
  if(seq!==generation||session!==token)throw Error(uiText('A ligação mudou.','The connection changed.'))
  if(response.status===403){clear();throw Error(uiText('Código incorreto ou sessão expirada. Confirma a ligação no computador.','Incorrect code or expired session. Check the connection on your computer.'))}
  if(response.status===429)throw Object.assign(Error(uiText('Muitos pedidos. Aguarda alguns segundos.','Too many requests. Wait a few seconds.')),{limited:true})
  if(!response.ok)throw Error(uiText('O Orchard está ocupado. Tenta novamente.','Orchard is busy. Try again.'))
  const result=await response.json()
  if(seq!==generation||session!==token)throw Error(uiText('A ligação mudou.','The connection changed.'))
  if(result.error)throw Error(result.error)
  get('error').textContent=''
  return result
}
function tab(name){
  view=name
  for(const key of ['chat','books','agents','approve'])get(key).hidden=name!==key
  for(const link of get('nav').children)link.classList.toggle('active',link.dataset.key===name)
}
async function openBook(target,n){
  const chunk=await request('document',{id:target.id,part:n})
  book=target;page=n
  get('excerpt').replaceChildren(row(target.name+' · '+(n+1)+' / '+target.parts+(chunk.page?uiText(' · Pág. ',' · p. ')+chunk.page:'')),row(chunk.text))
  if(n>0)get('excerpt').append(button(uiText('Anterior','Previous'),()=>openBook(target,n-1)))
  if(n+1<target.parts)get('excerpt').append(button(uiText('Seguinte','Next'),()=>openBook(target,n+1)))
}
async function update(){
  if(!session||polling)return
  const seq=generation
  polling=true
  try{
    try{info=await request('status')}
    catch(e){
      if(seq!==generation||e.limited)throw e
      get('workspace').hidden=true
      if(++failures>=3){
        clear()
        throw Error(uiText('Ligação perdida. Confirma a sessão no computador e volta a emparelhar.','Connection lost. Check the session on your computer and pair again.'))
      }
      throw Error(uiText('Sem ligação ao Orchard. A tentar restabelecer a ligação…','Cannot reach Orchard. Reconnecting…'))
    }
    failures=0
    clearTimeout(expiry)
    expiry=setTimeout(()=>{
      if(seq!==generation)return
      clear()
      problem(Error(uiText('A sessão expirou. Confirma a ligação no computador.','Session expired. Check the connection on your computer.')))
    },(info.expires+1)*1000)
    get('workspace').hidden=false
    get('project').textContent=info.project+' · '+Math.ceil(info.expires/60)+uiText(' min restantes',' min left')
    if(!view){
      const labels={chat:uiText('Conversa','Chat'),books:uiText('Documentos','Documents'),agents:uiText('Automatizações','Automations'),approve:uiText('Aprovações','Approvals')}
      for(const key of Object.keys(labels).filter(k=>info.caps.includes(k))){
        const a=button(labels[key],()=>tab(key));a.dataset.key=key;get('nav').append(a)
      }
      tab(get('nav').firstChild.dataset.key)
    }
    const last=JSON.stringify({...info,expires:0})
    if(previous===last)return
    const old=previous?JSON.parse(previous):{}
    previous=last
    const bottom=document.documentElement.scrollHeight-window.scrollY-innerHeight<200
    if(info.turns){
      get('turns').replaceChildren(...info.turns.map(t=>row(t.text,t.role)))
      if(info.working)get('turns').append(row(info.pending||uiText('A preparar a resposta…','Preparing a reply…')))
      if(!info.turns.length)get('turns').append(row(uiText('Esta conversa fica no projeto do computador. Não tem ferramentas nem acesso a outras conversas.','This chat is saved in the project on your computer. It cannot access tools or other conversations.')))
      get('send').textContent=info.working?uiText('Parar','Stop'):uiText('Enviar','Send')
      if(view==='chat'&&bottom)window.scrollTo(0,document.documentElement.scrollHeight)
    }
    if(info.books){
      get('list').replaceChildren(...info.books.map(b=>button(b.name,()=>openBook(b,0))))
      if(!info.books.length)get('list').append(row(uiText('Não há documentos ativos.','No active documents.')))
      if(book&&!info.books.some(b=>b.id===book.id))get('excerpt').replaceChildren()
    }
    let notice=info.proposal&&info.proposal.token!==old.proposal?.token
    if(info.agents){
      get('activity').replaceChildren()
      if(!info.agents.length)get('activity').append(row(uiText('Sem automatizações neste projeto.','No automations in this project.')))
      for(const a of info.agents){
        const r=row(a.name+' · '+(a.enabled?uiText('Ativa','Active'):uiText('Em pausa','Paused'))+' · '+a.unread+uiText(' por ler\n',' unread\n')+a.message+'\n')
        if(a.unread>(old.agents?.find(x=>x.rid===a.rid)?.unread||0))notice=true
        if(a.enabled)r.append(button(uiText('Pausar','Pause'),async()=>{if(confirm(uiText('Pausar esta automatização?','Pause this automation?'))){await request('pause',{rid:a.rid});await update()}}))
        if(a.unread)r.append(button(uiText('Marcar como lido','Mark as read'),async()=>{await request('read',{rid:a.rid});await update()}))
        get('activity').append(r)
      }
    }
    if(notice&&alerts&&Notification.permission==='granted')try{new Notification('Orchard AI',{body:uiText('Há atividade para rever.','You have new activity to review.'),tag:'orchard'})}catch{}
    const prop=info.proposal
    const section=get('approve')
    section.replaceChildren()
    if(!prop)section.append(row(uiText('Sem pedidos pendentes.','No pending requests.')))
    else{
      const names={web_search:uiText('Pesquisa na Internet','Web search'),write_file:uiText('Gravação de ficheiro','Write file'),manage_file:uiText('Organização de ficheiros','Organize files')}
      section.append(row(names[prop.kind]+'\n\n'+[prop.query,prop.provider,prop.absolute,prop.target,prop.path,prop.operation,prop.exists?prop.diff:prop.content].filter(Boolean).join('\n')))
      for(const accept of [false,true])section.append(button(accept?uiText('Autorizar uma vez','Allow once'):uiText('Recusar','Decline'),async()=>{
        if(accept&&!confirm(uiText('Confirmas a operação apresentada no projeto ','Approve this operation in project ')+info.project+'?'))return
        await request('decide',{token:prop.token,accept});await update()
      }))
    }
  }finally{polling=false}
}
get('start').onclick=async()=>{
  get('start').disabled=true
  try{
    const code=get('code').value.replace(/\s/g,'')
    if(!/^\d{12}$/.test(code))throw Error(uiText('Indica os 12 algarismos.','Enter all 12 digits.'))
    session=(await request('pair',{code})).session
    get('code').value='';get('pair').hidden=true;get('workspace').hidden=get('leave').hidden=false
    await update()
  }catch(e){problem(e)}finally{get('start').disabled=false}
}
get('send').onclick=async()=>{
  get('send').disabled=true
  try{
    if(info.working)await request('stop')
    else{
      const text=get('question').value.trim()
      if(!text)return
      await request('chat',{text})
      get('question').value=''
    }
    await update()
  }catch(e){problem(e)}finally{get('send').disabled=false}
}
get('alerts').onclick=async()=>{
  if(!('Notification' in window))return problem(Error(uiText('Este navegador não permite notificações.','This browser does not support notifications.')))
  alerts=!alerts&&(await Notification.requestPermission())==='granted'
  get('alerts').textContent=alerts?uiText('Desativar avisos','Turn off notifications'):uiText('Ativar avisos nesta página','Turn on notifications for this page')
}
get('leave').onclick=async()=>{try{await request('leave')}catch{}finally{clear();get('error').textContent=uiText('Sessão terminada. Volta a iniciar no computador.','Session ended. Start a new one on your computer.')}}
window.addEventListener('pagehide',clear)
setInterval(()=>update().catch(problem),2500)
