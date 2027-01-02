'use strict'

function toolsMenu(el){
  const tools=[
    ['center','sidebar',uiText("Ferramentas","Tools"),'',uiText("Documentos, voz e regras do projeto","Documents, voice and project rules")],
    ['attach','doc',uiText("Anexar ficheiros","Attach files"),'',uiText("Documentos, dados e código · ⌘O","Documents, data and code · ⌘O")],
    ['bookshelf','book',uiText("Biblioteca","Library"),'',uiText("Fontes deste projeto","Sources in this project")],
    ['pickImage','image',uiText("Analisar imagem","Analyze image"),'',uiText("Também podes colar com ⌘V","You can also paste with ⌘V")]
  ]
  if(!programmer)tools.push(
    ['createArt','wand',uiText("Criar imagem","Create image")],
    ['pickWeb','globe',uiText("Pesquisar na Internet","Search the web"),'','',draft().entry===WEB],
    ['pickTerminal','terminal','Terminal','','',draft().entry===RUN],
    ['files','folder',uiText("Organizar ficheiros","Organize files"),'',uiText("Na pasta original","In the original folder")]
  )
  if(state.orchardSource&&project().folder!==state.orchardSource)
    tools.push(['orchardProject','code',uiText("Desenvolver o Orchard AI","Develop Orchard AI")])
  menu(el,tools,true)
}

function settingsTab(key){
  for(const tab of $$('.settingsTabs button'))tab.setAttribute('aria-pressed',String(tab.dataset.id===key))
  for(const panel of $$('[data-pane]'))panel.hidden=panel.dataset.pane!==key
}

