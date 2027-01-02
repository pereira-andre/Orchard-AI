'use strict'

// Only data that can change execution belongs here. Edge order matters for Merge.
function mesaExecutionKey({nodes,edges}){
  return JSON.stringify([nodes.map(({id,type,config})=>[id,type,Object.entries(config)
    .filter(([k,v])=>!(type==='condition'&&k==='op'&&v==='contains')).sort(([a],[b])=>a.localeCompare(b))]),
    edges.map(({from,to,port})=>[from,to,port||'out'])])
}

function mesaEditor({root,find,btn,openSheet,sheet,types,notice,locked,before,paint,current,
                     selectMany,canvas,selection,blocks,clone}){
  const t=uiText
  const inputs=mesaData.sources
  const colors={green:t('Verde','Green'),blue:t('Azul','Blue'),amber:t('Âmbar','Amber'),
    purple:t('Roxo','Purple'),red:t('Vermelho','Red'),gray:t('Cinzento','Gray')}
  const uid=()=>'m'+crypto.getRandomValues(new Uint32Array(2)).join('')
  const node=id=>current().nodes.find(n=>n.id===id)
  const bound=v=>Math.min(100000,Math.max(-100000,Math.round(v)))
  let clipboard=null, context={}, decoration=null, branch=''
  const guided=()=>state.prefs.mesaGuided===true
  const anchor=()=>node(selection()[0])||current().nodes.at(-1)
  const route=()=>{
    const n=anchor()
    if(!guided()||!n||n.type==='output')return {}
    const connected=p=>current().edges.some(e=>e.from===n.id&&e.port===p)
    const port=n.type==='condition'?(branch||(!connected('yes')?'yes':'no')):'out'
    return {id:n.id,port}
  }
  function allowed(type,c){
    if(!Object.hasOwn(types,type))return false
    if(c.edge!=null)return !inputs.includes(type)&&!['output','merge','condition'].includes(type)
    if(c.port==='in')return !['output','condition'].includes(type)
    if(c.id)return !inputs.includes(type)
    return true
  }
  function refresh(){
    const ids=selection(), multi=ids.length>1, simple=guided(), n=anchor()
    const bar=find('#ms-selection')
    bar.hidden=!multi||locked()
    bar.querySelector('span').textContent=blocks(ids.length)
    find('[data-m=pasteBlocks]').disabled=locked()||!clipboard
    for(const mode of ['simple','advanced'])
      find('[data-m='+mode+']').setAttribute('aria-pressed',String((mode==='simple')===simple))
    const c=route()
    const guide=find('#ms-guide')
    guide.hidden=!simple
    if(simple){
      guide.querySelector('span').textContent=c.id?t('Ligar a partir de ','Connect from ')+n.name:
        n?t('Escolhe outro início ou testa o circuito.','Start another path or test the circuit.'):t('Escolhe a entrada.','Choose the input.')
      guide.querySelector('select').hidden=!['yes','no'].includes(c.port)
      guide.querySelector('select').value=c.port
      guide.querySelector('select').disabled=locked()
    }
    for(const b of root.querySelectorAll('[data-block]')){
      const k=b.dataset.member?'agent':b.dataset.block
      b.hidden=simple&&(!c.id?!inputs.includes(k):!allowed(k,c)||['code','merge'].includes(k))
    }
    for(const g of root.querySelectorAll('.ms-group'))g.hidden=!g.querySelector('button:not([hidden])')
  }
  find('#ms-branch').addEventListener('change',e=>{branch=e.target.value})
  function pick(c={}){
    if(locked())return
    if(c.port==='in'&&node(c.id)?.type!=='merge'&&current().edges.some(e=>e.to===c.id))
      return notice(t('Esta entrada já está ligada.','This input is already connected.'))
    context=c
    const heading=c.edge!=null?t('Inserir na ligação','Insert on wire'):c.id?
      (c.port==='in'?t('Ligar à entrada','Connect to input'):t('Continuar a ligação','Continue connection')):t('Adicionar bloco','Add block')
    const choices=Object.keys(types).filter(k=>allowed(k,c))
    openSheet(heading,'<input type="search" id="ms-query" aria-label="'+t('Procurar blocos','Find blocks')+
      '" placeholder="'+t('Procurar blocos…','Find blocks…')+'">'+choices.map(k=>
        '<button class="ms-row" data-m="pickBlock" data-kind="'+k+'">'+icon(types[k][1],17)+'<span>'+esc(types[k][0])+'</span>'+icon('plus',15)+'</button>').join('')+
      '<p id="ms-no-match" hidden>'+t('Sem correspondências.','No matches.')+'</p>')
    sheet.classList.add('ms-picker')
    if(c.clientX!=null){
      const r=sheet.getBoundingClientRect()
      sheet.style.margin='0'
      sheet.style.left=Math.max(9,Math.min(innerWidth-r.width-9,c.clientX))+'px'
      sheet.style.top=Math.max(9,Math.min(innerHeight-r.height-9,c.clientY))+'px'
    }
    const input=find('#ms-query')
    const simpleText=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'')
    const rows=[...sheet.querySelectorAll('[data-kind]')]
    input.addEventListener('input',()=>{
      for(const row of rows)row.hidden=!simpleText(row.textContent+' '+row.dataset.kind).includes(simpleText(input.value.trim()))
      find('#ms-no-match').hidden=rows.some(b=>!b.hidden)
    })
    input.focus()
  }
  sheet.addEventListener('keydown',e=>{
    if(!sheet.querySelector('#ms-query')||locked()||e.isComposing)return
    const rows=[...sheet.querySelectorAll('[data-kind]:not([hidden])')]
    if(e.key==='Enter'&&e.target.id==='ms-query'){
      e.preventDefault()
      if(rows[0])choose(rows[0].dataset.kind)
    }else if(['ArrowDown','ArrowUp'].includes(e.key)&&rows.length){
      e.preventDefault()
      const i=rows.indexOf(e.target)
      rows[(i<0?(e.key==='ArrowDown'?0:rows.length-1):(i+rows.length+(e.key==='ArrowDown'?1:-1))%rows.length)].focus()
    }
  })
  function choose(type){
    sheet.close()
    add(type,context.x,context.y,context)
  }
  function fitsDrawing(extra){
    // Include the children of each embedded copy, just like mesa_engine.validate.
    let budget=128
    function count(nodes,depth){
      if(depth>3||(budget-=nodes.length)<0)return false
      return nodes.every(n=>n.type!=='subcircuit'||!n.config?.design||
        count(JSON.parse(n.config.design).nodes,depth+1))
    }
    try{if(count(current().nodes,0)&&count(extra,0))return true}catch{}
    notice(t('Limite de 128 blocos, incluindo subcircuitos.','Limit of 128 blocks, including subcircuits.'))
    return false
  }
  function add(type,x,y,c=route(),preset){
    if(locked()||!allowed(type,c))return
    const g=current(), wire=g.edges[c.edge], prev=node(wire?.from||c.id)||anchor()
    if(g.nodes.length>=32)return notice(t('O circuito já tem 32 blocos.','The circuit already has 32 blocks.'))
    if((wire||c.id)&&g.edges.length>=64)return notice(t('O circuito já tem 64 ligações.','The circuit already has 64 connections.'))
    if(c.id&&!node(c.id)||c.edge!=null&&!wire)return
    if(!fitsDrawing([{type,config:preset?.config}]))return
    if(x===undefined){
      const p=canvas.center()
      x=!prev?p.x:inputs.includes(type)?Math.min(...g.nodes.map(n=>n.x)):prev.x+(prev.type==='output'?0:282)
      y=!prev?p.y:prev.y
    }
    before()
    const id=uid(),[name,,,cfg]=types[type]
    if(wire){
      const next=node(wire.to)
      if(next.x>prev.x&&next.x-prev.x<520){
        const cut=next.x, shift=prev.x+564-cut
        for(const n of g.nodes)if(n.x>=cut)n.x=bound(n.x+shift)
      }
      x=(next.x+prev.x)/2
      y=(next.y+prev.y)/2
      g.edges.splice(c.edge,1,{...wire,to:id},{from:id,to:wire.to,port:'out'})
    }else if(c.id)g.edges.push(c.port==='in'?{from:id,to:c.id,port:'out'}:{from:c.id,to:id,port:c.port})
    while(g.nodes.some(n=>Math.abs(n.x-x)<228&&Math.abs(n.y-y)<116))y+=136
    g.nodes.push({id,type,name:preset?.name||name,config:{...(preset?.config||cfg)},x:bound(x),y:bound(y)})
    selectMany([id])
    canvas.reveal(id)
  }
  function copy(){
    const ids=selection(), g=current()
    if(!ids.length)return
    clipboard=clone({nodes:g.nodes.filter(n=>ids.includes(n.id)),
      edges:g.edges.filter(e=>ids.includes(e.from)&&ids.includes(e.to)),
      groups:(g.groups||[]).filter(group=>group.nodes.every(id=>ids.includes(id)))})
    refresh()
    notice(t('Copiados na Mesa · ','Copied on canvas · ')+blocks(ids.length))
  }
  function paste(){
    if(!clipboard||locked())return
    const g=current(), {nodes,edges,groups}=clone(clipboard)
    if(g.nodes.length+nodes.length>32||g.edges.length+edges.length>64||(g.groups||[]).length+groups.length>16)
      return notice(t('A cópia ultrapassa o limite do circuito.','This copy exceeds the circuit limit.'))
    if(!fitsDrawing(nodes))return
    const ids=new Map(nodes.map(n=>[n.id,uid()]))
    let dy=152
    while(nodes.some(b=>g.nodes.some(n=>Math.abs(b.x-n.x)<228&&Math.abs(b.y+dy-n.y)<116)))dy+=152
    before()
    for(const n of nodes)g.nodes.push({...n,id:ids.get(n.id),y:bound(n.y+dy)})
    for(const e of edges)g.edges.push({...e,from:ids.get(e.from),to:ids.get(e.to)})
    for(const group of groups)(g.groups??=[]).push({...group,id:uid(),nodes:group.nodes.map(id=>ids.get(id))})
    selectMany([...ids.values()])
    canvas.reveal(ids.get(nodes[0].id))
  }
  function separate(ids){
    const g=current()
    if(!g.groups)return
    for(const group of g.groups)group.nodes=group.nodes.filter(id=>!ids.includes(id))
    g.groups=g.groups.filter(group=>group.nodes.length)
    if(!g.groups.length)delete g.groups
  }
  function remove(){
    const ids=selection(), g=current()
    if(locked()||!ids.length)return
    before()
    separate(ids)
    g.nodes=g.nodes.filter(n=>!ids.includes(n.id))
    g.edges=g.edges.filter(e=>!ids.includes(e.from)&&!ids.includes(e.to))
    selectMany([])
  }
  function decorate(key,id){
    if(locked())return
    const group=key==='groups', list=current()[key]||[], entry=list.find(e=>e.id===id)
    if(!entry&&group&&!selection().length)return
    if(!entry&&list.length>=(group?16:32))return notice(group?t('Máximo de 16 grupos.','Limit of 16 groups.'):t('Máximo de 32 notas.','Limit of 32 notes.'))
    const value=group?entry?.name:entry?.text
    decoration={key,entry}
    const label=group?t('Nome do grupo','Group name'):t('Nota ou comentário','Note or comment')
    const field=group?'<input id="ms-caption" maxlength="80" value="'+esc(value||'')+'">':
      '<textarea id="ms-caption" rows="6" maxlength="2000">'+esc(value||'')+'</textarea>'
    const regroup=group&&!entry&&list.some(b=>b.nodes.some(i=>selection().includes(i)))
    openSheet(label,'<label>'+label+field+'</label><label>'+t('Cor','Color')+'<select id="ms-color">'+
      Object.entries(colors).map(([k,name])=>'<option value="'+k+'" '+(k===(entry?.color||(group?'green':'amber'))?'selected':'')+'>'+name+'</option>').join('')+
      '</select></label>'+(regroup?'<p>'+t('Os blocos selecionados vão sair dos grupos anteriores.','Selected blocks will leave their previous groups.')+'</p>':''),
      (entry?btn('undecorate','trash',group?t('Desagrupar','Ungroup'):t('Remover nota','Remove note')):'')+
      btn('decorate','check',t('Aplicar','Apply'),'','ms-primary'))
    find('#ms-caption').focus()
  }
  function applyDecoration(remove){
    const {key,entry}=decoration, g=current(), group=key==='groups'
    const text=find('#ms-caption').value.trim(), color=find('#ms-color').value
    if(!remove&&!text){find('#ms-caption').focus();return}
    before('',true)
    const id=entry?.id||uid()
    if(remove){
      g[key]=g[key].filter(b=>b!==entry)
      if(!g[key].length)delete g[key]
    }else if(entry)Object.assign(entry,group?{name:text,color}:{text,color})
    else if(group){
      separate(selection())
      ;(g.groups??=[]).push({id,color,name:text,nodes:selection().slice()})
    }else{
      const p=canvas.center()
      let y=p.y-152
      while([...(g.notes||[]),...g.nodes].some(n=>Math.abs(n.x-p.x)<220&&Math.abs(n.y-y)<128))y-=152
      ;(g.notes??=[]).push({id,color,text,x:bound(p.x),y:bound(y)})
    }
    sheet.close()
    paint()
    if(!group&&!remove)canvas.revealNote(id)
  }
  function moveMany(items){
    if(locked()||!items.length||items.some(n=>!node(n.id)))return
    before('',true)
    for(const {id,x,y} of items)Object.assign(node(id),{x:bound(x),y:bound(y)})
    paint()
  }
  function moveNote(id,x,y){
    const note=current().notes?.find(b=>b.id===id)
    if(locked()||!note)return
    before('',true)
    Object.assign(note,{x:bound(x),y:bound(y)})
    paint()
  }
  const shortcuts={k:'searchBlocks',c:'copyBlocks',v:'pasteBlocks',d:'duplicateBlocks',g:'group',a:'selectAll'}
  const commands={copyBlocks:copy,pasteBlocks:paste,duplicateBlocks:()=>{if(selection().length){copy();paste()}},
    selectAll:()=>selectMany(current().nodes.map(n=>n.id)),remove,searchBlocks:()=>pick(route()),
    pickBlock:el=>choose(el.dataset.kind),group:()=>decorate('groups'),note:()=>decorate('notes'),
    decorate:()=>applyDecoration(false),undecorate:()=>applyDecoration(true)}
  return {commands,shortcuts,refresh,resetBranch:()=>{branch=''},add,moveMany,moveNote,pick,
    editNote:id=>decorate('notes',id),editGroup:id=>decorate('groups',id)}
}

