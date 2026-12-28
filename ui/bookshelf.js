'use strict'

const bookLocator=r=>r.page?uiText('Pág. ','p. ')+Number(r.page):uiText('Excerto ','Excerpt ')+Number(r.part)
const bookFormat=value=>Number(value).toLocaleString(uiLocale())
const bookCount=(n,one,many)=>bookFormat(n)+' '+(n===1?one:many)

function bookSources(meta,turnId){
  if(!Array.isArray(meta?.references)||!meta.references.length)return ''
  const buttons=meta.references.map((r,i)=>{
    const label=bookLocator(r)
    return `<button data-a="bookSource" data-id="${esc(turnId)}" data-index="${i}" title="${esc(r.name)} · ${label} · ${uiText('Abrir excerto','Open excerpt')}">
      <span class="bookIndex">D${i+1}</span><span class="ell">${esc(r.name)}</span><span class="locator">${label}</span>
    </button>`
  }).join('')
  return `<div class="bookSources"><div class="sourceTitle">${icon('book',15)} ${uiText('Excertos consultados','Sources consulted')}</div><div class="bookSourceList">${buttons}</div></div>`
}
function openBookSource(turnId,index){
  const item=turns.find(t=>t.id===turnId)?.meta?.references?.[index]
  if(!item||!Number.isInteger(index)||index<0)throw Error(uiText('Esta referência já não está disponível.','This reference is no longer available.'))
  return openBookshelf('',{item,number:index+1})
}
function bookAction(a,id,el){
  if(a==='bookshelf')return openBookshelf()
  if(a==='bookSource')return openBookSource(id,Number(el.dataset.index))
  return el?.closest('#bookPanel')?.dispatchBook(a,id,el)
}

// Guardar os limites no texto de origem para preservar acentos decompostos e
// caracteres fora do plano básico. Nunca interpretar nomes ou passagens como HTML.
function bookHighlight(text,query,preview=false){
  if(!query)return esc(text)
  const fold=s=>s.toLowerCase().normalize('NFD').replace(/\p{M}/gu,'')
  const terms=[...new Set(fold(query).match(/[\p{L}\p{N}]+/gu)||[])].sort((a,b)=>b.length-a.length)
  if(!terms.length)return esc(preview&&text.length>180?text.slice(0,180)+'…':text)
  const bounds=[]
  let plain='',at=0
  for(const ch of text){
    const value=fold(ch)
    for(let i=0;i<value.length;i++)bounds.push(at)
    plain+=value
    at+=ch.length
  }
  bounds.push(text.length)
  const matches=[...plain.matchAll(new RegExp(terms.join('|'),'gu'))]
  let start=0,end=text.length
  if(preview&&text.length>185){
    const index=Math.max(0,(matches[0]?.index||0)-55)
    start=bounds[Math.min(index,plain.length)]
    end=bounds[Math.min(index+185,plain.length)]
  }
  let html=start?'…':'',cursor=start
  for(const match of matches){
    const from=bounds[match.index],to=bounds[match.index+match[0].length]
    if(from>=end)break
    if(from<cursor)continue
    html+=esc(text.slice(cursor,from))+'<mark>'+esc(text.slice(from,to))+'</mark>'
    cursor=to
  }
  return html+esc(text.slice(cursor,end))+(end<text.length?'…':'')
}