function settings(){
  const p=state.prefs
  const options=(items,selected)=>items.map(([id,text])=>`<option value="${esc(id)}" ${selected===id?'selected':''}>${esc(text)}</option>`).join('')
  const tabs=[['general',uiText("Geral","General")],['models',uiText("Modelos","Models")],['personal',uiText("Personalização","Personalization")],['privacy',uiText("Privacidade","Privacy")],['advanced',uiText("Avançado","Advanced")]]
  form(uiText("Definições","Settings"),`
    <div class="settingsTabs">${tabs.map(([id,text])=>`<button data-a="settingsTab" data-id="${id}">${text}</button>`).join('')}</div>
    <div data-pane="general">
      ${uiLanguagePicker()}
      <div class="line"><div class="fill"><label for="theme">${uiText("Aspeto","Appearance")}</label><select id="theme">${options([['system',uiText("Sistema","System")],['light',uiText("Claro","Light")],['dark',uiText("Escuro","Dark")]],p.theme)}</select></div>
      <div class="fill"><label for="fontSize">${uiText("Texto das conversas","Chat text size")}</label><select id="fontSize">${options([['compact',uiText("Pequeno","Small")],['normal','Normal'],['large',uiText("Grande","Large")]],p.fontSize)}</select></div></div>
      <label>${uiText("Atalhos","Shortcuts")}</label><div class="keyGuide">${[[uiText("Nova conversa","New chat"),'⌘N'],[uiText("Pesquisar","Search"),'⌘K'],[uiText("Anexar","Attach"),'⌘O'],[uiText("Colar imagem","Paste image"),'⌘V'],[uiText("Barra lateral","Sidebar"),'⌘B'],[uiText("Interromper","Stop"),'Esc']].map(([label,key])=>`<span>${label}<kbd>${key}</kbd></span>`).join('')}</div>
    </div>
    <div data-pane="models" hidden>
      <div class="modelTop"><label for="pmodel">${uiText("Modelo local","Local model")}</label>
        <label class="modelAuto"><input id="autoModel" type="checkbox" role="switch" ${p.autoModel?'checked':''}> ${uiText("Escolha automática","Automatic selection")}</label>
      </div>
      <select id="pmodel" aria-describedby="modelDetail" ${state.models.length?'':'disabled'}>${state.models.length?options(state.models.map(m=>[m,modelLabel(m)]),p.model):uiText("<option value=\"\">Sem modelos</option>","<option value=\"\">No models</option>")}</select>
      <small id="modelDetail"></small>
      <div class="modelTools">
        <button class="secondary" data-a="modelManager" ${busy||sending?'disabled':''}>${icon('settings',16)} ${uiText("Gerir modelos","Manage models")}</button>
        <button class="secondary" data-a="modelTests" ${busy||sending?'disabled':''}>${icon('cpu',16)} ${uiText("Desempenho e recursos","Performance and resources")}</button>
      </div>
      <label>${uiText("Imagens","Images")}</label><small>${uiText("Os modelos originais 4B e 9B analisam imagens. As variantes de texto recebem o texto reconhecido no Mac.","The original 4B and 9B models can analyze images. Text models receive the text recognized on this Mac.")}</small>
      <small id="artStatus"></small>
      <label class="modelAuto preloadChoice"><input id="preloadModel" type="checkbox" role="switch" aria-describedby="preloadHelp" ${p.preloadModel?'checked':''}> ${uiText("Preparar o modelo ao abrir","Preload model at launch")}</label>
      <small id="preloadHelp">${uiText("Usa memória para reduzir a espera inicial. Só prepara um modelo local instalado. Em Automático, prepara a última escolha manual.","Uses memory to reduce the initial wait. Only preloads an installed local model. Automatic mode uses your last manual choice.")}</small>
      <label for="idleMinutes">${uiText("Libertar o modelo após","Unload model after")}</label>
      <div class="line modelIdle"><select id="idleMinutes">${options([1,5,10,15].map(n=>[n,n+(n===1?uiText(" minuto"," minute"):uiText(" minutos"," minutes"))+uiText(" de inatividade"," of inactivity")]),p.idleMinutes||5)}</select>
      <button data-a="unload" class="secondary" ${busy||sending?'disabled':''}>${uiText("Libertar memória","Free memory")}</button></div>
      <small id="modelLoadState" role="status"></small>
    </div>
    <div data-pane="personal" hidden>
      <label for="instructions">${uiText("Instruções pessoais","Custom instructions")}</label><textarea id="instructions" maxlength="1600" rows="4" placeholder="${uiText("Ex. Responde em português europeu e usa exemplos curtos.","e.g. Reply in English and use short examples.")}">${esc(p.instructions)}</textarea>
      <small>${uiText("Aplicam-se a todas as conversas neste Mac.","These apply to all chats on this Mac.")}</small>
      <label>${uiText("Memória pessoal","Personal memory")}</label>
      <small>${p.memoryEnabled?uiText("Ativa","Enabled"):uiText("Desativada","Disabled")} ${uiText("· Só é guardado o que escolheres. As memórias podem ser globais ou deste projeto.","· Only items you choose are saved. Memories can be global or specific to this project.")}</small>
      <button data-a="memories" class="secondary">${icon('brain',16)} ${uiText("Gerir memórias","Manage memories")}</button>
    </div>
    <div data-pane="privacy" hidden>
      ${vaultSettings()}
      <label>${uiText("Dados neste Mac","Data on this Mac")}</label><small>${uiText("As conversas, as imagens e o conteúdo dos anexos ficam em ~/Library/Application Support/Orchard AI. Apagar uma conversa remove os respetivos anexos e imagens da galeria. A biblioteca pertence ao projeto. Retirar um documento mantém os excertos já guardados em conversas.","Chats, images and attachments are stored in ~/Library/Application Support/Orchard AI. Deleting a chat also removes its attachments and gallery images. The library belongs to the project. Removing a document keeps excerpts already saved in chats.")}</small>
      <label>${uiText("Acesso à Internet","Internet access")}</label><small>${uiText("Os modelos, a leitura de texto e a criação de imagens funcionam localmente. Podes rever os termos antes de pesquisar. Uma automatização autorizada pode visitar a página aprovada enquanto estiver ativa.","Models, text reading and image generation run locally. You can review search terms before sending them. An authorized automation can visit an approved page while active.")}</small>
      <label>${uiText("Projetos","Projects")}</label><small>${uiText("O Agente lê a pasta associada. O Programador trabalha numa cópia. A app pede confirmação antes de aplicar alterações.","Agent reads the linked folder. Developer works on a copy. Orchard asks for approval before applying changes.")}</small>
    </div>
    <div data-pane="advanced" hidden>
      <label for="hook">${uiText("Automatização local com n8n · opcional","Local n8n automation · optional")}</label>
      <input id="hook" maxlength="230" placeholder="/webhook/orchard" value="${esc(p.webhook)}">
      <small>${uiText("Apenas o caminho do fluxo na porta 5678. Cada envio requer confirmação. Deixa vazio para desativar.","Enter only the workflow path on port 5678. Each request requires approval. Leave blank to disable.")}</small>
      ${recoverySettings()}
      <label>Orchard AI · Orchard Works</label>
      <small>${uiText("© 2026 André Pereira. Todos os direitos reservados. Os componentes de terceiros mantêm as respetivas licenças.","© 2026 André Pereira. All rights reserved. Third-party components retain their own licenses.")}</small>
    </div>
    ${bar('submit',uiText("Guardar","Save"),false,'<small>Orchard AI 3.9.0</small><div class="fill"></div>')}`,
    async()=>{
      const fields={theme:$('#theme').value,fontSize:$('#fontSize').value,webhook:$('#hook').value,instructions:$('#instructions').value}
      const auto=$('#autoModel').checked
      if(auto!==!!state.prefs.autoModel)fields.autoModel=auto
      if(!auto&&!$('#pmodel').disabled&&$('#pmodel').value!==state.prefs.model)fields.model=$('#pmodel').value
      if($('#preloadModel').checked!==!!state.prefs.preloadModel)fields.preloadModel=$('#preloadModel').checked
      if($('#idleMinutes')&&Number($('#idleMinutes').value)!==state.prefs.idleMinutes)fields.idleMinutes=Number($('#idleMinutes').value)
      const language=$('#uiLanguage').value
      await checkLanguageChange(language)
      await prefs(fields)
      if(language!==uiChoice)return changeUILanguage(language)
      modal.close();render();box.focus()
    },'settings',true)
  settingsTab('general')
  const status=$('#artStatus')
  bindModelSettings()
  displayPreparation()
  rpc('imageSupport').then(r=>status.textContent=r.available?uiText("DreamShaper v8 · Gerador local disponível.","DreamShaper v8 · Local generator available."):uiText("Gerador opcional ausente. Consulta o guia de instalação.","Optional generator not installed. See the installation guide.")).catch(()=>{})
  const formState=()=>JSON.stringify($$('#modal input,#modal select,#modal textarea').map(el=>el.type==='checkbox'?el.checked:el.value))
  const initial=formState()
  // These dialogs replace Settings. Keep the form intact until it is saved
  // or explicitly cancelled, just as when managing memories.
  for(const button of $$('#modal [data-a]')){
    if(!['memories','restoreApp','restoreCode','vaultLock','vaultEnable','vaultDisable','vaultChange'].includes(button.dataset.a))continue
    button.onclick=e=>{
      if(formState()===initial)return
      e.stopPropagation()
      showToast(uiText("Guarda ou cancela as alterações às definições antes de continuar.","Save or discard settings changes before continuing."))
    }
  }
}

