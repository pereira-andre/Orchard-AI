'use strict'

function chatOptions(el,id=cid){
  const c=chat(id||cid)
  if(!c)return
  menu(el,[
    ['libPin','pin',c.pinned?uiText('Desafixar','Unpin'):uiText('Fixar conversa','Pin chat'),c.id],
    ['rename','new',uiText('Mudar nome','Rename'),c.id],
    ['libArchive','archive',c.archived?uiText('Retirar do arquivo','Unarchive'):uiText('Arquivar','Archive'),c.id],
    ['libPDF','download',uiText('Exportar em PDF','Export as PDF'),c.id],
    ['libMD','doc',uiText('Exportar em Markdown','Export as Markdown'),c.id],
    ['delete','trash',uiText('Apagar conversa','Delete chat'),c.id]
  ])
}

// Os excertos vêm de texto livre. Escapar cada parte antes de destacar o acerto.
function libraryExcerpt(text,query){
  const fold=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'')
  const q=fold(query.trim().replace(/\s+/g,' '))
  const plain=fold(text), at=q.length?plain.indexOf(q):-1
  if(at<0||plain.length!==text.length)return esc(text)
  return esc(text.slice(0,at))+'<mark>'+esc(text.slice(at,at+q.length))+'</mark>'+esc(text.slice(at+q.length))
}

function showSearch(archives=false){
  dialog(archives?uiText('Conversas arquivadas','Archived chats'):uiText('Pesquisar conversas','Search chats'),`
    <input autofocus id="query" type="search" aria-label="${uiText('Pesquisar títulos e mensagens','Search titles and messages')}" placeholder="${uiText('Pesquisar títulos e mensagens…','Search titles and messages…')}" maxlength="250">
    <div class="libraryFilters">
      <button data-a="libCurrent" aria-pressed="false" title="${esc(project().name)}">${icon('folder',15)} ${uiText('Só neste projeto','This project only')}</button>
      ${archives?'':`<button data-a="searchBooks" title="${uiText('Procurar este texto na biblioteca do projeto atual','Search for this text in the current project library')}">`+icon('book',15)+` ${uiText('Documentos do projeto','Project documents')}</button>`}
      <button data-a="libArchived" aria-pressed="${!!archives}">${icon('archive',15)} ${uiText('Só arquivadas','Archived only')}</button>
    </div>
    <div id="results" aria-live="polite"></div>`,'search',true)
  const field=$('#query'), results=$('#results')
  let pending=false, revision=0, openFirst=false
  const filter=name=>modal.querySelector(`[data-a="${name}"]`).getAttribute('aria-pressed')==='true'
  // Se a pessoa escrever depressa, pedir só a última pesquisa em espera.
  async function find(){
    revision++
    openFirst=false
    results.replaceChildren()
    if(pending)return
    pending=true
    try{
      while(modal.open&&field.isConnected){
        const id=revision,query=field.value
        const options={query}
        if(filter('libCurrent'))options.pid=pid
        if(filter('libArchived'))options.archived=true
        const list=await rpc('search',options)
        if(id!==revision)continue
        if(!modal.open||!field.isConnected)return
        const empty=query?uiText('Não encontrei correspondências.','No matches found.'):options.archived?uiText('Sem conversas arquivadas.','No archived chats.'):uiText('Sem conversas para mostrar.','No chats to show.')
        results.innerHTML=list.map(c=>{
          const tags=[project(c.pid)?.name,c.pinned?uiText('Fixada','Pinned'):'',c.archived?uiText('Arquivada','Archived'):''].filter(Boolean)
          const restore=c.archived?`<button class="icon" data-a="libRestore" data-id="${esc(c.id)}" title="${uiText('Retirar do arquivo','Unarchive')}" aria-label="${uiText('Retirar do arquivo','Unarchive')}">${icon('retry',16)}</button>`:''
          return `<div class="libraryHit"><button class="result" data-a="libOpen" data-id="${esc(c.id)}" data-mid="${esc(c.mid)}">
            ${icon(c.archived?'archive':c.pinned?'pin':'chat',16)}
            <span><strong>${libraryExcerpt(c.title,query)}</strong>
            ${c.snippet?`<span class="librarySnippet">${libraryExcerpt(c.snippet,query)}</span>`:''}
            <small>${esc(tags.join(' · '))}</small></span></button>${restore}</div>`
        }).join('')||`<div class="placeholder">${empty}</div>`
        results.scrollTop=0
        if(openFirst)results.querySelector('.result')?.click()
        return
      }
    }finally{pending=false}
  }
  field.oninput=()=>perform(find)
  field.onkeydown=e=>{
    if(e.isComposing)return
    if(e.key==='ArrowDown'){e.preventDefault();results.querySelector('.result')?.focus()}
    if(e.key==='Enter'&&pending){e.preventDefault();e.stopPropagation();openFirst=true}
  }
  results.onkeydown=e=>{
    if(!['ArrowDown','ArrowUp'].includes(e.key))return
    const list=[...results.querySelectorAll('.result')], index=list.indexOf(e.target)
    if(index<0)return
    e.preventDefault()
    const next=index+(e.key==='ArrowDown'?1:-1)
    if(next<0)field.focus()
    else list[next]?.focus()
  }
  return find()
}

