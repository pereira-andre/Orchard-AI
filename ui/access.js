'use strict'
// Entrada rápida e voz. As entradas externas chegam ao rascunho para revisão.
// A conversa por voz é a única via de envio automático, ativada por sessão.
const orchardAccess=(()=>{
  let session=null, importJob=null, queued='', crop=null
  const desktop=()=>state?.platform==='desktop'
  const ownModal=()=>modal.open&&modal.dataset.kind==='access'
  const action=(id,label,style='secondary')=>`<button type="button" class="${style}" data-access="${id}">${label}</button>`
  const item=(id,symbol,name,detail)=>`<button type="button" data-access="${id}">${icon(symbol,19)}<span><strong>${name}</strong><small>${detail}</small></span></button>`
  function page(title,body){dialog(title,body,'access',true)}
  const footer=(id,text)=>`<div class="bar">${action('back',uiText('Voltar','Back'))}${action(id,text,'primary')}</div>`
  async function panel(){
    if(!state)return
    if(session)end()
    const pc=desktop(), key=pc?uiText('Ctrl + Shift + Espaço','Ctrl + Shift + Space'):uiText('⌥ Espaço','⌥ Space')
    page(uiText('Acesso rápido e voz','Quick access and voice'),`
      <div class="accessGrid">
        ${item('accessQuick','external',uiText('Acesso rápido','Quick access'),uiText('Cola ou escreve um texto para traduzir, explicar, corrigir ou resumir.','Paste or type text to translate, explain, proofread or summarize.'))}
        ${item('screen','image',uiText('Capturar região','Capture region'),uiText('Escolhe uma parte do ecrã para anexar à conversa.','Choose part of your screen to attach to the chat.'))}
        ${item('voice','mic',uiText('Conversa por voz','Voice chat'),uiText('Fala em português e ouve as respostas, uma de cada vez.','Speak in English and hear each reply aloud.'))}
        ${item('transcript','audio',uiText('Transcrever gravação','Transcribe a recording'),uiText('Converte o áudio de um ficheiro local em texto editável.','Turn audio from a local file into editable text.'))}
      </div>
      <div class="accessSwitch">${icon('wand',18)}<span><strong>${uiText('Atalho global ·','Global shortcut ·')} ${key}</strong>
        <small>${uiText('Abre o painel sobre outras aplicações até bloqueares o cofre ou saíres do Orchard.','Open the panel over other apps until you lock the vault or quit Orchard.')}</small></span>
        <button data-access="accessShortcut" class="secondary" role="switch" aria-checked="false" disabled>${uiText('Ativar','Enable')}</button>
      </div>
      ${pc?`<small class="accessHelp">${uiText('Copia a seleção na aplicação de origem. No painel flutuante, cola com Ctrl + V.','Copy the selection in the source app. Press Ctrl + V in the floating panel to paste it.')}</small>`:
        `<h3 class="accessSubtitle">${uiText('Aplicações do Mac','System apps')}</h3><div class="accessOptions">
          ${action('note',icon('pen',15)+uiText(' Criar nota',' Create note'))}${action('calendar',icon('clock',15)+uiText(' Criar evento',' Create event'))}${action('shortcut',icon('external',15)+uiText(' Executar atalho',' Run shortcut'))}</div>
          <small class="accessHelp">${uiText('Seleciona texto noutra aplicação e escolhe Serviços → Perguntar ao Orchard AI. No Finder, usa Serviços → Anexar ao Orchard AI.','Select text in another app and choose Services → Ask Orchard AI. In Finder, choose Services → Attach to Orchard AI.')}</small>`}
    `)
    const control=$('[data-access=accessShortcut]')
    const info=await rpc('accessInfo')
    syncSwitch(control,info.shortcut)
  }
  function syncSwitch(el,active){
    el.textContent=active?uiText('Desativar','Disable'):uiText('Ativar','Enable')
    el.setAttribute('aria-checked',String(active))
    el.disabled=false
  }
  function showText(text,title=uiText('Acesso rápido','Quick access')){
    if(!state)return
    const available=Math.max(0,12000-draft().text.length-(draft().text?2:0))
    page(title,`<p>${uiText('Confere o texto antes de o juntares ao rascunho da conversa em «','Review the text before adding it to your draft in «')}${esc(project().name)}».</p>
      <textarea class="accessWords" aria-label="${uiText('Texto a rever','Text to review')}" id="accessWords" rows="9"></textarea>
      <small id="accessLimit"></small>
      <div class="bar">${action('copy',uiText('Copiar tudo','Copy all'))}<div class="fill"></div>
        <button data-a="close" class="secondary">${uiText('Fechar','Close')}</button>${action('compose',uiText('Juntar ao rascunho','Add to draft'),'primary')}</div>`)
    const field=$('#accessWords')
    field.value=text
    field.oninput=()=>{
      const count=field.value.trim().length
      $('#accessLimit').textContent=count>available?uiText('O rascunho admite mais ','The draft has room for ')+available+uiText(' caracteres. Reduz o texto ou copia a transcrição completa.',' more characters. Shorten the text or copy the full transcript.'):count+uiText(' de ',' of ')+available+uiText(' caracteres disponíveis',' characters available')
      $('[data-access=compose]').disabled=!count||count>available
    }
    field.oninput()
  }
  function compose(){
    const text=$('#accessWords').value.trim(),d=draft()
    if(!text)return
    if(d.entry||agent||programmer||d.team||mic)throw Error(uiText('Copia o texto e muda para uma conversa normal.','Copy the text and switch to a regular chat.'))
    const next=[d.text,text].filter(Boolean).join('\n\n')
    if(next.length>12000)throw Error(uiText('O rascunho já não tem espaço suficiente.','There is no longer enough room in the draft.'))
    d.text=next
    modal.close()
    composer()
    box.dispatchEvent(new Event('input',{bubbles:true}))
    box.focus()
  }
  function integration(kind){
    const type={note:uiText('Criar uma nota','Create a note'),calendar:uiText('Adicionar ao calendário','Add to calendar'),shortcut:uiText('Executar um atalho','Run a shortcut')}[kind]
    const date=new Date(Date.now()+3600000)
    const local=new Date(date.getTime()-date.getTimezoneOffset()*60000).toISOString().slice(0,16)
    const fields={
      note:`<label for="accessValue">${uiText('Texto da nota','Note text')}</label><textarea rows="7" autofocus id="accessValue" maxlength="12000"></textarea>
        <small>${uiText('A nota será criada na conta predefinida das Notas. Esta conta pode estar sincronizada.','The note will be created in your default Notes account. This account may sync across devices.')}</small>`,
      calendar:`<label for="accessValue">${uiText('Título do evento','Event title')}</label><input autofocus id="accessValue" maxlength="160" placeholder="${uiText('Ex. Rever o relatório','e.g. Review report')}">
        <div class="line"><div class="fill"><label for="accessDate">${uiText('Início · hora local','Start · local time')}</label><input type="datetime-local" value="${local}" id="accessDate"></div>
        <div class="fill"><label for="accessMinutes">${uiText('Duração em minutos','Duration in minutes')}</label><input type="number" min="1" max="1440" id="accessMinutes" value="30"></div></div>
        <small>${uiText('Adiciona um evento ao calendário predefinido, sem consultar os teus outros eventos.','Add an event to your default calendar without reading other events.')}</small>`,
      shortcut:`<label for="accessValue">${uiText('Nome exato na app Atalhos','Exact name in Shortcuts')}</label><input id="accessValue" autofocus maxlength="160" placeholder="${uiText('Ex. Preparar reunião','e.g. Prepare meeting')}">
        <small>${uiText('Executa um atalho existente sem enviar a conversa. Revê as ações e os acessos na app Atalhos antes de continuar.','Run an existing shortcut without sending the chat. Review its actions and permissions in Shortcuts before continuing.')}</small>`
    }
    page(type,`<div id="accessIntegration" data-kind="${kind}">${fields[kind]}</div>${footer('integrate',uiText('Rever autorização','Review permissions'))}`)
    if(kind==='note')$('#accessValue').value=draft().text
  }
  async function integrate(){
    const form=$('#accessIntegration'),kind=form.dataset.kind,text=$('#accessValue').value.trim()
    if(!text)throw Error(uiText('Preenche o texto antes de continuar.','Enter text before continuing.'))
    const params={text,kind}
    if(kind==='calendar'){
      params.at=new Date($('#accessDate').value).getTime()
      params.minutes=Number($('#accessMinutes').value)
      if(!Number.isFinite(params.at)||!Number.isInteger(params.minutes)||params.minutes<1||params.minutes>1440)
        throw Error(uiText('Escolhe uma data e uma duração entre 1 e 1 440 minutos.','Choose a date and a duration between 1 and 1,440 minutes.'))
    }
    const accepted=await rpc('accessIntegration',params)
    if(form.isConnected&&accepted){
      modal.close()
      showToast({calendar:uiText('Evento criado.','Event created.'),note:uiText('Nota criada.','Note created.'),shortcut:uiText('Pedido entregue à app Atalhos.','Request sent to Shortcuts.')}[kind])
    }
  }
  async function transcribe(){
    if(importJob||mic||busy||sending)throw Error(uiText('Termina a tarefa atual antes de transcrever.','Finish your current task before transcribing.'))
    const job=importJob={}
    page(uiText('A transcrever','Transcribing'),`<p id="accessProgress" role="status">${uiText('Escolhe a gravação. O áudio é tratado neste computador.','Choose a recording. Audio is processed on this computer.')}</p>
      <div class="bar">${action('cancelTranscript',uiText('Cancelar','Cancel'))}</div>`)
    try{
      const text=await rpc('accessTranscribe')
      if(importJob!==job||!ownModal()||!$('#accessProgress'))return
      if(text)showText(text,uiText('Transcrição','Transcript'))
      else await panel()
    }catch(error){
      if(importJob!==job||!ownModal())return
      await panel()
      throw error
    }finally{if(importJob===job)importJob=null}
  }
  function cancelTranscript(){
    if(importJob){importJob=null;rpc('accessCancelTranscription').catch(()=>{})}
  }

  function canCapture(){
    if(mic||busy||sending||draft().entry||draft().docs.length>=6)throw Error(uiText('Usa uma conversa disponível com espaço para um anexo.','Open a chat with room for an attachment.'))
  }
  async function capture(){
    canCapture()
    const currentDraft=draft()
    modal.close()
    const url=await rpc('accessCapture')
    if(!desktop()||!url||currentDraft!==draft()||modal.open)return
    const img=new Image()
    if(!/^data:image\/png;base64,/.test(url))throw Error(uiText('Não consegui obter a imagem do ecrã.','Unable to capture the screen.'))
    img.src=url
    await img.decode()
    if(!state||currentDraft!==draft()||modal.open)return
    page(uiText('Selecionar região','Select region'),`<p>${uiText('Arrasta sobre a parte que queres anexar. A captura completa é descartada ao fechar.','Drag over the area to attach. Closing this window discards the full screenshot.')}</p>
      <canvas class="accessScreen" aria-label="${uiText('Pré-visualização do ecrã','Screen preview')}"></canvas><div class="bar">
        <button class="secondary" data-a="close">${uiText('Cancelar','Cancel')}</button>${action('crop',uiText('Anexar região','Attach region'),'primary')}</div>`)
    const canvas=$('.accessScreen'), ctx=canvas.getContext('2d')
    const button=$('[data-access=crop]')
    button.disabled=true
    canvas.width=img.width;canvas.height=img.height
    ctx.drawImage(img,0,0)
    const point=e=>{
      const r=canvas.getBoundingClientRect()
      return [Math.max(0,Math.min(canvas.width,Math.round((e.clientX-r.left)*canvas.width/r.width))),
        Math.max(0,Math.min(canvas.height,Math.round((e.clientY-r.top)*canvas.height/r.height)))]
    }
    let start
    canvas.onpointerdown=e=>{
      if(!e.isPrimary||e.button!==0)return
      e.preventDefault()
      canvas.setPointerCapture(e.pointerId)
      start=point(e)
      crop=null
      button.disabled=true
      ctx.drawImage(img,0,0)
    }
    canvas.onpointermove=e=>{
      if(!start||!canvas.hasPointerCapture(e.pointerId))return
      const [x,y]=point(e),left=Math.min(x,start[0]),top=Math.min(y,start[1])
      const w=Math.abs(x-start[0]),h=Math.abs(y-start[1])
      ctx.drawImage(img,0,0)
      ctx.fillStyle='rgba(0,0,0,.52)'
      ctx.fillRect(0,0,img.width,img.height)
      crop=null
      if(w>2&&h>2){
        ctx.drawImage(img,left,top,w,h,left,top,w,h)
        ctx.lineWidth=Math.max(2,canvas.width/300)
        ctx.strokeStyle='#7becbb'
        ctx.strokeRect(left,top,w,h)
        crop={img,left,top,w,h,currentDraft}
      }
    }
    canvas.onpointerup=e=>{
      if(!start)return
      canvas.onpointermove(e)
      start=null
      button.disabled=!crop
    }
    canvas.onpointercancel=()=>{start=null;crop=null;button.disabled=true}
  }
  function clearCrop(){
    crop=null
    const canvas=document.querySelector('canvas.accessScreen')
    if(canvas){canvas.width=canvas.height=0;canvas.remove()}
  }
  async function addCrop(){
    if(!crop)return
    const {img,left,top,w,h,currentDraft}=crop
    const region=document.createElement('canvas')
    region.width=w;region.height=h
    region.getContext('2d').drawImage(img,left,top,w,h,0,0,w,h)
    const image=await new Promise(resolve=>region.toBlob(resolve,'image/png'))
    if(!crop||!state||draft()!==currentDraft||!ownModal())return
    canCapture()
    const tokens=await rpc('accessImage',{image})
    clearCrop()
    modal.close()
    await attach(tokens)
    box.focus()
  }

  // Cada ciclo tem uma fase de escuta, uma de geração local e uma de leitura.
  // Os identificadores impedem uma resposta atrasada de reativar o microfone.
  function cleanDraft(){
    const d=draft()
    return !agent&&!programmer&&!d.entry&&!d.team&&!d.docs.length&&!d.book&&!d.text.trim()&&
      !(typeof smartVolatile!=='undefined'&&smartVolatile)&&
      !turns.some(t=>t.meta?.remote||t.meta?.agent||t.meta?.programmer||t.meta?.private||t.meta?.team)
  }
  function own(job){
    return session===job&&state&&!document.hidden&&!document.querySelector('dialog[open]')&&
      job.project===pid&&job.generation===gener
  }
  function stage(job,label,finish=false){
    job.status.textContent=label
    job.finish.hidden=!finish
    job.finish.disabled=false
  }
  function end(message=''){
    const job=session
    if(!job)return
    session=null
    clearTimeout(job.timer)
    clearTimeout(job.limit)
    clearTimeout(job.readLimit)
    job.panel.remove()
    if(mic===job)mic=null
    if(speaking===job.speech)speaking=null
    rpc('accessStop').catch(()=>{})
    if(state){composer();if(message)showToast(message)}
  }
  function failed(job,error){
    if(session===job)end(error?.message||uiText('A conversa por voz foi interrompida.','Voice chat stopped.'))
  }
  async function listen(job){
    if(!own(job)||busy||sending||mic||speaking||!cleanDraft()){end();return}
    if((await rpc('remoteStatus')).running){if(session===job)end(uiText('Termina o acesso remoto antes de conversar por voz.','End remote access before starting voice chat.'));return}
    if(!own(job)||busy||sending||mic||speaking||!cleanDraft()){if(session===job)end();return}
    job.phase='starting'
    mic=job
    composer()
    stage(job,uiText('A preparar o microfone…','Preparing microphone…'))
    await rpc('record')
    if(!own(job)){
      if(session===job)end()
      else if(!session&&!mic)rpc('accessStop').catch(()=>{})
      return
    }
    job.phase='listen'
    stage(job,uiText('A ouvir…','Listening…'),true)
    const start=Date.now()
    let lastVoice=0,frames=0
    const poll=async()=>{
      if(session!==job||job.phase!=='listen')return
      if(!own(job)||!cleanDraft()){end();return}
      const level=await rpc('accessLevel')
      if(session!==job||job.phase!=='listen')return
      const now=Date.now()
      if(level<0){end(uiText('O microfone ficou indisponível.','Microphone unavailable.'));return}
      if(level>.010){lastVoice=now;frames++}
      if(!lastVoice&&now-start>12000){end(uiText('Conversa por voz terminada por inatividade.','Voice chat ended due to inactivity.'));return}
      if(now-start>=24400||(frames>=2&&now-lastVoice>1550)){await finish(job);return}
      job.timer=setTimeout(()=>poll().catch(e=>failed(job,e)),245)
    }
    await poll()
  }
  async function finish(job){
    if(!own(job)||job.phase!=='listen')return
    clearTimeout(job.timer)
    job.phase='decode'
    stage(job,uiText('A transcrever…','Transcribing…'))
    const text=String(await rpc('stopRecord')).trim()
    if(session!==job)return
    if((await rpc('remoteStatus')).running){if(session===job)end(uiText('A sessão remota interrompeu a conversa por voz.','The remote session interrupted voice chat.'));return}
    if(!own(job)){if(job===session)end();return}
    if(!text||text.length>12000||!cleanDraft()||busy||sending||mic!==job){end();return}
    mic=null
    if(/^[/]/.test(text)){end(uiText('As ferramentas precisam de um pedido escrito.','Tools require a written request.'));return}
    draft().text=uiText('Por voz · ','Voice · ')+text
    job.phase='send'
    stage(job,uiText('A preparar a resposta…','Preparing a reply…'))
    await send()
    if(session!==job)return
    if(!busy||busy.proposal||busy.cid!==cid){end();return}
    job.chat=cid
    job.phase='answer'
  }
  async function read(job,e){
    if(!own(job)||job.phase!=='answer'||job.chat!==cid||busy||sending||!cleanDraft()||
       e.turn?.meta?.error||e.turn?.meta?.stopped||e.turn?.meta?.remote||e.turn?.meta?.private||
       e.turn?.meta?.agent||e.turn?.meta?.programmer||e.turn?.meta?.team||!e.turn?.text){if(job===session)end();return}
    job.phase='read'
    stage(job,uiText('A ler em voz alta…','Reading aloud…'))
    const node=document.createElement('div')
    node.innerHTML=md.render(e.turn.text)
    const text=node.textContent.trim().slice(0,60000)
    if(!text){end();return}
    job.speech=speaking=e.turn.id
    job.readLimit=setTimeout(()=>{if(session===job)end()},6*60*1000)
    await rpc('speak',{text})
  }
  function start(){
    if(session||busy||sending||mic||speaking||!cleanDraft())throw Error(uiText('Abre uma conversa normal sem rascunhos, sessões remotas ou ações de agentes.','Open a regular chat without drafts, remote sessions or agent actions.'))
    if(!state.models?.length)throw Error(uiText('Escolhe primeiro um modelo local instalado.','Choose an installed local model first.'))
    modal.close()
    const live=document.createElement('div')
    live.id='accessLive'
    live.innerHTML=icon('mic',18)+'<span aria-live="polite" role="status"></span>'+action('finishVoice',uiText('Terminei','Done'))+action('endVoice',uiText('Parar voz','Stop voice'))
    document.body.append(live)
    const job=session={panel:live,state:'continuous',project:pid,generation:gener,
      status:live.querySelector('span'),finish:live.querySelector('button')}
    job.limit=setTimeout(()=>{if(session===job)end(uiText('Conversa por voz terminada após 10 minutos.','Voice chat ended after 10 minutes.'))},10*60*1000)
    listen(job).catch(e=>failed(job,e))
  }

  function event(e){
    if(e.event==='accessError'){if(state)showToast(e.message);return}
    if(e.event==='accessProgress'){
      const label=$('#accessProgress')
      if(label&&importJob)label.textContent=uiText('A transcrever neste computador · ','Transcribing on this computer · ')+e.value+' %'
      return
    }
    if(['backendError','accessHidden'].includes(e.event)){
      end()
      cancelTranscript()
      queued=''
      clearCrop()
      return
    }
    if(e.event==='accessText'&&state&&typeof e.text==='string'){
      end()
      if(modal.open){
        queued=e.text
        showToast(uiText('Fecha esta janela para rever o texto do acesso rápido.','Close this window to review the quick access text.'))
      }else showText(e.text)
      return
    }
    const job=session
    if(!job)return
    if(e.event==='proposal'||e.event==='drop'){end();return}
    if(e.event==='end'&&e.cid===job.chat){
      queueMicrotask(()=>read(job,e).catch(err=>failed(job,err)))
    }
    if(e.event==='speechEnded'&&job.phase==='read'){
      clearTimeout(job.readLimit)
      if(e.failed){end(uiText('Verifica se tens uma voz local instalada.','Check that you have a local voice installed.'));return}
      job.phase='wait'
      stage(job,uiText('A preparar o microfone…','Preparing microphone…'))
      job.timer=setTimeout(()=>{if(session===job)listen(job).catch(err=>failed(job,err))},600)
    }
  }

  async function handle(id,el){
    switch(id){
      case 'back':return panel()
      case 'accessQuick':
        modal.close()
        return rpc('accessQuick')
      case 'accessShortcut':
        return syncSwitch(el,await rpc('accessShortcut',{enabled:el.getAttribute('aria-checked')!=='true'}))
      case 'copy':await rpc('copy',{text:$('#accessWords').value});showToast(uiText('Texto copiado.','Text copied.'));return
      case 'compose':return compose()
      case 'calendar':case 'note':case 'shortcut':return integration(id)
      case 'integrate':return integrate()
      case 'screen':
        canCapture()
        page(uiText('Capturar uma região','Capture a region'),`<p>${desktop()?uiText('Depois de autorizares, escolhe a região a recortar na pré-visualização do ecrã.','After granting permission, select the area to crop in the screen preview.'):uiText('A janela oculta-se enquanto selecionas a região. Prime Esc para cancelar. A imagem temporária é apagada após a leitura.','The window hides while you select a region. Press Esc to cancel. The temporary image is deleted after reading.')}</p>
          <p>${uiText('Revê o anexo no rascunho antes de o enviares. Evita capturar dados de acesso ou informação pessoal de terceiros.','Review the attachment in your draft before sending it. Avoid capturing credentials or other people\'s personal information.')}</p>${footer('accessCapture',uiText('Selecionar região','Select region'))}`)
        return
      case 'accessCapture':return capture()
      case 'crop':return addCrop()
      case 'transcript':
        page(uiText('Transcrever gravação','Transcribe a recording'),`<p>${uiText('Escolhe um ficheiro local de áudio ou vídeo até 15 minutos e','Choose a local audio or video file up to 15 minutes long and')} ${desktop()?'100':'500'} ${uiText('MiB. A transcrição em português depende dos formatos que o sistema consegue ler.','MiB in size. English transcription depends on the formats your system can read.')}</p>
          <p>${uiText('O Orchard apresenta o texto para revisão. Confirma que tens autorização para transcrever esta gravação.','Orchard will show the text for review. Make sure you have permission to transcribe this recording.')}</p>${footer('file',uiText('Escolher e transcrever','Choose and transcribe'))}`)
        return
      case 'file':return transcribe()
      case 'cancelTranscript':cancelTranscript();return panel()
      case 'voice':
        page(uiText('Iniciar conversa por voz?','Start voice chat?'),`<p>${uiText('O microfone escuta até 25 segundos por vez. Após uma pausa, o Orchard envia automaticamente a frase transcrita ao modelo local, guarda o texto no histórico e lê a resposta em voz alta.','The microphone listens for up to 25 seconds at a time. After a pause, Orchard automatically sends the transcript to the local model, saves the text in your history and reads the reply aloud.')}</p>
          <p>${uiText('O microfone volta a ligar-se após cada resposta. A sessão termina ao sair da janela, após 10 minutos ou se deixares de falar. Usa','The microphone turns on again after each reply. The session ends when you leave the window, after 10 minutes or when you stop speaking. Use')} <b>${uiText('Parar voz','Stop voice')}</b> ${uiText('ou Esc para parar a escuta e a leitura.','or Esc to stop listening and reading aloud.')}</p>
          <small>${uiText('Usa uma conversa normal e verifica se o ambiente é privado. O áudio fica em memória apenas durante a transcrição.','Use a regular chat in a private place. Audio stays in memory only during transcription.')}</small>
          ${footer('startVoice',uiText('Autorizar e iniciar','Allow and start'))}`)
        return
      case 'startVoice':return start()
      case 'finishVoice':if(session)await finish(session).catch(e=>{if(session)failed(session,e)});return
      case 'endVoice':return end()
    }
  }
  document.addEventListener('click',e=>{
    const button=e.target.closest('button[data-access]')
    if(!button||button.disabled||!state||(!e.isTrusted&&!window.webkit.messageHandlers.test))return
    button.disabled=true
    perform(async()=>{
      try{await handle(button.dataset.access,button)}
      finally{if(button.isConnected)button.disabled=false}
    })
  })
  document.addEventListener('pointerdown',e=>{if(session&&!e.target.closest('#accessLive'))end()},true)
  document.addEventListener('keydown',e=>{
    if(!session)return
    if(e.key==='Escape'){e.preventDefault();e.stopPropagation();end()}
    else if(!e.target.closest('#accessLive'))end()
  },true)
  addEventListener('blur',()=>end())
  document.addEventListener('visibilitychange',()=>{if(document.hidden)end()})
  addEventListener('DOMContentLoaded',()=>{
    modal.addEventListener('close',()=>{
      if(modal.open)return
      cancelTranscript()
      clearCrop()
      if(modal.dataset.kind==='access')modal.replaceChildren()
      if(!queued)return
      const text=queued
      queued=''
      if(state&&!document.body.classList.contains('vaultLocked'))showText(text)
    })
    new MutationObserver(()=>{
      if(document.body.classList.contains('vaultLocked')){
        queued=''
        cancelTranscript()
        clearCrop()
        end()
      }else if(session&&document.querySelector('dialog[open]'))end()
    }).observe(document.body,{attributes:true,subtree:true,attributeFilter:['class','open']})
  })
  return {panel,event}
})()
function accessPanel(){return orchardAccess.panel()}
function accessEvent(e){orchardAccess.event(e)}