function thumbnail(jpeg){
  return `<img alt="" class="thumb" src="data:image/jpeg;base64,${esc(jpeg)}">`
}

function attachmentView(doc){
  const name=`<span class="ell">${esc(doc.name)}</span>`
  if(doc.thumb)return `<button class="file" data-a="preview" data-id="${esc(doc.id)}" title="${uiText("Ver imagem","View image")}">${thumbnail(doc.thumb)}${name}${doc.ocr?' · OCR':''}</button>`
  return `<span class="file" title="${Number(doc.chars)} ${uiText("caracteres","characters")}">${icon('doc',15)}${name}${doc.ocr?' · OCR':''}</span>`
}

function artView(art){
  return `<button data-a="artOpen" data-id="${esc(art.id)}" class="artCard" title="${uiText("Ampliar imagem","Enlarge image")}">
    <img alt="${uiText("Imagem gerada","Generated image")}" width="${Number(art.width)}" height="${Number(art.height)}" loading="lazy" src="data:image/jpeg;base64,${esc(art.thumb)}">
  </button>`
}

let pictureObserver
function watchImages(){
  pictureObserver?.disconnect()
  if(!$('.artCard'))return
  pictureObserver=new IntersectionObserver(entries=>{
    for(const entry of entries){
      if(!entry.isIntersecting)continue
      const button=entry.target
      pictureObserver.unobserve(button)
      rpc('art',{artId:button.dataset.id}).then(({image})=>{
        if(button.isConnected)button.querySelector('img').src='data:image/png;base64,'+image
      }).catch(()=>{})
    }
  },{root:thread})
  for(const button of $$('.artCard'))pictureObserver.observe(button)
}