async function libraryJump(id,mid){
  await openChat(id)
  if(!mid||id!==cid)return
  const item=$$('#messages [data-turn]').find(el=>el.dataset.turn===mid)
  if(!item)return
  item.classList.add('highlightHit')
  item.scrollIntoView({block:item.offsetHeight>thread.clientHeight?'start':'center'})
  setTimeout(()=>item.classList.remove('highlightHit'),3600)
}

function libraryTranscript(title,rows){
  const lines=['# '+title]
  for(const t of rows){
    const m=t.meta||{}
    lines.push('## '+(t.role==='user'?uiText('Tu','You'):'Orchard AI'))
    if(m.docs?.length)lines.push(uiText('Anexos · ','Attachments · ')+m.docs.map(d=>d.name).join(' · '))
    if(t.text)lines.push(t.text)
    if(m.art)lines.push(`${m.art.style} · ${m.art.width} × ${m.art.height} ${uiText('· Imagem guardada na galeria local','· Image saved in the local gallery')}`)
    if(m.terminal)lines.push(['```','$ '+m.terminal.command,m.terminal.output,'```'].join('\n'))
    if(m.programmer){
      for(const field of [m.spec?.goal,m.spec?.criteria,m.spec?.verification,m.overview,m.review]){
        if(field)lines.push(field)
      }
      if(m.changed?.length)lines.push(m.changed.join('\n'))
      if(m.checks?.length)lines.push(m.checks.map(c=>(c.ok?uiText('Passou · ','Passed · '):uiText('Falhou · ','Failed · '))+c.name).join('\n'))
    }
    if(m.sources?.length)lines.push(m.sources.map((s,i)=>`[${i+1}] ${s.title} · ${s.url}`).join('\n'))
    if(m.references?.length){
      lines.push(uiText('Excertos consultados · Biblioteca','Sources consulted · Library'))
      for(const [i,r] of m.references.entries()){
        const location=(r.page?uiText('pág. ','p. ')+r.page+' · ':'')+uiText('excerto ','excerpt ')+r.part+(r.ocr?' · OCR':'')
        lines.push('[D'+(i+1)+'] '+r.name+' · '+location)
        // O texto externo é apresentado como bloco literal na exportação Markdown.
        lines.push(String(r.text).split(/\r?\n/).map(line=>'    '+line).join('\n'))
      }
    }
    if(m.error)lines.push(m.error)
    if(m.stopped)lines.push(uiText('Resposta interrompida.','Reply stopped.'))
  }
  return lines.join('\n\n')+'\n'
}

