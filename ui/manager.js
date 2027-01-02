'use strict'

// O inventário e as preferências pertencem ao serviço. O painel não guarda dados no navegador.
const modelManager=(()=>{
  let sheet
  const visible=()=>!!sheet?.open
  const reset=()=>{
    sheet?.close()
    sheet?.remove()
    sheet=null
  }
  const normalized=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').trim()
  const size=bytes=>Number.isFinite(bytes)&&bytes>0?
    (bytes>=1e9?bytes/1e9:bytes/1e6).toLocaleString(uiLocale(),{maximumFractionDigits:2})+(bytes>=1e9?' GB':' MB'):''
  const eye=hidden=>'<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+
    (hidden?'<path d="M3 3l18 18M9 5.5Q17 4 22 12l-3 4M15 18.5Q7 20 2 12l3-4"/>' :
      '<path d="M2 12Q12 -2 22 12Q12 26 2 12Z"/><circle cx="12" cy="12" r="3"/>')+'</svg>'
  function progress(e){
    if(!visible())return
    const meter=sheet.querySelector('progress')
    if(!meter)return
    if(Number.isFinite(e.percent))meter.value=e.percent
    else meter.removeAttribute('value')
    sheet.querySelector('#mgrStep').textContent=[e.message,Number.isFinite(e.percent)?Math.round(e.percent)+'%':''].filter(Boolean).join(' · ')
  }

  // Atualizar só os campos do modelo sem perder um rascunho nas Definições.
  function sync(result,picked=false){
    const field=modal.open&&modal.dataset.kind==='settings'&&$('#pmodel')
    const auto=field&&$('#autoModel')
    const changed=field&&!picked&&(field.value!==state.prefs.model||auto.checked!==!!state.prefs.autoModel)
    const draftChoice=changed&&field.value, draftAuto=changed&&auto.checked
    const next=result.state
    for(const key of ['catalog','models','loaded','autoCandidates','performance'])state[key]=next[key]
    state.modelManager={favorites:result.favorites,hidden:result.hidden}
    state.prefs.model=next.prefs.model
    state.prefs.autoModel=next.prefs.autoModel
    if(field){
      field.replaceChildren(...state.models.map(m=>new Option(modelLabel(m),m)))
      if(!state.models.length)field.add(new Option(uiText("Sem modelos","No models"),''))
      else field.value=state.models.includes(draftChoice)?draftChoice:state.prefs.model
      bindModelSettings()
      if(changed&&!auto.disabled){
        auto.checked=draftAuto&&canChooseAuto()
        field.onchange()
      }
    }
    navigation()
    composer()
  }

  async function open(){
    if(visible()||busy||sending||creating||mic||modelTests.visible())throw Error(uiText("Conclui primeiro a tarefa em curso.","Finish the current task first."))
    const pc=state.platform==='desktop'
    const panel=sheet=document.createElement('dialog')
    panel.id='modelManager'
    panel.setAttribute('aria-labelledby','mgrTitle')
    panel.innerHTML=`
      <div class="dialogTitle">
        <h2 id="mgrTitle">${uiText("Gerir modelos","Manage models")}</h2>
        <button class="icon" data-mgr="refresh" title="${uiText("Atualizar lista","Refresh list")}" aria-label="${uiText("Atualizar lista","Refresh list")}">${icon('retry')}</button>
        <button class="icon" data-mgr="close" title="${uiText("Fechar","Close")}" aria-label="${uiText("Fechar","Close")}">${icon('x')}</button>
      </div>
      <div id="mgrMain">
        <div class="mgrTabs">
          <button data-mgr="local">${uiText("Instalados","Installed")} <span id="mgrCount"></span></button>
          <button data-mgr="catalog">${uiText("Catálogo","Catalog")}</button>
          ${pc?'':'<button data-mgr="lmx">LocalMaxxer</button>'}
        </div>
        <div class="mgrToolbar">
          <div>${icon('search',17)}<input type="search" id="mgrSearch" aria-label="${uiText("Pesquisar modelos","Search models")}" autocomplete="off" spellcheck="false" maxlength="180"></div>
          <select id="mgrFilter" aria-label="${uiText("Filtrar instalados","Filter installed models")}">
            <option value="all">${uiText("Todos","All")}</option><option value="favorite">${uiText("Favoritos","Favorites")}</option>
            <option value="hidden">${uiText("Ocultos","Hidden")}</option>
            ${pc?'':'<option>MLX</option><option>Ollama</option><option>LocalMaxxer</option>'}
          </select>
        </div>
        <div id="mgrList" aria-label="${uiText("Modelos","Models")}"></div>
        <div id="mgrFoot"></div>
      </div>
      <div id="mgrConfirm" hidden></div>
      <div id="mgrNotice" role="status" aria-live="polite"></div>`
    document.body.append(panel)
    const get=id=>panel.querySelector('#mgr'+id)
    const control=action=>panel.querySelector('[data-mgr="'+action+'"]')
    const active=()=>panel===sheet&&visible()&&!!state
    const list=get('List'),search=get('Search'),filter=get('Filter')
    let data,working=false,proposal=null,lmx=false,catalog=!state.models.length
    const chosen=id=>id===state.prefs.model&&!state.prefs.autoModel
    const engine=id=>state.catalog[id].engine||(pc||id.startsWith('ollama:')?'Ollama':'MLX')
    const tag=id=>state.catalog[id].name||id.replace(/^ollama:/,'')
    function note(message,error=false){
      get('Notice').textContent=message||''
      get('Notice').classList.toggle('red',error)
    }
    function controls(){
      for(const b of panel.querySelectorAll('button,input,select')){
        if(b.dataset.mgr!=='cancel')b.disabled=working||b.hasAttribute('data-static')||
          (!data&&!['refresh','close'].includes(b.dataset.mgr))
      }
      panel.setAttribute('aria-busy',String(working))
    }
    function btn(action,id,body,title,cls='icon',disabled=false){
      return '<button class="'+cls+'" data-mgr="'+action+'" data-model="'+esc(id)+'" title="'+esc(title)+
        '" aria-label="'+esc(title)+'"'+(disabled?' disabled data-static':'')+'>'+body+'</button>'
    }
    const abilityLabels={vision:['Visão','Vision'],tools:['Ferramentas','Tools'],thinking:['Raciocínio','Reasoning']}
    function features(id,searching=false){
      const item=state.catalog[id],caps=item.capabilities||[]
      const abilities=Object.entries(abilityLabels).filter(([key])=>caps.includes(key))
        .flatMap(([,pair])=>searching?pair:[uiText(...pair)])
      return [item.textOnly?item.family:'',item.textOnly?uiText("Só texto","Text only"):'',item.parameters,item.quantization,...abilities].filter(Boolean)
    }
    function installed(id){
      const label=modelLabel(id), item=state.catalog[id]
      const pinned=data.favorites.includes(id), hidden=data.hidden.includes(id), picked=chosen(id)
      const details=[engine(id),size(item.size),...features(id),hidden?uiText("Oculto no menu","Hidden from menu"):''].filter(Boolean)
      if(state.performance?.[id]?.tps)details.push(Number(state.performance[id].tps).toLocaleString(uiLocale(),{maximumFractionDigits:1})+' tokens/s')
      const detail=engine(id)==='Ollama'&&label!==tag(id)?tag(id):modelDetail(id)
      return `<div class="mgrRow${picked?' mgrSelected':''}">
        <div class="mgrInfo"><strong title="${esc(detail)}">${esc(label)}</strong><small>${esc(details.join(' · '))}</small></div>
        <div class="mgrTools">
          ${btn('favorite',id,icon('pin',16),(pinned?uiText("Retirar dos favoritos · ","Remove from favorites · "):uiText("Adicionar aos favoritos · ","Add to favorites · "))+label,'icon'+(pinned?' mgrPinned':''))}
          ${btn('hidden',id,eye(hidden),picked?uiText("O modelo escolhido fica sempre visível","The selected model always stays visible"):(hidden?uiText("Mostrar no menu · ","Show in menu · "):uiText("Ocultar do menu · ","Hide from menu · "))+label,'icon',picked)}
          ${engine(id)==='Ollama'&&item.removable!==false?btn('delete',tag(id),icon('trash',16),uiText("Remover do Ollama · ","Remove from Ollama · ")+label):''}
        </div>
        ${picked?'<span class="mgrActive">'+icon('check',15)+uiText(" Em uso</span>"," In use</span>"):btn('choose',id,uiText("Usar","Use"),uiText("Usar ","Use ")+label,'secondary mgrPick')}
      </div>`
    }
    function suggestion(item,custom=false){
      const id=state.models.find(m=>engine(m)==='Ollama'&&tag(m).toLowerCase().replace(/:latest$/,'')===item.name.toLowerCase().replace(/:latest$/,''))
      const hint=[custom?uiText("Outro modelo do Ollama","Another Ollama model"):item.name,item.size?'≈ '+size(item.size):'',item.detail].filter(Boolean).join(' · ')
      const choose=id?(chosen(id)?'<span class="mgrActive">'+icon('check',15)+uiText(" Em uso</span>"," In use</span>"):btn('choose',id,uiText("Usar","Use"),uiText("Usar ","Use ")+item.label,'secondary mgrPick')):
        btn('pull',item.name,icon('download',15)+uiText(" Obter"," Get"),uiText("Rever transferência · ","Review download · ")+item.name,'secondary mgrPick',!data.online)
      return `<div class="mgrRow mgrSuggestion"><div class="mgrInfo"><strong>${esc(item.label)}</strong><small>${esc(hint)}</small></div>${choose}</div>`
    }
    function rows(){
      const term=normalized(search.value)
      const match=(...words)=>normalized(words.join(' ')).includes(term)
      if(!catalog){
        const ids=state.models.filter(id=>{
          if(filter.value==='favorite'&&!data.favorites.includes(id))return false
          if(filter.value==='hidden'&&!data.hidden.includes(id))return false
          if(['MLX','Ollama','LocalMaxxer'].includes(filter.value)&&filter.value!==engine(id))return false
          return match(modelLabel(id),tag(id),modelDetail(id),engine(id),state.catalog[id].family,...features(id,true))
        }).sort((a,b)=>Number(data.favorites.includes(b))-Number(data.favorites.includes(a)))
        list.innerHTML=ids.map(installed).join('')||
          '<div class="mgrEmpty">'+(state.models.length?uiText("Sem resultados. Experimenta outro nome ou filtro.","No results. Try a different name or filter."):uiText("Ainda não há modelos instalados.","No models installed yet."))+
          uiText("<button data-mgr=\"catalog\">Explorar o catálogo ","<button data-mgr=\"catalog\">Explore the catalog ")+icon('arrow',15)+'</button></div>'
      }else{
        const items=data.suggestions.filter(o=>match(o.name,o.label,o.detail))
        const name=search.value.trim()
        const custom=name&&!/\s/.test(name)&&(!items.length||/[:/]/.test(name))&&!items.some(o=>o.name.toLowerCase()===term)
        list.innerHTML=items.map(o=>suggestion(o)).join('')+
          (custom?suggestion({name,label:name},true):'')
        if(!list.children.length)list.innerHTML=uiText("<div class=\"mgrEmpty\">Pesquisa por família, utilização ou nome exato no Ollama.</div>","<div class=\"mgrEmpty\">Search by family, purpose or exact Ollama name.</div>")
      }
    }
    function drawLmx(){
      const info=data.lmx
      const ram=info.ramMiB?Math.round(info.ramMiB/1024):0
      const bytes=info.freeMiB*1048576
      const disk=bytes>0?size(bytes)+uiText(" livres em disco"," free on disk"):uiText("Espaço livre desconhecido","Free space unknown")
      const status=info.enabled?uiText("Ativo","Active"):info.approved?uiText("Rever acesso","Review access"):info.version?uiText("Disponível","Available"):uiText("Opcional","Optional")
      const details=info.notice||uiText("Escolhe estes modelos para Conversa e para os agentes de texto da Mesa.","Use these models in Chat and for text agents on the canvas.")
      const cards=info.options.map(item=>{
        const memory=ram&&item.ram>ram
        const short=!item.installed&&info.freeMiB!=null&&item.size>bytes
        const summary=item.installed?uiText("Instalado","Installed"):short?uiText("Falta espaço","Not enough space"):memory?uiText("Exige mais memória","Needs more memory"):uiText("Cabe no disco","Fits on disk")
        return `<div class="mgrRow"><div class="mgrInfo"><strong>${esc(item.label)}</strong>
          <small>${size(item.size)} · ${item.ram} ${uiText("GB de memória recomendada","GB of memory recommended")}</small></div>
          <span class="mgrFit ${item.installed?'ok':''}">${esc(!item.installed&&info.freeMiB==null&&!memory?uiText("Espaço desconhecido","Space unknown"):summary)}</span></div>`
      }).join('')
      list.innerHTML=`<section class="mgrLmx">
        <div class="mgrLmxHead">${icon('cpu',20)}<strong>LocalMaxxer ${esc(info.version)}</strong><span>${status}</span></div>
        <p>${esc(details)}</p>
        <small>${ram?ram+uiText(" GB de memória · "," GB of memory · "):''}${esc(disk)}</small></section>
        ${cards}
        <details class="mgrHow"><summary>${uiText("Como usar no Mac","How to use on Mac")}</summary>
          <p>${uiText("Coloca a aplicação LocalMaxxer 0.3.0 em Aplicações. Usa o próprio LocalMaxxer para obter um modelo compatível. Fecha-o para libertar memória e atualiza esta lista.","Move LocalMaxxer 0.3.0 to Applications. Use LocalMaxxer to download a compatible model. Quit it to free memory and refresh this list.")}</p>
          <p>${uiText("Aqui podes autorizar o motor e selecionar um modelo em Instalados. A escolha automática do Orchard mantém os modelos originais. A ligação não instala nem apaga ficheiros.","You can authorize the engine here and select a model under Installed. Orchard still chooses among the original models in Automatic mode. Connecting does not install or delete files.")}</p>
          ${info.root?uiText("<p>Pasta dos modelos · ","<p>Models folder · ")+esc(info.root)+'</p>':''}</details>`
      const actions=[]
      if(info.approved)actions.push(btn('disconnect','',uiText("Desativar","Disable"),uiText("Desativar a ligação ao LocalMaxxer","Disable the LocalMaxxer connection"),'secondary'))
      if(info.enabled&&info.ready)actions.push(btn('viewLmx','',uiText("Ver instalados","View installed"),uiText("Ver modelos LocalMaxxer instalados","View installed LocalMaxxer models"),'primary'))
      if(!info.enabled&&info.ready)actions.push(btn('connect','',uiText("Rever acesso","Review access"),uiText("Rever acesso ao LocalMaxxer","Review LocalMaxxer access"),'primary'))
      if(!info.version)actions.push(btn('getLmx','',uiText("Ver no GitHub ","View on GitHub ")+icon('external',15),uiText("Abrir versão 0.3.0 no GitHub","Open version 0.3.0 on GitHub"),'secondary'))
      get('Foot').innerHTML=uiText("<small>Só texto · Sem comandos nem acesso ao ecrã.</small>","<small>Text only · No commands or screen access.</small>")+actions.join('')
    }
    function draw(){
      if(!data)return
      get('Count').textContent=state.models.length
      lmx=lmx&&!!data.lmx
      if(!pc){
        control('lmx').hidden=!data.lmx
        control('lmx').setAttribute('aria-pressed',String(lmx))
      }
      panel.querySelector('.mgrToolbar').hidden=lmx
      control('local').setAttribute('aria-pressed',String(!catalog&&!lmx))
      control('catalog').setAttribute('aria-pressed',String(catalog&&!lmx))
      filter.hidden=catalog
      search.placeholder=catalog?uiText("Nome no Ollama, p. ex. llama3.2:3b","Ollama name, e.g. llama3.2:3b"):uiText("Pesquisar modelos","Search models")
      get('Main').hidden=false
      get('Confirm').hidden=true
      get('Confirm').replaceChildren()
      control('refresh').hidden=false
      if(lmx)return drawLmx()
      let foot=''
      if(catalog){
        foot=data.online?uiText("<small>Escreve o nome exato de outro modelo para o obter pelo Ollama. Confirma a origem e o tamanho antes de autorizar.</small>","<small>Enter the exact name of another model to get it through Ollama. Check the source and size before approving.</small>"):
          '<small>'+(pc?uiText("Configura o Ollama neste computador para obter outros modelos.","Set up Ollama on this computer to get other models."):uiText("Abre o Ollama e atualiza a lista. Se ainda não o tens, instala-o no Mac para usar o catálogo.","Open Ollama and refresh the list. If you do not have it yet, install it on this Mac to use the catalog."))+'</small>'+
          '<button class="secondary" data-mgr="setup">'+(pc?uiText("Configurar Ollama","Set up Ollama"):uiText("Obter Ollama ","Get Ollama ")+icon('external',15))+'</button>'
      }else{
        foot=uiText("<small>Fixa os favoritos no topo ou oculta modelos do menu rápido.</small>","<small>Pin favorites to the top or hide models from the quick menu.</small>")
        if(data.mlxFolder)foot+='<button class="secondary" data-mgr="mlx">'+icon('folder',15)+uiText(" Adicionar MLX</button>"," Add MLX</button>")
      }
      get('Foot').innerHTML=foot
      rows()
    }
    function subpage(html){
      get('Main').hidden=true
      get('Confirm').innerHTML=html
      get('Confirm').hidden=false
      control('refresh').hidden=true
    }
    function apply(result){
      if(!active())return
      data=result
      sync(data)
      draw()
      note(data.notice)
    }
    async function reload(){
      note(uiText("A procurar modelos neste computador…","Looking for models on this computer…"))
      apply(await rpc('managerList',{refresh:true}))
    }
    async function back(){
      if(proposal)await rpc('managerCancel')
      if(!active())return
      proposal=null
      draw()
      search.focus()
    }
    async function close(){
      if(proposal)await rpc('managerCancel')
      if(active())reset()
    }
    async function review(op,name){
      const plan=op==='lmx'?await rpc('managerLmxReview'):await rpc('managerReview',{op,name})
      if(!active())return
      proposal={op,token:plan.token}
      if(op==='lmx'){
        subpage('<h3>'+esc(plan.title)+'</h3><div class="mgrPlan">'+esc(plan.detail)+'</div>'+
          uiText("<div class=\"bar\"><button class=\"secondary\" data-mgr=\"back\">Cancelar</button>","<div class=\"bar\"><button class=\"secondary\" data-mgr=\"back\">Cancel</button>")+
          uiText("<button data-mgr=\"approve\" data-manager-confirm class=\"primary\">Autorizar motor local</button></div>","<button data-mgr=\"approve\" data-manager-confirm class=\"primary\">Allow local engine</button></div>"))
        return
      }
      subpage('<h3>'+esc(plan.title)+'</h3><div class="mgrPlan">'+esc(plan.detail)+'</div>'+
        uiText("<div class=\"bar\"><button class=\"secondary\" data-mgr=\"back\">Cancelar</button>","<div class=\"bar\"><button class=\"secondary\" data-mgr=\"back\">Cancel</button>")+
        '<button data-mgr="approve" data-manager-confirm class="'+(op==='delete'?uiText("danger\">Remover do Ollama","danger\">Remove from Ollama"):uiText("primary\">Autorizar e transferir","primary\">Approve and download"))+'</button></div>')
    }
    async function approve(){
      if(!proposal)return
      const {token,op}=proposal
      proposal=null
      subpage('<h3>'+(op==='lmx'?uiText("A verificar o motor…","Checking the engine…"):op==='delete'?uiText("A remover do Ollama…","Removing from Ollama…"):uiText("A transferir o modelo…","Downloading model…"))+'</h3>'+
        uiText("<progress max=\"100\" aria-label=\"Progresso\"></progress><small id=\"mgrStep\" role=\"status\"></small>","<progress max=\"100\" aria-label=\"Progress\"></progress><small id=\"mgrStep\" role=\"status\"></small>")+
        (op==='pull'?uiText("<div class=\"bar\"><button class=\"secondary\" data-mgr=\"cancel\">Cancelar transferência</button></div>","<div class=\"bar\"><button class=\"secondary\" data-mgr=\"cancel\">Cancel download</button></div>"):''))
      controls()
      control('cancel')?.focus()
      try{
        const result=await rpc('managerApply',{token,confirmed:true})
        if(!active())return
        lmx=false
        catalog=false
        filter.value=op==='lmx'?'LocalMaxxer':'all'
        search.value=''
        apply(result)
      }catch(err){
        if(active())draw()
        throw err
      }
    }
    async function cancel(){
      const button=control('cancel')
      if(!button||button.disabled)return
      button.disabled=true
      note(uiText("A cancelar a transferência…","Canceling download…"))
      try{await rpc('managerCancel')}
      catch(err){if(active()&&button.isConnected){button.disabled=false;note(err.message,true)}}
    }
    async function choose(id){
      const saved=await rpc('prefs',{prefs:{model:id,autoModel:false}})
      if(!active())return
      data.hidden=data.hidden.filter(m=>m!==id)
      sync({...data,state:{...state,prefs:saved}},true)
      preparePreferred()
      reset()
      if(!modal.open)box.focus()
    }
    async function handle(action,id){
      if(action==='cancel')return cancel()
      if(!active()||working)return
      note('')
      working=true
      controls()
      try{
        switch(action){
          case 'close':return await close()
          case 'refresh':return await reload()
          case 'getLmx':return await rpc('managerLocalMaxxer')
          case 'connect':return await review('lmx','')
          case 'disconnect':return apply(await rpc('managerLmxDisable'))
          case 'lmx':
          case 'viewLmx':
          case 'catalog':
          case 'local':
            lmx=action==='lmx'
            catalog=action==='catalog'
            search.value=''
            filter.value=action==='viewLmx'?'LocalMaxxer':'all'
            draw()
            list.scrollTop=0
            break
          case 'setup':
            if(pc){reset();return await pcSetup.open()}
            return await rpc('managerOllama')
          case 'mlx':
            subpage(uiText("<h3>Adicionar um modelo MLX</h3><p>Coloca cada modelo de conversa numa subpasta própria desta pasta.</p>","<h3>Add an MLX model</h3><p>Place each chat model in its own subfolder here.</p>")+
              '<div class="mgrPlan">'+esc(data.mlxFolder)+'</div>'+
              uiText("<p>Usa variantes de texto MLX de confiança, por exemplo Llama, Mistral ou Qwen 3. Cada pasta precisa de pesos .safetensors, config.json, tokenizer.json, tokenizer_config.json e um modelo de conversa (chat_template), sem código externo ou atalhos.</p>","<p>Use trusted MLX text models such as Llama, Mistral or Qwen 3. Each folder needs .safetensors weights, config.json, tokenizer.json, tokenizer_config.json and a chat template (chat_template), without external code or shortcuts.</p>")+
              uiText("<p>Atualiza a lista para detetar as pastas compatíveis. Estes modelos recebem apenas texto, incluindo o texto reconhecido em imagens.</p>","<p>Refresh the list to find compatible folders. These models receive text only, including text recognized in images.</p>")+
              uiText("<div class=\"bar\"><button class=\"secondary\" data-mgr=\"back\">Voltar</button>","<div class=\"bar\"><button class=\"secondary\" data-mgr=\"back\">Back</button>")+
              '<button class="secondary" data-mgr="folder">'+icon('folder',16)+uiText(" Abrir pasta</button>"," Open folder</button>")+
              uiText("<button class=\"primary\" data-mgr=\"refresh\">Atualizar lista</button></div>","<button class=\"primary\" data-mgr=\"refresh\">Refresh list</button></div>"))
            break
          case 'folder':return await rpc('managerFolder')
          case 'choose':return await choose(id)
          case 'favorite':
          case 'hidden':
            apply(await rpc('managerFlag',{model:id,flag:action,value:!(action==='favorite'?data.favorites:data.hidden).includes(id)}))
            break
          case 'pull':
          case 'delete':return await review(action,id)
          case 'back':return await back()
          case 'approve':return await approve()
        }
      }catch(err){
        if(active()){
          if(!proposal&&!get('Confirm').hidden&&action==='approve')draw()
          note(err.message,true)
        }
      }finally{
        if(active()){
          working=false
          controls()
          if(proposal)control('back')?.focus()
          else if(['catalog','local','refresh','back','approve'].includes(action))search.focus()
          else if(['favorite','hidden'].includes(action))Array.from(list.querySelectorAll('[data-mgr="'+action+'"]')).find(el=>el.dataset.model===id)?.focus({preventScroll:true})
        }
      }
    }
    panel.onclick=e=>{
      e.stopPropagation()
      const button=e.target.closest('button[data-mgr]')
      if(button&&!button.disabled&&(e.isTrusted||window.webkit?.messageHandlers?.test))
        perform(()=>handle(button.dataset.mgr,button.dataset.model))
    }
    panel.oncancel=e=>{
      e.preventDefault()
      if(working)perform(cancel)
      else perform(()=>handle(get('Confirm').hidden?'close':'back'))
    }
    panel.onkeydown=e=>{
      e.stopPropagation()
      if(e.key==='Enter'&&e.target===search&&search.value.trim()&&!catalog&&!working&&!e.isComposing){
        const matches=list.querySelectorAll('[data-mgr=choose]')
        if(matches.length===1&&list.children.length===1){
          e.preventDefault()
          perform(()=>handle('choose',matches[0].dataset.model))
        }
      }
    }
    search.oninput=filter.onchange=()=>{
      if(data&&!working){rows();list.scrollTop=0}
    }
    panel.showModal()
    await handle('refresh')
  }
  return {open,visible,reset,progress}
})()