function openBookshelf(initial='',source=null){
  const scope=pid
  dialog(uiText('Biblioteca','Library'),`<div id="bookPanel"><div class="progress">${uiText('A abrir a biblioteca…','Opening library…')}</div></div>`,'bookshelf',true)
  const panel=$('#bookPanel')
  const active=()=>panel.isConnected&&modal.open&&state&&pid===scope
  const get=id=>catalog.items.find(r=>r.id===id)
  const iconMark=(name='doc',size=18)=>`<span class="shelfMark">${icon(name,size)}</span>`
  const add=()=>`<button class="primary" data-a="bookImport">${icon('plus',16)} ${uiText('Adicionar documentos','Add documents')}</button>`
  const back=()=>`<button data-a="bookBack" class="shelfBack">${icon('arrow',15)} ${uiText('Biblioteca','Library')}</button>`
  const toggle=(r,label=false)=>`<button class="shelfToggle" role="switch" aria-checked="${r.enabled}" aria-label="${uiText('Usar','Use')} ${esc(r.name)} ${uiText('nas conversas','in chats')}" data-a="bookToggle" data-id="${esc(r.id)}" title="${r.enabled?uiText('Suspender nas conversas','Stop using in chats'):uiText('Usar nas conversas','Use in chats')}">
    ${label?`<span>${uiText('Usar nas conversas','Use in chats')}</span>`:''}<span aria-hidden="true"></span></button>`
  const details=r=>[
    r.pages?bookCount(r.pages,uiText('página com texto','page with text'),uiText('páginas com texto','pages with text')):bookCount(r.parts,uiText('excerto','excerpt'),uiText('excertos','excerpts')),
    bookCount(r.chars,uiText('carácter','character'),uiText('caracteres','characters')),r.ocr?'OCR':''
  ].filter(Boolean).join(' · ')
  const notice=`<div class="consentNote">${icon('safety',16)}<span>${uiText('O texto fica neste Mac. Os documentos novos ficam ativos. O Orchard consulta os documentos relevantes no modo Conversa sem ferramentas. Desativar ou retirar um documento preserva os excertos nas conversas.','Text stays on this computer. New documents are active by default. In Chat without tools, Orchard searches relevant documents. Disabling or removing a document preserves excerpts already included in chats.')}</span></div>`
  let catalog,query=initial.slice(0,250),reader=null,revision=0,waiting=false,stop=false,offset=0
  const update=data=>{
    // O pedido pode terminar depois de fechar o painel. O compositor deve
    // refletir também esses documentos, sem voltar a abrir uma vista antiga.
    if(!state||!project(scope))return
    booksChanged(scope,data.items)
    if(active())catalog=data
  }
  const setView=html=>{
    ++revision
    panel.innerHTML=html
    $('#err').textContent=''
    modal.scrollTop=0
  }
  function list(report=''){
    reader=null
    const n=catalog.items.length
    const count=n?bookCount(n,uiText('documento','document'),uiText('documentos','documents'))+' · '+bookCount(catalog.chars,uiText('carácter','character'),uiText('caracteres','characters')):''
    const header=`<div class="shelfHeader"><span class="shelfIdentity">${icon('folder',16)}<span class="ell">${esc(project(scope).name)}</span></span><span class="shelfCounter">${count}</span></div>`
    if(!n){
      setView(`${header}${report}<div class="shelfEmpty">
        ${iconMark('book',27)}<strong>${uiText('Documentos deste projeto','Project documents')}</strong>
        <p>${uiText('Adiciona documentos para os pesquisares e consultares em qualquer conversa deste projeto.','Add documents to search them and use them in any chat in this project.')}</p>
        ${add()}<small>${uiText('PDF, documentos de texto, folhas de cálculo e outros formatos','PDFs, text documents, spreadsheets and other formats')}</small>
      </div>${notice}`)
      return
    }
    setView(`${header}<div class="shelfToolbar">${icon('search',17)}
      <input id="bookQuery" type="search" aria-label="${uiText('Pesquisar títulos e conteúdo','Search titles and content')}" maxlength="250" placeholder="${uiText('Pesquisar títulos e conteúdo…','Search titles and content…')}" value="${esc(query)}">
      ${add()}</div>${report}
      <div class="shelfGroup"><span id="bookMatches" role="status"></span><span>${uiText('Usar nas conversas','Use in chats')}</span></div>
      <div id="bookResults"></div>${notice}`)
    const field=$('#bookQuery'),results=$('#bookResults')
    let scanning=false,jump=false
    async function find(){
      query=field.value
      ++revision
      jump=false
      results.replaceChildren()
      if(scanning)return
      scanning=true
      try{
        while(active()&&field.isConnected){
          const q=query.trim(),token=revision
          const label=$('#bookMatches')
          label.textContent=q?uiText('A pesquisar…','Searching…'):uiText('Documentos','Documents')
          const rows=q?await rpc('shelfSearch',{pid:scope,query:q}):catalog.items
          if(!active()||!field.isConnected)return
          if(token!==revision)continue
          if(q)label.textContent=rows.length===30?uiText('Primeiros 30 excertos','First 30 excerpts'):bookCount(rows.length,uiText('excerto encontrado','excerpt found'),uiText('excertos encontrados','excerpts found'))
          results.innerHTML=rows.map(hit=>{
            const r=q?get(hit.book):hit
            if(!r)return ''
            const label=q?bookLocator(hit)+(hit.ocr?' · OCR':''):details(r)
            return `<div class="shelfRow" data-enabled="${r.enabled}">
              <button data-a="bookRead" data-id="${esc(r.id)}" data-part="${q?Number(hit.part):1}" title="${esc(r.name)}">
                ${iconMark()}<span class="shelfItem">
                  <strong class="ell">${bookHighlight(r.name,q)}</strong>
                  <small>${label}</small>
                  ${q?`<span class="shelfPreview">${bookHighlight(hit.text,q,true)}</span>`:''}
                </span></button>${toggle(r)}
            </div>`
          }).join('')||`<div class="placeholder">${uiText('Não encontrei correspondências neste projeto.','No matches in this project.')}</div>`
          results.scrollTop=offset
          if(jump)results.querySelector('[data-a=bookRead]')?.click()
          return
        }
      }finally{scanning=false}
    }
    field.oninput=()=>{offset=0;perform(find)}
    field.onkeydown=e=>{
      if(e.isComposing)return
      if(e.key==='ArrowDown'){e.preventDefault();results.querySelector('button')?.focus()}
      if(e.key==='Enter'){
        e.preventDefault();e.stopPropagation()
        if(scanning)jump=true
        else results.querySelector('[data-a=bookRead]')?.click()
      }
    }
    results.onkeydown=e=>{
      if(!['ArrowDown','ArrowUp'].includes(e.key))return
      e.preventDefault()
      const rows=[...results.querySelectorAll('[data-a=bookRead]')]
      const index=rows.indexOf(e.target.closest('.shelfRow')?.firstElementChild)
      if(index===0&&e.key==='ArrowUp')field.focus()
      else rows[index+(e.key==='ArrowDown'?1:-1)]?.focus()
    }
    field.focus({preventScroll:true})
    field.setSelectionRange(field.value.length,field.value.length)
    return find()
  }
  async function passage(id,part){
    const value=await rpc('shelfRead',{pid:scope,book:id,part})
    if(active())showPassage(value)
  }
  function showPassage(value){
    reader=value
    const saved=source&&source.item.book===value.book&&source.item.part===value.part
    if(saved)value=reader=source.item
    const r=get(value.book),n=Number(value.part),total=Number(value.parts)
    const pager=r&&total>1?`<div class="shelfPager">
      <button class="icon" data-a="bookPrev" aria-label="${uiText('Excerto anterior','Previous excerpt')}" title="${uiText('Excerto anterior','Previous excerpt')}" ${n===1?'disabled':''}>${icon('arrow',15)}</button>
      <input id="bookPart" aria-label="${uiText('Número do excerto','Excerpt number')}" type="number" min="1" max="${total}" value="${n}"> ${uiText('de','of')} ${total}
      <button class="icon" data-a="bookNext" aria-label="${uiText('Excerto seguinte','Next excerpt')}" title="${uiText('Excerto seguinte','Next excerpt')}" ${n===total?'disabled':''}>${icon('arrow',15)}</button></div>`:''
    const note=saved?`<div class="shelfNotice">D${source.number} ${uiText('· Excerto guardado na conversa.','· Excerpt saved in chat.')}${r?'':uiText(' O documento já não está na biblioteca.',' This document is no longer in the library.')}</div>`:''
    setView(`<div class="shelfActions">${back()}${pager}</div>
      <div class="shelfReaderHead">${iconMark()}<div>
        <strong>${esc(value.name)}</strong><small id="bookLocation">${bookLocator(value)}${value.ocr?' · OCR':''} · ${esc(project(scope).name)}</small>
      </div></div>
      ${note}
      <div id="bookText" class="value" tabindex="0">${bookHighlight(value.text,query.trim())}</div>
      ${r?`<div class="bar">${toggle(r,true)}<div class="fill"></div>
        <button data-a="bookRemove" class="icon red" title="${uiText('Retirar da biblioteca','Remove from library')}" aria-label="${uiText('Retirar da biblioteca','Remove from library')}">${icon('trash',16)}</button>
        <button data-a="bookAsk" class="primary" ${r.enabled?'':uiText('disabled title="Ativa o documento para perguntar"','disabled title="Enable this document to ask questions"')}>${icon('chat',16)} ${uiText('Perguntar','Ask')}</button>
      </div>`:''}`)
    const part=$('#bookPart')
    if(part){
      part.onkeydown=e=>{
        if(e.key==='Enter'){
          e.stopPropagation()
          e.preventDefault()
          part.blur()
        }
      }
      part.onchange=()=>{
        if(part.checkValidity()&&part.value)perform(()=>panel.dispatchBook('bookJump',Number(part.value)))
        else part.value=n
      }
    }
    const area=$('#bookText')
    const mark=area.querySelector('mark')
    if(mark)area.scrollTop=mark.getBoundingClientRect().top-area.getBoundingClientRect().top-area.clientHeight/3
    area.focus({preventScroll:true})
  }
  function confirmRemoval(){
    const r=get(reader.book)
    setView(`<p>${uiText('Queres retirar «','Remove “')}<b>${esc(r.name)}</b>${uiText('» da biblioteca deste projeto?','” from this project’s library?')}</p>
      <p>${uiText('O Orchard vai remover o texto guardado na biblioteca. O ficheiro original e os excertos já incluídos nas conversas ficam intactos.','Orchard will remove the text saved in the library. Your original file and excerpts already included in chats will stay intact.')}</p>
      <div class="bar"><button data-a="bookCancel" class="secondary">${uiText('Cancelar','Cancel')}</button>
      <button data-a="bookDelete" class="danger">${uiText('Retirar da biblioteca','Remove from library')}</button></div>`)
    panel.querySelector('[data-a=bookCancel]').focus()
  }
  async function importDocs(){
    const paths=await rpc('pickFiles')
    if(!paths?.length||!active())return
    const errors=[]
    let added=0
    stop=false
    for(const [index,path] of paths.entries()){
      if(!active()||stop)break
      const name=path.split('/').pop()
      setView(`<div class="shelfStatus" role="status"><div class="progress">${uiText('A adicionar','Adding')} ${index+1} ${uiText('de','of')} ${paths.length}</div>
        <strong>${esc(name)}</strong><progress value="${index}" max="${paths.length}"></progress>
        <small>${uiText('Se fechares a janela, a importação termina após este documento.','Import will stop after this document if you close the window.')}</small></div>
        ${index+1<paths.length?`<div class="bar"><button class="secondary" data-a="bookStop">${uiText('Parar depois deste documento','Stop after this document')}</button></div>`:''}`)
      try{
        await rpc('shelfImport',{pid:scope,path})
        added++
      }catch(e){errors.push(name+' — '+e.message)}
    }
    if(!state||!project(scope))return
    update(await rpc('shelfList',{pid:scope}))
    if(!active())return
    query=''
    offset=0
    const failed=errors.length?`<details open><summary>${bookCount(errors.length,uiText('documento por adicionar','document left to add'),uiText('documentos por adicionar','documents left to add'))}</summary><ul>${errors.map(s=>'<li>'+esc(s)+'</li>').join('')}</ul></details>`:''
    return list(`<div class="shelfNotice" role="status">${stop?uiText('Importação interrompida. ','Import stopped. '):''}${bookCount(added,uiText('documento adicionado.','document added.'),uiText('documentos adicionados.','documents added.'))}${failed}</div>`)
  }
  async function handle(a,id,el){
    switch(a){
      case 'bookImport':return importDocs()
      case 'bookRead':
        offset=$('#bookResults').scrollTop
        return passage(id,Number(el.dataset.part))
      case 'bookBack':source=null;return list()
      case 'bookPrev':return passage(reader.book,reader.part-1)
      case 'bookNext':return passage(reader.book,reader.part+1)
      case 'bookJump':return passage(reader.book,id)
      case 'bookToggle':{
        const r=get(id)
        if(!reader)offset=$('#bookResults').scrollTop
        const data=await rpc('shelfToggle',{pid:scope,book:id,enabled:!r.enabled})
        update(data)
        if(!active())return
        if(reader)return showPassage(reader)
        return list()
      }
      case 'bookAsk':{
        const r=get(reader.book)
        if(!r?.enabled)return
        if(busy||sending||mic)throw Error(uiText('Termina primeiro a tarefa em curso.','Finish the current task first.'))
        modal.close()
        return askBook(r)
      }
      case 'bookDelete':{
        const data=await rpc('shelfDelete',{pid:scope,book:reader.book})
        update(data)
        if(!active())return
        source=null
        return list(`<div class="shelfNotice" role="status">${uiText('Documento retirado da biblioteca.','Document removed from the library.')}</div>`)
      }
    }
  }
  panel.dispatchBook=async(a,id,el)=>{
    if(!active())return
    if(a==='bookStop'){stop=true;el.disabled=true;return}
    if(waiting)return
    // As transições de confirmação são locais. Só bloquear controlos durante pedidos assíncronos.
    if(a==='bookRemove')return confirmRemoval()
    if(a==='bookCancel')return showPassage(reader)
    waiting=true
    $('#err').textContent=''
    try{await handle(a,id,el)}
    catch(e){if(active())throw e}
    finally{waiting=false}
  }
  return rpc('shelfList',{pid:scope}).then(data=>{
    if(!active())return
    update(data)
    if(source)return showPassage(source.item)
    return list()
  })
}