async function memoryDialog(initial=''){
  const scope=pid
  dialog(uiText('Memórias','Memories'),`<div id="memoryPanel">
    <div class="memoryHeader">
      <div><strong>${uiText('Usar memórias nas respostas','Use memories in replies')}</strong>
        <small id="memoryHint"></small></div>
      <button role="switch" aria-label="${uiText('Usar memórias nas respostas','Use memories in replies')}" data-a="libMemoryToggle"></button>
    </div>
    <label for="memoryText" id="memoryLabel">${uiText('Nova memória','New memory')}</label>
    <textarea id="memoryText" rows="3" maxlength="320" placeholder="${uiText('Ex. Uso um Mac M1 com 16 GB de memória.','e.g. My computer has 16 GB of memory.')}"></textarea>
    <div class="line"><small id="memoryLimit"></small><div class="fill"></div><small id="memoryCount"></small></div>
    <div class="memoryControls">
      <select aria-label="${uiText('Onde usar esta memória','Where to use this memory')}" id="memoryScope">
        <option value="project">${uiText('Só neste projeto ·','This project only ·')} ${esc(project().name)}</option>
        <option value="global">${uiText('Todos os projetos','All projects')}</option>
      </select>
      <button data-a="libMemoryCancel" class="secondary" hidden>${uiText('Cancelar','Cancel')}</button>
      <button data-a="libMemorySave" class="primary">${uiText('Guardar','Save')}</button>
    </div>
    <div id="memoryList" aria-live="polite"></div>
  </div>`,'memories',true)
  const panel=$('#memoryPanel'), field=$('#memoryText'), picker=$('#memoryScope'), list=$('#memoryList')
  const toggle=panel.querySelector('[data-a=libMemoryToggle]'), save=panel.querySelector('[data-a=libMemorySave]')
  const cancel=panel.querySelector('[data-a=libMemoryCancel]')
  const active=()=>panel.isConnected&&modal.open&&scope===pid
  let entries=[],editing=null,confirming=null,waiting=false
  function updateToggle(){
    toggle.setAttribute('aria-checked',String(state.prefs.memoryEnabled))
    $('#memoryHint').textContent=state.prefs.memoryEnabled?
      uiText('Só guardo o que adicionares aqui. Evita dados confidenciais.','Only information you add here is saved. Avoid sensitive information.'):
      uiText('As memórias ficam guardadas neste Mac e deixam de ser usadas nos próximos pedidos.','Memories stay on this computer and will no longer be used in future requests.')
  }
  function count(){
    const n=Array.from(field.value).length
    $('#memoryCount').textContent=n+' / 320'
    $('#memoryLimit').textContent=n>320?uiText('Encurta o texto antes de guardar.','Shorten the text before saving.'):''
    save.disabled=waiting||n>320||!field.value.trim()
  }
  function edit(entry){
    editing=entry?.id||null
    field.value=entry?.text||''
    picker.value=entry&&entry.pid===null?'global':'project'
    $('#memoryLabel').textContent=editing?uiText('Editar memória','Edit memory'):uiText('Nova memória','New memory')
    cancel.hidden=!editing
    count()
    field.focus()
  }
  function draw(){
    list.innerHTML=[scope,null].map(group=>{
      const items=entries.filter(e=>e.pid===group)
      if(!items.length)return ''
      const name=group===null?uiText('Todos os projetos','All projects'):project(scope).name
      const used=items.reduce((sum,e)=>sum+Array.from(e.text).length,0)
      return `<div class="memoryGroup"><strong>${esc(name)}</strong><small>${used} / 1600</small></div>`+items.map(e=>{
        const action=(a,iconName,label)=>`<button class="icon" data-a="libMemory${a}" data-id="${esc(e.id)}" title="${label}" aria-label="${label}">${icon(iconName,16)}</button>`
        const buttons=confirming===e.id?
          `<button class="secondary" data-a="libMemoryKeep">${uiText('Cancelar','Cancel')}</button><button class="danger" data-a="libMemoryDelete" data-id="${esc(e.id)}">${uiText('Apagar','Delete')}</button>`:
          action('Edit','new',uiText('Editar memória','Edit memory'))+action('Ask','trash',uiText('Apagar memória','Delete memory'))
        return `<div class="memoryItem"><div class="value">${confirming===e.id?`<strong>${uiText('Apagar esta memória?','Delete this memory?')}</strong><br>`:''}${esc(e.text)}</div>${buttons}</div>`
      }).join('')
    }).join('')||`<small class="memoryEmpty">${uiText('Ainda não há memórias para este projeto.','No memories for this project yet.')}</small>`
  }
  field.oninput=count
  field.value=initial
  updateToggle()
  count()
  if(initial)field.focus()
  panel.libraryAction=async(a,id)=>{
    if(waiting||!active())return
    $('#err').textContent=''
    if(a==='libMemoryCancel'){edit(null);return}
    if(a==='libMemoryEdit'){confirming=null;draw();edit(entries.find(e=>e.id===id));return}
    if(a==='libMemoryAsk'||a==='libMemoryKeep'){
      confirming=a==='libMemoryAsk'?id:null
      draw()
      list.querySelector('[data-a=libMemoryKeep]')?.focus()
      return
    }
    waiting=true
    field.disabled=picker.disabled=toggle.disabled=save.disabled=true
    try{
      if(a==='libMemoryToggle'){
        await prefs({memoryEnabled:!state.prefs.memoryEnabled})
        if(active())updateToggle()
        return
      }
      if(a==='libMemorySave'){
        entries=await rpc('saveMemory',{pid:scope,global:picker.value==='global',text:field.value,memoryId:editing})
      }else if(a==='libMemoryDelete'&&id===confirming){
        entries=await rpc('deleteMemory',{pid:scope,memoryId:id})
      }else return
      if(!active())return
      if(a==='libMemorySave'||editing===id)edit(null)
      confirming=null
      draw()
    }finally{
      waiting=false
      if(active()){
        field.disabled=picker.disabled=toggle.disabled=false
        count()
      }
    }
  }
  const saved=await rpc('memories',{pid:scope})
  if(active()){entries=saved;draw()}
}