let pageOfArt=[], artOffset=0, creating=false
async function gallery(offset=0){
  const rows=await rpc('gallery',{offset,limit:13})
  pageOfArt=rows.slice(0,12)
  artOffset=offset
  if(!rows.length&&offset>0)return gallery(offset-12)
  const grid=pageOfArt.map(art=>`<button data-a="artOpen" data-id="${esc(art.id)}" title="${esc(art.prompt)}">${thumbnail(art.thumb)}
    <span class="ell">${esc(art.prompt)}</span><small class="ell">${esc(art.style)} · ${art.width} × ${art.height}</small></button>`).join('')
  dialog(uiText("Imagens","Images"),`<div class="galleryHead"><div class="fill"><strong>${uiText("Galeria local","Local gallery")}</strong><small>${uiText("Imagens criadas em todos os projetos","Images created across all projects")}</small></div>
    <button class="primary" data-a="createArt" ${busy||sending||mic?'disabled':''}>${icon('wand',16)} ${uiText("Criar imagem","Create image")}</button></div>
    ${grid?`<div class="galleryGrid">${grid}</div>`:uiText("<div class=\"galleryEmpty\"><img alt=\"\" src=\"pomar.svg\"><strong>A tua galeria começa aqui</strong><small>Descreve uma ideia e escolhe um estilo.</small></div>","<div class=\"galleryEmpty\"><img alt=\"\" src=\"pomar.svg\"><strong>Your gallery starts here</strong><small>Describe an idea and pick a style.</small></div>")}
    ${offset||rows.length>12?`<div class="bar"><button class="secondary" data-a="gallery" data-id="${offset-12}" ${!offset?'disabled':''}>${uiText("Anterior","Previous")}</button><button class="secondary" data-a="gallery" data-id="${offset+12}" ${rows.length<13?'disabled':''}>${uiText("Seguinte","Next")}</button></div>`:''}`,'gallery',true)
}

async function newArt(initial=''){
  if(busy||sending||mic||creating)throw Error(uiText("Termina primeiro a tarefa em curso.","Finish the current task first."))
  const support=await rpc('imageSupport')
  if(!support.available)return dialog(uiText("Gerador de imagens","Image generator"),`<p>${uiText("O gerador opcional precisa do Draw Things CLI e do modelo DreamShaper v8 instalados neste Mac. Consulta a secção Imagens do guia Começar.md.","The optional generator requires the Draw Things CLI and DreamShaper v8 on this Mac. See Images in Começar.md.")}</p><div class="bar"><button class="secondary" data-a="close">${uiText("Fechar","Close")}</button></div>`)
  const useDraft=!initial&&!draft().entry&&!draft().docs.length&&!programmer
  const value=initial||(useDraft?draft().text:'')
  form(uiText("Criar imagem","Create image"),`<label for="artPrompt">${uiText("O que imaginas?","What do you imagine?")}</label>
    <textarea id="artPrompt" autofocus maxlength="1200" rows="4" placeholder="${uiText("Uma casa branca num pomar ao pôr do sol…","A white house in an orchard at sunset…")}">${esc(value.slice(0,1200))}</textarea>
    <div class="line"><div class="fill"><label for="artStyle">${uiText("Estilo","Style")}</label><select id="artStyle">${support.styles.map(s=>`<option>${esc(s)}</option>`).join('')}</select></div>
    <div class="fill"><label for="artShape">${uiText("Formato","Format")}</label><select id="artShape">
      <option value="square">${uiText("Quadrado · 512 × 512","Square · 512 × 512")}</option><option value="landscape">${uiText("Horizontal · 640 × 448","Landscape · 640 × 448")}</option><option value="portrait">${uiText("Vertical · 448 × 640","Portrait · 448 × 640")}</option>
    </select></div></div>
    ${support.translate?uiText("<label class=\"translate\"><input id=\"translate\" type=\"checkbox\" checked> Adaptar a descrição para inglês com o Qwen 4B</label>","<label class=\"translate\"><input id=\"translate\" type=\"checkbox\" checked> Adapt the description into English with Qwen 4B</label>"):''}
    <small>${uiText("DreamShaper v8 · Geração local. A imagem fica na galeria e","DreamShaper v8 · Generated locally. The image is saved in the gallery and")} ${programmer||!cid?uiText("numa nova conversa","in a new chat"):uiText("na conversa atual","in the current chat")} ${uiText("de «","in “")}${esc(project().name)}${uiText("»","”")}.</small>
    ${bar('submit',uiText("Criar imagem","Create image"))}`,async()=>{
      const text=$('#artPrompt').value.trim(),style=$('#artStyle').value,shape=$('#artShape').value
      if(!text)throw Error(uiText("Escreve uma descrição.","Enter a description."))
      const translate=!!$('#translate')?.checked
      const dest=programmer?null:cid, projectId=pid, original=draft()
      creating=true
      modal.oncancel=e=>{e.preventDefault();perform(cancelCreation)}
      dialog(uiText("A criar imagem","Creating image"),`<div class="artWait"><img alt="" src="pomar.svg"><div class="progress">${esc(style)} ${uiText("· A processar neste Mac","· Processing on this Mac")}</div><small>${uiText("O modelo de conversa será libertado para poupar memória.","The chat model will be unloaded to save memory.")}</small></div>
        <div class="bar"><button class="secondary" data-a="cancelArt">${uiText("Cancelar criação","Cancel generation")}</button></div>`,'creating')
      modal.querySelector('[data-a=close]').hidden=true
      try{
        const result=await rpc('createImage',{text,style,shape,translate})
        state.loaded=null
        const saved=await rpc('addArt',{pid:projectId,cid:dest,prompt:text,style,...result})
        state=saved.state
        if(useDraft&&original.text.trim()===text)original.text=''
        modal.close()
        await openChat(saved.cid)
      }catch(e){
        modal.close()
        creating=false
        modal.oncancel=null
        if(!/cancelada|cancelled|canceled/i.test(e.message))await newArt(text)
        throw e
      }finally{creating=false;modal.oncancel=null}
    },'artForm',true)
}