// One optional recovery copy per project. Never replace a pending recovery with
// a circuit opened from Control Center, or reuse its identity after a revision change.
function mesaDrafts({call,ref,snap,dirty,active,notice,find,btn,ask,openSheet,restore,close,sheet}){
  let queue=Promise.resolve(), timer, deferred=null, last='', stored=false, writing=false, error=false, ready=false
  const enabled=()=>state.prefs.mesaAutosave===true
  const toggle=find('[data-m=autosave]')
  function status(){
    const label=enabled()&&!ready?uiText('Verificar rascunho','Check for draft'):deferred?uiText('Recuperar rascunho','Recover draft'):!enabled()?uiText('Auto. desligado','Autosave off'):
      error?uiText('Repetir gravação','Retry autosave'):writing||timer?uiText('A guardar…','Saving…'):
      stored?uiText('Rascunho local','Draft saved'):uiText('Auto. ligado','Autosave on')
    toggle.querySelector('span').textContent=label
    toggle.classList.toggle('ms-on',enabled())
    toggle.setAttribute('aria-label',label)
    toggle.title=label
  }
  function enqueue(op,data){
    const promise=queue.then(()=>call(op,data))
    queue=promise.catch(()=>{})
    return promise
  }
  function cancel(){
    clearTimeout(timer)
    timer=null
  }
  async function write(){
    cancel()
    if(!ready||!enabled()||deferred||!active())return
    const changed=dirty(), key=snap()
    last=key
    error=false
    writing=true
    status()
    try{
      if(changed)await enqueue('DraftSave',{...ref(),...JSON.parse(key)})
      else await enqueue('DraftClear')
      stored=changed
    }catch(err){
      error=true
      throw err
    }finally{writing=false;status()}
  }
  function flush(){
    if(timer)write().catch(e=>{if(active())notice(e.message)})
  }
  function update(){
    if(ready&&enabled()&&active()&&!deferred){
      const key=snap()
      if(last!==key){
        cancel()
        last=key
        if(dirty()||stored||writing)timer=setTimeout(flush,450)
      }
    }
    status()
  }
  async function clear(){
    cancel()
    if(ready&&enabled()&&!deferred)await enqueue('DraftClear')
    stored=error=false
    last=''
  }
  function offer(){
    if(!deferred)return
    const d=deferred
    const explanation=d.stale?uiText('O original mudou. A recuperação abre uma cópia independente.','The original changed. Recovery opens a separate copy.'):
      uiText('Recuperar abre o rascunho para edição. Não executa nem agenda o circuito.','Recovery opens the draft for editing. It does not run or schedule the circuit.')
    const caution=dirty()?uiText(' As alterações atuais serão perdidas.',' Current unsaved changes will be lost.'):''
    openSheet(uiText('Recuperar rascunho?','Recover draft?'),'<strong>'+esc(d.name||uiText('Sem nome','Untitled'))+
      '</strong><p>'+esc(new Date(d.updated).toLocaleString(uiLocale()))+'</p><p>'+explanation+caution+'</p>',
      btn('discardDraft','trash',uiText('Descartar','Discard'))+btn('resumeDraft','undo',uiText('Recuperar','Recover'),'','ms-primary'))
  }
  async function check(show){
    if(enabled())deferred=(await enqueue('DraftLoad')).draft
    ready=true
    if(!active())return
    if(show)offer()
    update()
  }
  function togglePref(){
    if(enabled()&&!ready)return check(true)
    if(deferred)return offer()
    if(error)return write()
    const off=enabled()
    ask(off?uiText('Desativar gravação automática?','Turn off autosave?'):uiText('Guardar rascunhos locais?','Save local drafts?'),
      '<p>'+(off?uiText('Elimina os rascunhos automáticos de todos os projetos. Os circuitos guardados ficam intactos.','Deletes autosaved drafts in all projects. Saved circuits stay intact.'):
      uiText('Guarda uma cópia de recuperação por projeto neste computador, incluindo textos e instruções. Só «Guardar» atualiza o circuito e os seus agendamentos.','Keeps one recovery copy per project on this computer, including text and instructions. Only Save updates the circuit and its schedules.'))+'</p>',
      off?uiText('Desativar e apagar','Turn off and delete'):uiText('Ativar','Turn on'),async()=>{
        cancel()
        await queue
        await prefs({mesaAutosave:!off})
        last=''
        stored=error=false
        if(!off&&dirty())await write()
      },off)
  }
  function exit(){
    if(!ready||!enabled()||deferred)return false
    openSheet(uiText('Sair da Mesa?','Leave the canvas?'),'<p>'+uiText('Podes recuperar o rascunho ao voltar a este projeto. O circuito guardado não muda.','You can recover the draft when you return to this project. The saved circuit stays unchanged.')+'</p>',
      btn('discardExit','trash',uiText('Descartar e sair','Discard and leave'))+btn('keepExit','save',uiText('Manter rascunho e sair','Keep draft and leave'),'','ms-primary'))
    return true
  }
  const commands={
    resumeDraft:async()=>{
      if(!deferred)return
      const d=deferred
      deferred=null
      stored=true
      last=''
      sheet.close()
      restore(d)
    },
    discardDraft:async()=>{
      await enqueue('DraftClear')
      deferred=null
      last=''
      sheet.close()
    },
    keepExit:async()=>{await write();close()},
    discardExit:async()=>{await clear();close()}
  }
  window.addEventListener('pagehide',flush)
  async function deleted(){
    // A stale recovery has no circuit id. Check the surviving database row
    // instead of retaining a deleted design or discarding an unrelated one.
    if(!deferred)return clear()
    deferred=null
    ready=false
    await check(false)
  }
  return {commands,togglePref,update,check,exit,clear,deleted,settle:()=>{cancel();last='';return queue},
    destroy:()=>{window.removeEventListener('pagehide',flush);flush()}}
}