async function libraryAction(a,id,el){
  if(a.startsWith('libMemory'))return el.closest('#memoryPanel')?.libraryAction(a,id)
  if(a==='libOpen')return libraryJump(id,el.dataset.mid)
  if(a==='libCurrent'||a==='libArchived'){
    el.setAttribute('aria-pressed',String(el.getAttribute('aria-pressed')!=='true'))
    if(a==='libArchived')modal.querySelector('h2').textContent=el.getAttribute('aria-pressed')==='true'?uiText('Conversas arquivadas','Archived chats'):uiText('Pesquisar conversas','Search chats')
    return $('#query').oninput()
  }
  const c=chat(id)
  if(!c)return
  if(a==='libPin'||a==='libArchive'||a==='libRestore'){
    const changes=a==='libPin'?{pinned:!c.pinned}:{archived:a==='libArchive'&&!c.archived}
    state=await rpc('chatFlags',{cid:id,...changes})
    navigation()
    if(a==='libRestore'){
      if(modal.open&&el.isConnected)await $('#query').oninput()
    }else if(a==='libArchive'){
      if(c.id===cid&&changes.archived)await openChat()
      showToast(changes.archived?uiText('Conversa arquivada. Podes recuperá-la na pesquisa.','Chat archived. You can restore it from search.'):uiText('Conversa retirada do arquivo.','Chat unarchived.'))
    }
    return
  }
  if(a==='libPDF'||a==='libMD'){
    if(busy?.cid===id||sending)throw Error(uiText('Termina a resposta antes de exportar.','Wait for the reply to finish before exporting.'))
    const format=a==='libPDF'?'pdf':'md'
    const text=libraryTranscript(c.title,await rpc('turns',{cid:id}))
    if(await rpc('exportChat',{title:c.title,format,text}))showToast(uiText('Conversa exportada.','Chat exported.'))
  }
}