async function cancelCreation(){
  if(!creating)return
  const btn=$('[data-a=cancelArt]')
  if(btn){btn.disabled=true;btn.textContent=uiText("A cancelar…","Canceling…")}
  await rpc('cancelImage')
}

async function openArt(id){
  const item=pageOfArt.find(a=>a.id===id)||turns.find(t=>t.id===id)?.meta.art
  if(!item)return
  const text=item.prompt||turns[turns.findIndex(t=>t.id===id)-1]?.text||''
  const {image}=await rpc('art',{artId:id})
  dialog(item.style,`<div class="imageViewer"><img alt="${esc(text)}" src="data:image/png;base64,${esc(image)}"></div>
    <div class="artCaption value">${esc(text)}</div>
    <div class="bar"><button title="${uiText("Apagar imagem","Delete image")}" class="icon red" data-a="artRemove" data-id="${esc(id)}">${icon('trash',17)}</button>
    <button class="icon" title="${uiText("Voltar à galeria","Back to gallery")}" data-a="gallery" data-id="${artOffset}">${icon('image',17)}</button>
    <div class="fill"></div><button class="secondary" data-a="artRemix" data-id="${esc(id)}">${uiText("Variar","Create variation")}</button>
    <button class="primary" data-a="artSave" data-id="${esc(id)}">${icon('download',16)} ${uiText("Guardar PNG","Save PNG")}</button></div>`,'artView',true)
}

async function studioAction(a,id,el){
  switch(a){
    case 'pickImage':return attach(await rpc('pickFiles'))
    case 'preview':{
      const data=await rpc('preview',{doc:id})
      return dialog(uiText("Imagem anexada","Attached image"),`<div class="imageViewer"><img alt="${uiText("Anexo","Attachment")}" src="data:image/jpeg;base64,${esc(data)}"></div>`,'imagePreview',true)
    }
    case 'gallery':return gallery(Math.max(0,Number(id)||0))
    case 'createArt':return newArt()
    case 'cancelArt':return cancelCreation()
    case 'artOpen':return openArt(id)
    case 'artSave':{
      const {image}=await rpc('art',{artId:id})
      if(await rpc('saveImage',{title:'Orchard-'+id.slice(0,8),image}))showToast(uiText("Imagem guardada.","Image saved."))
      break
    }
    case 'artRemix':return newArt($('.artCaption').textContent)
    case 'artRemove':return confirmAction(uiText("Apagar esta imagem?","Delete this image?"),uiText("A imagem será removida da galeria e da conversa. A descrição mantém-se.","This removes the image from the gallery and the chat. The description stays."),uiText("Apagar","Delete"),async()=>{
      state=await rpc('deleteArt',{artId:id})
      if(cid)turns=await rpc('turns',{cid})
      render();await gallery(artOffset)
    },true)
  }
}
