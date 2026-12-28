'use strict'
const get=id=>document.getElementById(id)
let session='', info={}, view='', previous='', alerts=false, book=null, page=0, polling=false
let generation=0, failures=0, expiry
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
function problem(e){get('error').textContent=e.message||'Sem ligação ao Orchard.'}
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
  if(seq!==generation||session!==token)throw Error('A ligação mudou.')
  if(response.status===403){clear();throw Error('Código incorreto ou sessão expirada. Confirma a ligação no computador.')}
  if(response.status===429)throw Object.assign(Error('Muitos pedidos. Aguarda alguns segundos.'),{limited:true})
  if(!response.ok)throw Error('O Orchard está ocupado. Tenta novamente.')
  const result=await response.json()
  if(seq!==generation||session!==token)throw Error('A ligação mudou.')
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
  get('excerpt').replaceChildren(row(target.name+' · '+(n+1)+' / '+target.parts+(chunk.page?' · Pág. '+chunk.page:'')),row(chunk.text))
  if(n>0)get('excerpt').append(button('Anterior',()=>openBook(target,n-1)))
  if(n+1<target.parts)get('excerpt').append(button('Seguinte',()=>openBook(target,n+1)))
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
        throw Error('Ligação perdida. Confirma a sessão no computador e volta a emparelhar.')
      }
      throw Error('Sem ligação ao Orchard. A tentar restabelecer a ligação…')
    }
    failures=0
    clearTimeout(expiry)
    expiry=setTimeout(()=>{
      if(seq!==generation)return
      clear()
      problem(Error('A sessão expirou. Confirma a ligação no computador.'))
    },(info.expires+1)*1000)
    get('workspace').hidden=false
    get('project').textContent=info.project+' · '+Math.ceil(info.expires/60)+' min restantes'
    if(!view){
      const labels={chat:'Conversa',books:'Documentos',agents:'Automatizações',approve:'Aprovações'}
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
      if(info.working)get('turns').append(row(info.pending||'A preparar a resposta…'))
      if(!info.turns.length)get('turns').append(row('Esta conversa fica no projeto do computador. Não tem ferramentas nem acesso a outras conversas.'))
      get('send').textContent=info.working?'Parar':'Enviar'
      if(view==='chat'&&bottom)window.scrollTo(0,document.documentElement.scrollHeight)
    }
    if(info.books){
      get('list').replaceChildren(...info.books.map(b=>button(b.name,()=>openBook(b,0))))
      if(!info.books.length)get('list').append(row('Não há documentos ativos.'))
      if(book&&!info.books.some(b=>b.id===book.id))get('excerpt').replaceChildren()
    }
    let notice=info.proposal&&info.proposal.token!==old.proposal?.token
    if(info.agents){
      get('activity').replaceChildren()
      if(!info.agents.length)get('activity').append(row('Sem automatizações neste projeto.'))
      for(const a of info.agents){
        const r=row(a.name+' · '+(a.enabled?'Ativa':'Em pausa')+' · '+a.unread+' por ler\n'+a.message+'\n')
        if(a.unread>(old.agents?.find(x=>x.rid===a.rid)?.unread||0))notice=true
        if(a.enabled)r.append(button('Pausar',async()=>{if(confirm('Pausar esta automatização?')){await request('pause',{rid:a.rid});await update()}}))
        if(a.unread)r.append(button('Marcar como lido',async()=>{await request('read',{rid:a.rid});await update()}))
        get('activity').append(r)
      }
    }
    if(notice&&alerts&&Notification.permission==='granted')try{new Notification('Orchard AI',{body:'Há atividade para rever.',tag:'orchard'})}catch{}
    const prop=info.proposal
    const section=get('approve')
    section.replaceChildren()
    if(!prop)section.append(row('Sem pedidos pendentes.'))
    else{
      const names={web_search:'Pesquisa na Internet',write_file:'Gravação de ficheiro',manage_file:'Organização de ficheiros'}
      section.append(row(names[prop.kind]+'\n\n'+[prop.query,prop.provider,prop.absolute,prop.target,prop.path,prop.operation,prop.exists?prop.diff:prop.content].filter(Boolean).join('\n')))
      for(const accept of [false,true])section.append(button(accept?'Autorizar uma vez':'Recusar',async()=>{
        if(accept&&!confirm('Confirmas a operação apresentada no projeto '+info.project+'?'))return
        await request('decide',{token:prop.token,accept});await update()
      }))
    }
  }finally{polling=false}
}
get('start').onclick=async()=>{
  get('start').disabled=true
  try{
    const code=get('code').value.replace(/\s/g,'')
    if(!/^\d{12}$/.test(code))throw Error('Indica os 12 algarismos.')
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
  if(!('Notification' in window))return problem(Error('Este navegador não permite notificações.'))
  alerts=!alerts&&(await Notification.requestPermission())==='granted'
  get('alerts').textContent=alerts?'Desativar avisos':'Ativar avisos nesta página'
}
get('leave').onclick=async()=>{try{await request('leave')}catch{}finally{clear();get('error').textContent='Sessão terminada. Volta a iniciar no computador.'}}
window.addEventListener('pagehide',clear)
setInterval(()=>update().catch(problem),2500)
