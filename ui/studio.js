'use strict'

function toolsMenu(el){
  const tools=[
    ['center','sidebar','Ferramentas','','Documentos, voz e regras do projeto'],
    ['attach','doc','Anexar ficheiros','','Documentos, dados e código · ⌘O'],
    ['bookshelf','book','Biblioteca','','Fontes deste projeto'],
    ['pickImage','image','Analisar imagem','','Também podes colar com ⌘V']
  ]
  if(!programmer)tools.push(
    ['createArt','wand','Criar imagem'],
    ['pickWeb','globe','Pesquisar na Internet','','',draft().entry===WEB],
    ['pickTerminal','terminal','Terminal','','',draft().entry===RUN],
    ['files','folder','Organizar ficheiros','','Na pasta original']
  )
  if(state.orchardSource&&project().folder!==state.orchardSource)
    tools.push(['orchardProject','code','Desenvolver o Orchard AI'])
  menu(el,tools,true)
}

function settingsTab(key){
  for(const tab of $$('.settingsTabs button'))tab.setAttribute('aria-pressed',String(tab.dataset.id===key))
  for(const panel of $$('[data-pane]'))panel.hidden=panel.dataset.pane!==key
}

function settings(){
  const p=state.prefs
  const options=(items,selected)=>items.map(([id,text])=>`<option value="${esc(id)}" ${selected===id?'selected':''}>${esc(text)}</option>`).join('')
  const tabs=[['general','Geral'],['models','Modelos'],['personal','Personalização'],['privacy','Privacidade'],['advanced','Avançado']]
  form('Definições',`
    <div class="settingsTabs">${tabs.map(([id,text])=>`<button data-a="settingsTab" data-id="${id}">${text}</button>`).join('')}</div>
    <div data-pane="general">
      <div class="line"><div class="fill"><label for="theme">Aspeto</label><select id="theme">${options([['system','Sistema'],['light','Claro'],['dark','Escuro']],p.theme)}</select></div>
      <div class="fill"><label for="fontSize">Texto das conversas</label><select id="fontSize">${options([['compact','Pequeno'],['normal','Normal'],['large','Grande']],p.fontSize)}</select></div></div>
      <label>Atalhos</label><div class="keyGuide">${[['Nova conversa','⌘N'],['Pesquisar','⌘K'],['Anexar','⌘O'],['Colar imagem','⌘V'],['Barra lateral','⌘B'],['Interromper','Esc']].map(([label,key])=>`<span>${label}<kbd>${key}</kbd></span>`).join('')}</div>
    </div>
    <div data-pane="models" hidden>
      <div class="modelTop"><label for="pmodel">Modelo local</label>
        <label class="modelAuto"><input id="autoModel" type="checkbox" role="switch" ${p.autoModel?'checked':''}> Escolha automática</label>
      </div>
      <select id="pmodel" aria-describedby="modelDetail" ${state.models.length?'':'disabled'}>${state.models.length?options(state.models.map(m=>[m,modelLabel(m)]),p.model):'<option value="">Sem modelos</option>'}</select>
      <small id="modelDetail"></small>
      <div class="modelTools">
        <button class="secondary" data-a="modelManager" ${busy||sending?'disabled':''}>${icon('settings',16)} Gerir modelos</button>
        <button class="secondary" data-a="modelTests" ${busy||sending?'disabled':''}>${icon('cpu',16)} Desempenho e recursos</button>
      </div>
      <label>Imagens</label><small>Os modelos originais 4B e 9B analisam imagens. As variantes de texto recebem o texto reconhecido no Mac.</small>
      <small id="artStatus"></small>
      <label class="modelAuto preloadChoice"><input id="preloadModel" type="checkbox" role="switch" aria-describedby="preloadHelp" ${p.preloadModel?'checked':''}> Preparar o modelo ao abrir</label>
      <small id="preloadHelp">Usa memória para reduzir a espera inicial. Só prepara um modelo local instalado. Em Automático, prepara a última escolha manual.</small>
      <label for="idleMinutes">Libertar o modelo após</label>
      <div class="line modelIdle"><select id="idleMinutes">${options([1,5,10,15].map(n=>[n,n+(n===1?' minuto':' minutos')+' de inatividade']),p.idleMinutes||5)}</select>
      <button data-a="unload" class="secondary" ${busy||sending?'disabled':''}>Libertar memória</button></div>
      <small id="modelLoadState" role="status"></small>
    </div>
    <div data-pane="personal" hidden>
      <label for="instructions">Instruções pessoais</label><textarea id="instructions" maxlength="1600" rows="4" placeholder="Ex. Responde em português europeu e usa exemplos curtos.">${esc(p.instructions)}</textarea>
      <small>Aplicam-se a todas as conversas neste Mac.</small>
      <label>Memória pessoal</label>
      <small>${p.memoryEnabled?'Ativa':'Desativada'} · Só é guardado o que escolheres. As memórias podem ser globais ou deste projeto.</small>
      <button data-a="memories" class="secondary">${icon('brain',16)} Gerir memórias</button>
    </div>
    <div data-pane="privacy" hidden>
      ${vaultSettings()}
      <label>Dados neste Mac</label><small>As conversas, as imagens e o conteúdo dos anexos ficam em ~/Library/Application Support/Orchard AI. Apagar uma conversa remove os respetivos anexos e imagens da galeria. A biblioteca pertence ao projeto. Retirar um documento mantém os excertos já guardados em conversas.</small>
      <label>Acesso à Internet</label><small>Os modelos, a leitura de texto e a criação de imagens funcionam localmente. Podes rever os termos antes de pesquisar. Uma automatização autorizada pode visitar a página aprovada enquanto estiver ativa.</small>
      <label>Projetos</label><small>O Agente lê a pasta associada. O Programador trabalha numa cópia. A app pede confirmação antes de aplicar alterações.</small>
    </div>
    <div data-pane="advanced" hidden>
      <label for="hook">Automatização local com n8n · opcional</label>
      <input id="hook" maxlength="230" placeholder="/webhook/orchard" value="${esc(p.webhook)}">
      <small>Apenas o caminho do fluxo na porta 5678. Cada envio requer confirmação. Deixa vazio para desativar.</small>
      ${recoverySettings()}
      <label>Orchard AI · Orchard Works</label>
      <small>© 2026 André Pereira. Todos os direitos reservados. Os componentes de terceiros mantêm as respetivas licenças.</small>
    </div>
    ${bar('submit','Guardar',false,'<small>Orchard AI 3.3.0</small><div class="fill"></div>')}`,
    async()=>{
      const fields={theme:$('#theme').value,fontSize:$('#fontSize').value,webhook:$('#hook').value,instructions:$('#instructions').value}
      const auto=$('#autoModel').checked
      if(auto!==!!state.prefs.autoModel)fields.autoModel=auto
      if(!auto&&!$('#pmodel').disabled&&$('#pmodel').value!==state.prefs.model)fields.model=$('#pmodel').value
      if($('#preloadModel').checked!==!!state.prefs.preloadModel)fields.preloadModel=$('#preloadModel').checked
      if($('#idleMinutes')&&Number($('#idleMinutes').value)!==state.prefs.idleMinutes)fields.idleMinutes=Number($('#idleMinutes').value)
      await prefs(fields)
      modal.close();render();box.focus()
    },'settings',true)
  settingsTab('general')
  const status=$('#artStatus')
  bindModelSettings()
  displayPreparation()
  rpc('imageSupport').then(r=>status.textContent=r.available?'DreamShaper v8 · Gerador local disponível.':'Gerador opcional ausente. Consulta o guia de instalação.').catch(()=>{})
  const formState=()=>JSON.stringify($$('#modal input,#modal select,#modal textarea').map(el=>el.type==='checkbox'?el.checked:el.value))
  const initial=formState()
  modal.querySelector('[data-a=memories]').onclick=e=>{
    if(formState()===initial)return
    e.stopPropagation()
    showToast('Guarda ou cancela as alterações às definições antes de gerir as memórias.')
  }
}

