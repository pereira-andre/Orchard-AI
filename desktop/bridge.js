'use strict'

// A ponte existe apenas na edição para navegador local. A chave nunca entra
// nos pedidos de recursos, no histórico da aplicação ou em links externos.
;(()=>{
  const $=s=>document.querySelector(s)
  const session='orchard-session'
  let token=location.hash.slice(1)
  if(token)history.replaceState(null,'',location.pathname)
  try{
    if(token)sessionStorage.setItem(session,token)
    else token=sessionStorage.getItem(session)
  }catch{/* Um perfil sem armazenamento ainda pode abrir a ligação inicial. */}
  const prefix=crypto.randomUUID()+':'
  let ended=false
  const uploads=new Map(),documents=[],observers=[]

  function finish(message){
    if(ended)return
    ended=true
    document.onclick=document.onkeydown=document.onmousedown=null
    window.onresize=window.onblur=null
    for(const observer of observers)observer.disconnect()
    if($('#modal')?.open)$('#modal').close()
    uploads.clear()
    documents.length=0
    token=''
    try{sessionStorage.removeItem(session)}catch{}
    const section=document.createElement('section')
    section.className='sessionEnded'
    section.innerHTML='<img src="mark.svg" width="48" alt=""><h1>Orchard AI</h1><p></p>'
    section.querySelector('p').textContent=message
    document.body.replaceChildren(section)
  }
  async function post(path,body){
    const res=await fetch(path,{method:'POST',cache:'no-store',credentials:'omit',
      redirect:'error',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(45000),
      headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},
      body:JSON.stringify(body)})
    if(res.status===401||res.status===403)finish('Sessão expirada. Abre o Orchard novamente no computador.')
    if(!res.ok)throw Error(res.status===413?'O ficheiro é demasiado grande.':'O serviço local recusou o pedido.')
    return res
  }
  async function events(){
    let failures=0
    while(!ended){
      try{
        const response=await post('/events',{client:prefix})
        const rows=await response.json()
        for(const row of rows){
          if(ended)return
          if(!row.event){
            if(typeof row.id!=='string'||!row.id.startsWith(prefix))continue
            row.id=row.id.slice(prefix.length)
          }
          reply(row)
          // O envio e os primeiros fragmentos do modelo podem chegar juntos.
          // A promessa do envio deve criar o turno antes de aceitar fragmentos.
          await Promise.resolve()
        }
        failures=0
      }catch{
        if(++failures>=3){
          finish('Perdi a ligação ao serviço local. Volta a abrir o Orchard no computador.')
          return
        }
        await new Promise(resolve=>setTimeout(resolve,750*failures))
      }
    }
  }

  // Os identificadores só valem para a seleção atual. O serviço recebe o nome
  // simples e os bytes escolhidos pelo utilizador, nunca um caminho do disco.
  function remember(files){
    uploads.clear()
    const paths=[]
    for(const file of files){
      const path=crypto.randomUUID()+'/'+file.name
      uploads.set(path,file)
      paths.push(path)
    }
    return paths
  }
  function pick(){
    return new Promise(resolve=>{
      const input=document.createElement('input')
      input.type='file'
      input.multiple=true
      input.onchange=()=>resolve(remember(input.files))
      input.oncancel=()=>resolve([])
      input.click()
    })
  }
  // A interface permite seis anexos. Enviar um de cada vez evita manter seis
  // cópias em Base64 e ocupar todos os leitores do serviço ao mesmo tempo.
  function reply(row){
    if(ended)return
    if(!row.event&&documents.length&&documents[0].msg.id===row.id){
      documents.shift()
      if(documents.length)sendDocument()
    }
    window.receive(row)
  }
  async function sendDocument(){
    const {msg,file}=documents[0]
    try{
      const payload=await documentData(msg,file)
      if(!ended)await post('/rpc',{...payload,id:prefix+msg.id})
    }catch(error){reply({id:msg.id,error:error.message})}
  }
  async function documentData({id,action,pid},file){
    if(!file)throw Error('Volta a escolher o documento.')
    if(file.size>20*1024*1024)throw Error('O documento ultrapassa 20 MiB.')
    const data=await new Promise((resolve,reject)=>{
      const reader=new FileReader()
      reader.onload=()=>resolve(reader.result.split(',')[1])
      reader.onerror=reader.onabort=()=>reject(Error('Não consegui ler este ficheiro.'))
      reader.readAsDataURL(file.slice())
    })
    return {action,id,pid,name:file.name,data}
  }
  function save({format,title,text}){
    if(format==='md'){
      const link=document.createElement('a')
      link.href=URL.createObjectURL(new Blob([text],{type:'text/markdown;charset=utf-8'}))
      link.download='Orchard - '+title.replace(/[\\/:*?"<>|\x00-\x1f]/g,'-').slice(0,100)+'.md'
      link.click()
      setTimeout(()=>URL.revokeObjectURL(link.href),30000)
      return true
    }
    if(format!=='pdf')throw Error('Formato inválido.')
    // Imprimir só a transcrição selecionada. Nunca interpretar HTML do modelo.
    const paper=document.createElement('pre')
    paper.id='desktopPrint'
    paper.textContent=text
    document.body.append(paper)
    try{window.print()}finally{paper.remove()}
    return false // A janela de impressão também permite cancelar.
  }
  async function dispatch(msg){
    switch(msg.action){
      case 'drag':case 'healthy':return true
      case 'imageSupport':return {available:false}
      case 'pickFiles':return pick()
      case 'attach':case 'shelfImport':{
        const file=uploads.get(msg.path)
        uploads.delete(msg.path)
        if(documents.push({msg,file})===1)sendDocument()
        return
      }
      case 'copy':await navigator.clipboard.writeText(msg.text);return true
      case 'exportChat':return save(msg)
      case 'openSource':{
        const url=new URL(msg.url)
        if(url.protocol!=='https:'||url.password||url.username||url.port)throw Error('Ligação indisponível.')
        window.open(url.href,'_blank','noopener,noreferrer')
        return true
      }
    }
    await post('/rpc',{...msg,id:prefix+msg.id})
    // Um reload troca a fila no servidor. Esperar pelo registo da nova janela.
    if(msg.action==='init'&&msg.newWindow)events()
  }
  async function postMessage(msg){
    if(ended)return
    if(!token)return finish('Abre o Orchard através da aplicação no computador.')
    try{
      const result=await dispatch(msg)
      if(!ended&&result!==undefined&&msg.id)window.receive({id:msg.id,result})
    }catch(error){
      if(msg.action==='init'&&msg.newWindow)return finish('Não consegui iniciar a sessão local. Volta a abrir o Orchard.')
      if(!ended&&msg.id)window.receive({id:msg.id,error:error.message||'Erro na comunicação local.'})
    }
  }
  window.webkit={messageHandlers:{orchard:{postMessage}}}

  const keys={n:'new',k:'search',o:'attach',b:'sidebar',',':'settings'}
  const labels={new:'Ctrl+Alt+N',search:'Ctrl+K',attach:'Ctrl+O',sidebar:'Ctrl+B',settings:'Ctrl+,'}
  const guidance='<p>Abre o Ollama e instala um modelo local. Por exemplo, executa no terminal</p>'+
    '<code>ollama pull qwen3.5:4b</code><small>A transferência do modelo requer Internet.</small>'+
    '<button class="secondary" data-desktop="refresh">Atualizar modelos</button>'

  function showSetup(){
    dialog('Modelos locais','<div class="desktopSetup">'+guidance+'</div>','models')
  }
  async function refresh(button){
    if(busy||sending)throw Error('Espera que a resposta termine antes de atualizar os modelos.')
    button.disabled=true
    try{
      const snapshot=await rpc('refreshModels')
      state.models=snapshot.models
      state.catalog=snapshot.catalog
      state.prefs.model=snapshot.prefs.model
      state.loaded=snapshot.loaded
      navigation()
      composer()
      const selector=$('#pmodel')
      if(selector){
        const previous=selector.value
        selector.replaceChildren(...state.models.map(m=>new Option(modelLabel(m),m)))
        if(!state.models.length)selector.add(new Option('Sem modelos',''))
        selector.disabled=!state.models.length
        selector.value=state.models.includes(previous)?previous:state.prefs.model
        selector.onchange()
      }
      if(!state.models.length)throw Error('Não encontrei modelos locais. Confirma que o Ollama está em execução e tem um modelo instalado.')
      if($('#modal').dataset.kind==='models')$('#modal').close()
      showToast('Modelos atualizados.')
    }finally{button.disabled=false}
  }
  function adaptSettings(){
    const models=$('[data-pane="models"]')
    if(!models||models.querySelector('.desktopSetup'))return
    const shortcuts=$('.keyGuide')
    shortcuts.replaceChildren()
    for(const [text,combo] of [['Nova conversa',labels.new],['Pesquisar',labels.search],
      ['Anexar',labels.attach],['Barra lateral',labels.sidebar],['Interromper','Esc']]){
      const item=document.createElement('span'),kbd=document.createElement('kbd')
      kbd.textContent=combo
      item.append(text,kbd)
      shortcuts.append(item)
    }
    const detail=$('#modelDetail')
    while(detail.nextSibling)detail.nextSibling.remove()
    models.insertAdjacentHTML('beforeend','<div class="desktopSetup">'+guidance+'</div>')
    $('[data-pane="privacy"]').innerHTML=`
      <label>Dados neste computador</label>
      <small>As conversas, os anexos e a biblioteca ficam na tua conta de utilizador, sem encriptação adicional do Orchard. Retirar um documento mantém os excertos já guardados nas conversas.</small>
      <label>Acesso à Internet</label>
      <small>O Orchard usa modelos do Ollama local. Só pesquisa na Internet após confirmação. Um agente autorizado pode visitar a página aprovada enquanto a aplicação está ativa.</small>
      <label>Projetos</label>
      <small>Escolhe os documentos a anexar ou adicionar à biblioteca. O Orchard recebe uma cópia do conteúdo selecionado.</small>`
    $('#instructions').nextElementSibling.textContent='Aplicam-se a todas as conversas neste computador.'
  }
  function translate(node){
    if(!node)return
    for(const child of node.childNodes){
      if(child.nodeType!==Node.TEXT_NODE)continue
      const [copy,...lines]=child.data.split('\n')
      const value=copy.replace('neste Mac','neste computador').replace('deste Mac','deste computador')
        .replace('o Mac acordado e o Orchard aberto e desbloqueado','o computador acordado e o Orchard aberto')
        .replace('O Orchard compara o texto no Mac','O Orchard compara o texto neste computador')
        .replace('O Qwen','O modelo').replace('o Qwen','o modelo')
      if(copy!==value)child.data=[value,...lines].join('\n')
    }
  }
  function adaptDialog(){
    // Só textos fixos da interface. As mensagens, ficheiros e endereços ficam intactos.
    switch($('#modal').dataset.kind){
      case 'settings':adaptSettings();break
      case 'project':$('#notes').placeholder='O que deve o modelo ter em conta neste projeto?';break
      case 'bookshelf':translate($('#bookPanel .consentNote span'));break
      case 'memories':
        $('#memoryText').placeholder='Ex. Prefiro receitas vegetarianas.'
        translate($('#memoryHint'));break
      case 'routines':
        for(const el of document.querySelectorAll('#routinePanel .consentNote,#routineTiming,.routineTemplate small,.routinePermission .value'))translate(el)
        break
      case 'review':translate($('#modal .consentNote span'));break
      case '':{
        const text=$('#modal > p')
        if(text&&text.textContent.endsWith('ficam no Mac.')&&$('#modal h2')?.textContent==='Eliminar projeto?')
          text.textContent=text.textContent.replace('conversas, imagens, anexos','conversas, anexos').replace(/ Os ficheiros da pasta ficam no Mac\.$/,'')
        break
      }
    }
  }
  function observe(selector,fn){
    const observer=new MutationObserver(fn)
    observers.push(observer)
    observer.observe($(selector),{childList:true,subtree:true})
  }
  function beforeSend(event){
    if(!state||busy||sending)return
    if(!state.models.length){
      event.preventDefault()
      event.stopImmediatePropagation()
      showSetup()
    }else if(!draft().entry&&/^\/(terminal|cmd|lixo|pasta|mover|copiar)\s/i.test(draft().text.trim())){
      event.preventDefault()
      event.stopImmediatePropagation()
      showToast('Os comandos sobre o sistema de ficheiros estão indisponíveis nesta edição.')
    }
  }
  function start(){
    if(ended)return
    $('#footer').insertAdjacentHTML('beforeend',
      '<button data-desktop="quit" class="icon" title="Sair do Orchard" aria-label="Sair do Orchard">'+
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" width="18" height="18"><path d="M12 3v9M6 6a9 9 0 1 0 12 0"/></svg></button>')
    for(const key of ['new','settings','search']){
      const button=$('#side [data-a="'+key+'"]')
      button.querySelector('kbd').textContent=labels[key]
      button.title=button.title.replace('⌘K',labels.search)
    }
    $('footer').lastChild.textContent=' A correr neste computador'
    $('#welcome').insertAdjacentHTML('afterend',
      '<section id="noModels" class="desktopSetup" hidden><img src="mark.svg" width="46" alt=""><h1>Configura o teu modelo</h1>'+guidance+'</section>')
    const updateModel=()=>{ $('#noModels').hidden=!state||!!state.models.length }
    observe('#model',updateModel)
    updateModel()
    observe('#hint',()=>{
      translate($('#hint'))
      $('#thinking').title=$('#thinking').title.replace('ao Qwen','ao modelo')
    })
    observe('#popup',()=>{
      const note=$('#popup [data-a="attach"] small')
      if(note&&note.textContent.includes('⌘O'))note.textContent='Documentos, dados e código · '+labels.attach
      const pdf=$('#popup [data-a="libPDF"] span')
      if(pdf&&pdf.textContent==='Exportar em PDF')pdf.textContent='Imprimir ou guardar em PDF'
    })
    observe('#modal',adaptDialog)
    $('#modal').addEventListener('close',()=>uploads.clear())
    observe('#toast',()=>{
      if($('#toast').textContent.startsWith('Não encontrei os modelos locais. Verifica a pasta'))$('#toast').hidden=true
    })
    document.addEventListener('keydown',e=>{
      if(ended||!state||$('#modal').open||e.isComposing)return
      if(e.key==='Enter'&&!e.shiftKey&&e.target===$('#prompt'))return beforeSend(e)
      const k=e.key.toLowerCase(),a=keys[k]
      if(a&&e.ctrlKey&&!e.metaKey&&!e.shiftKey&&e.altKey===(k==='n')){
        e.preventDefault()
        if(!e.repeat)perform(()=>action(a))
      }
    },true)
    document.addEventListener('click',e=>{
      if(ended)return
      const button=e.target.closest('button')
      if(!button||button.disabled)return
      if(button.dataset.a==='send'||button.dataset.a==='retry')return beforeSend(e)
      if(!e.isTrusted)return
      if(button.dataset.desktop==='refresh')perform(()=>refresh(button))
      if(button.dataset.desktop==='quit')confirmAction('Sair do Orchard?',
        'As tarefas agendadas ficam suspensas e os rascunhos não enviados são descartados.','Sair',async()=>{
          await post('/quit',{})
          finish('O Orchard foi encerrado. Podes fechar este separador.')
        })
    },true)
    document.addEventListener('dragover',e=>e.preventDefault())
    document.addEventListener('drop',e=>{
      e.preventDefault()
      if(!ended&&state&&e.dataTransfer.files.length&&!$('#modal').open)
        window.receive({event:'drop',paths:remember(e.dataTransfer.files)})
    })
  }
  document.addEventListener('DOMContentLoaded',start,{once:true})
})()