function thumbnail(jpeg){
  return `<img alt="" class="thumb" src="data:image/jpeg;base64,${esc(jpeg)}">`
}

function attachmentView(doc){
  const name=`<span class="ell">${esc(doc.name)}</span>`
  if(doc.thumb)return `<button class="file" data-a="preview" data-id="${esc(doc.id)}" title="Ver imagem">${thumbnail(doc.thumb)}${name}${doc.ocr?' · OCR':''}</button>`
  return `<span class="file" title="${Number(doc.chars)} caracteres">${icon('doc',15)}${name}${doc.ocr?' · OCR':''}</span>`
}

function artView(art){
  return `<button data-a="artOpen" data-id="${esc(art.id)}" class="artCard" title="Ampliar imagem">
    <img alt="Imagem gerada" width="${Number(art.width)}" height="${Number(art.height)}" loading="lazy" src="data:image/jpeg;base64,${esc(art.thumb)}">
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
  dialog('Imagens',`<div class="galleryHead"><div class="fill"><strong>Galeria local</strong><small>Imagens criadas em todos os projetos</small></div>
    <button class="primary" data-a="createArt" ${busy||sending||mic?'disabled':''}>${icon('wand',16)} Criar imagem</button></div>
    ${grid?`<div class="galleryGrid">${grid}</div>`:'<div class="galleryEmpty"><img alt="" src="pomar.svg"><strong>A tua galeria começa aqui</strong><small>Descreve uma ideia e escolhe um estilo.</small></div>'}
    ${offset||rows.length>12?`<div class="bar"><button class="secondary" data-a="gallery" data-id="${offset-12}" ${!offset?'disabled':''}>Anterior</button><button class="secondary" data-a="gallery" data-id="${offset+12}" ${rows.length<13?'disabled':''}>Seguinte</button></div>`:''}`,'gallery',true)
}

async function newArt(initial=''){
  if(busy||sending||mic||creating)throw Error('Termina primeiro a tarefa em curso.')
  const support=await rpc('imageSupport')
  if(!support.available)return dialog('Gerador de imagens',`<p>O gerador opcional precisa do Draw Things CLI e do modelo DreamShaper v8 instalados neste Mac. Consulta a secção Imagens do guia Começar.md.</p><div class="bar"><button class="secondary" data-a="close">Fechar</button></div>`)
  const useDraft=!initial&&!draft().entry&&!draft().docs.length&&!programmer
  const value=initial||(useDraft?draft().text:'')
  form('Criar imagem',`<label for="artPrompt">O que imaginas?</label>
    <textarea id="artPrompt" autofocus maxlength="1200" rows="4" placeholder="Uma casa branca num pomar ao pôr do sol…">${esc(value.slice(0,1200))}</textarea>
    <div class="line"><div class="fill"><label for="artStyle">Estilo</label><select id="artStyle">${support.styles.map(s=>`<option>${esc(s)}</option>`).join('')}</select></div>
    <div class="fill"><label for="artShape">Formato</label><select id="artShape">
      <option value="square">Quadrado · 512 × 512</option><option value="landscape">Horizontal · 640 × 448</option><option value="portrait">Vertical · 448 × 640</option>
    </select></div></div>
    ${support.translate?'<label class="translate"><input id="translate" type="checkbox" checked> Adaptar a descrição para inglês com o Qwen 4B</label>':''}
    <small>DreamShaper v8 · Geração local. A imagem fica na galeria e ${programmer||!cid?'numa nova conversa':'na conversa atual'} de «${esc(project().name)}».</small>
    ${bar('submit','Criar imagem')}`,async()=>{
      const text=$('#artPrompt').value.trim(),style=$('#artStyle').value,shape=$('#artShape').value
      if(!text)throw Error('Escreve uma descrição.')
      const translate=!!$('#translate')?.checked
      const dest=programmer?null:cid, projectId=pid, original=draft()
      creating=true
      modal.oncancel=e=>{e.preventDefault();perform(cancelCreation)}
      dialog('A criar imagem',`<div class="artWait"><img alt="" src="pomar.svg"><div class="progress">${esc(style)} · A processar neste Mac</div><small>O modelo de conversa será libertado para poupar memória.</small></div>
        <div class="bar"><button class="secondary" data-a="cancelArt">Cancelar criação</button></div>`,'creating')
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
        if(!/cancelada/i.test(e.message))await newArt(text)
        throw e
      }finally{creating=false;modal.oncancel=null}
    },'artForm',true)
}

async function cancelCreation(){
  if(!creating)return
  const btn=$('[data-a=cancelArt]')
  if(btn){btn.disabled=true;btn.textContent='A cancelar…'}
  await rpc('cancelImage')
}

async function openArt(id){
  const item=pageOfArt.find(a=>a.id===id)||turns.find(t=>t.id===id)?.meta.art
  if(!item)return
  const text=item.prompt||turns[turns.findIndex(t=>t.id===id)-1]?.text||''
  const {image}=await rpc('art',{artId:id})
  dialog(item.style,`<div class="imageViewer"><img alt="${esc(text)}" src="data:image/png;base64,${esc(image)}"></div>
    <div class="artCaption value">${esc(text)}</div>
    <div class="bar"><button title="Apagar imagem" class="icon red" data-a="artRemove" data-id="${esc(id)}">${icon('trash',17)}</button>
    <button class="icon" title="Voltar à galeria" data-a="gallery" data-id="${artOffset}">${icon('image',17)}</button>
    <div class="fill"></div><button class="secondary" data-a="artRemix" data-id="${esc(id)}">Variar</button>
    <button class="primary" data-a="artSave" data-id="${esc(id)}">${icon('download',16)} Guardar PNG</button></div>`,'artView',true)
}

async function studioAction(a,id,el){
  switch(a){
    case 'pickImage':return attach(await rpc('pickFiles'))
    case 'preview':{
      const data=await rpc('preview',{doc:id})
      return dialog('Imagem anexada',`<div class="imageViewer"><img alt="Anexo" src="data:image/jpeg;base64,${esc(data)}"></div>`,'imagePreview',true)
    }
    case 'gallery':return gallery(Math.max(0,Number(id)||0))
    case 'createArt':return newArt()
    case 'cancelArt':return cancelCreation()
    case 'artOpen':return openArt(id)
    case 'artSave':{
      const {image}=await rpc('art',{artId:id})
      if(await rpc('saveImage',{title:'Orchard-'+id.slice(0,8),image}))showToast('Imagem guardada.')
      break
    }
    case 'artRemix':return newArt($('.artCaption').textContent)
    case 'artRemove':return confirmAction('Apagar esta imagem?','A imagem será removida da galeria e da conversa. A descrição mantém-se.','Apagar',async()=>{
      state=await rpc('deleteArt',{artId:id})
      if(cid)turns=await rpc('turns',{cid})
      render();await gallery(artOffset)
    },true)
  }
}
