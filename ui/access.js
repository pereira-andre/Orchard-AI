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
  const footer=(id,text)=>`<div class="bar">${action('back','Voltar')}${action(id,text,'primary')}</div>`
  async function panel(){
    if(!state)return
    if(session)end()
    const pc=desktop(), key=pc?'Ctrl + Shift + Espaço':'⌥ Espaço'
    page('Acesso rápido e voz',`
      <div class="accessGrid">
        ${item('accessQuick','external','Acesso rápido','Cola ou escreve um texto para traduzir, explicar, corrigir ou resumir.')}
        ${item('screen','image','Capturar região','Escolhe uma parte do ecrã para anexar à conversa.')}
        ${item('voice','mic','Conversa por voz','Fala em português e ouve as respostas, uma de cada vez.')}
        ${item('transcript','audio','Transcrever gravação','Converte o áudio de um ficheiro local em texto editável.')}
      </div>
      <div class="accessSwitch">${icon('wand',18)}<span><strong>Atalho global · ${key}</strong>
        <small>Abre o painel sobre outras aplicações até bloqueares o cofre ou saíres do Orchard.</small></span>
        <button data-access="accessShortcut" class="secondary" role="switch" aria-checked="false" disabled>Ativar</button>
      </div>
      ${pc?'<small class="accessHelp">Copia a seleção na aplicação de origem. No painel flutuante, cola com Ctrl + V.</small>':
        `<h3 class="accessSubtitle">Aplicações do Mac</h3><div class="accessOptions">
          ${action('note',icon('pen',15)+' Criar nota')}${action('calendar',icon('clock',15)+' Criar evento')}${action('shortcut',icon('external',15)+' Executar atalho')}</div>
          <small class="accessHelp">Seleciona texto noutra aplicação e escolhe Serviços → Perguntar ao Orchard AI. No Finder, usa Serviços → Anexar ao Orchard AI.</small>`}
    `)
    const control=$('[data-access=accessShortcut]')
    const info=await rpc('accessInfo')
    syncSwitch(control,info.shortcut)
  }
  function syncSwitch(el,active){
    el.textContent=active?'Desativar':'Ativar'
    el.setAttribute('aria-checked',String(active))
    el.disabled=false
  }
  function showText(text,title='Acesso rápido'){
    if(!state)return
    const available=Math.max(0,12000-draft().text.length-(draft().text?2:0))
    page(title,`<p>Confere o texto antes de o juntares ao rascunho da conversa em «${esc(project().name)}».</p>
      <textarea class="accessWords" aria-label="Texto a rever" id="accessWords" rows="9"></textarea>
      <small id="accessLimit"></small>
      <div class="bar">${action('copy','Copiar tudo')}<div class="fill"></div>
        <button data-a="close" class="secondary">Fechar</button>${action('compose','Juntar ao rascunho','primary')}</div>`)
    const field=$('#accessWords')
    field.value=text
    field.oninput=()=>{
      const count=field.value.trim().length
      $('#accessLimit').textContent=count>available?'O rascunho admite mais '+available+' caracteres. Reduz o texto ou copia a transcrição completa.':count+' de '+available+' caracteres disponíveis'
      $('[data-access=compose]').disabled=!count||count>available
    }
    field.oninput()
  }
  function compose(){
    const text=$('#accessWords').value.trim(),d=draft()
    if(!text)return
    if(d.entry||agent||programmer||d.team||mic)throw Error('Copia o texto e muda para uma conversa normal.')
    const next=[d.text,text].filter(Boolean).join('\n\n')
    if(next.length>12000)throw Error('O rascunho já não tem espaço suficiente.')
    d.text=next
    modal.close()
    composer()
    box.dispatchEvent(new Event('input',{bubbles:true}))
    box.focus()
  }
  function integration(kind){
    const type={note:'Criar uma nota',calendar:'Adicionar ao calendário',shortcut:'Executar um atalho'}[kind]
    const date=new Date(Date.now()+3600000)
    const local=new Date(date.getTime()-date.getTimezoneOffset()*60000).toISOString().slice(0,16)
    const fields={
      note:`<label for="accessValue">Texto da nota</label><textarea rows="7" autofocus id="accessValue" maxlength="12000"></textarea>
        <small>A nota será criada na conta predefinida das Notas. Esta conta pode estar sincronizada.</small>`,
      calendar:`<label for="accessValue">Título do evento</label><input autofocus id="accessValue" maxlength="160" placeholder="Ex. Rever o relatório">
        <div class="line"><div class="fill"><label for="accessDate">Início · hora local</label><input type="datetime-local" value="${local}" id="accessDate"></div>
        <div class="fill"><label for="accessMinutes">Duração em minutos</label><input type="number" min="1" max="1440" id="accessMinutes" value="30"></div></div>
        <small>Adiciona um evento ao calendário predefinido, sem consultar os teus outros eventos.</small>`,
      shortcut:`<label for="accessValue">Nome exato na app Atalhos</label><input id="accessValue" autofocus maxlength="160" placeholder="Ex. Preparar reunião">
        <small>Executa um atalho existente sem enviar a conversa. Revê as ações e os acessos na app Atalhos antes de continuar.</small>`
    }
    page(type,`<div id="accessIntegration" data-kind="${kind}">${fields[kind]}</div>${footer('integrate','Rever autorização')}`)
    if(kind==='note')$('#accessValue').value=draft().text
  }
  async function integrate(){
    const form=$('#accessIntegration'),kind=form.dataset.kind,text=$('#accessValue').value.trim()
    if(!text)throw Error('Preenche o texto antes de continuar.')
    const params={text,kind}
    if(kind==='calendar'){
      params.at=new Date($('#accessDate').value).getTime()
      params.minutes=Number($('#accessMinutes').value)
      if(!Number.isFinite(params.at)||!Number.isInteger(params.minutes)||params.minutes<1||params.minutes>1440)
        throw Error('Escolhe uma data e uma duração entre 1 e 1 440 minutos.')
    }
    const accepted=await rpc('accessIntegration',params)
    if(form.isConnected&&accepted){
      modal.close()
      showToast({calendar:'Evento criado.',note:'Nota criada.',shortcut:'Pedido entregue à app Atalhos.'}[kind])
    }
  }
  async function transcribe(){
    if(importJob||mic||busy||sending)throw Error('Termina a tarefa atual antes de transcrever.')
    const job=importJob={}
    page('A transcrever',`<p id="accessProgress" role="status">Escolhe a gravação. O áudio é tratado neste computador.</p>
      <div class="bar">${action('cancelTranscript','Cancelar')}</div>`)
    try{
      const text=await rpc('accessTranscribe')
      if(importJob!==job||!ownModal()||!$('#accessProgress'))return
      if(text)showText(text,'Transcrição')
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
    if(mic||busy||sending||draft().entry||draft().docs.length>=6)throw Error('Usa uma conversa disponível com espaço para um anexo.')
  }
  async function capture(){
    canCapture()
    const currentDraft=draft()
    modal.close()
    const url=await rpc('accessCapture')
    if(!desktop()||!url||currentDraft!==draft()||modal.open)return
    const img=new Image()
    if(!/^data:image\/png;base64,/.test(url))throw Error('Não consegui obter a imagem do ecrã.')
    img.src=url
    await img.decode()
    if(!state||currentDraft!==draft()||modal.open)return
    page('Selecionar região',`<p>Arrasta sobre a parte que queres anexar. A captura completa é descartada ao fechar.</p>
      <canvas class="accessScreen" aria-label="Pré-visualização do ecrã"></canvas><div class="bar">
        <button class="secondary" data-a="close">Cancelar</button>${action('crop','Anexar região','primary')}</div>`)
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
    if(session===job)end(error?.message||'A conversa por voz foi interrompida.')
  }
  async function listen(job){
    if(!own(job)||busy||sending||mic||speaking||!cleanDraft()){end();return}
    if((await rpc('remoteStatus')).running){if(session===job)end('Termina o acesso remoto antes de conversar por voz.');return}
    if(!own(job)||busy||sending||mic||speaking||!cleanDraft()){if(session===job)end();return}
    job.phase='starting'
    mic=job
    composer()
    stage(job,'A preparar o microfone…')
    await rpc('record')
    if(!own(job)){
      if(session===job)end()
      else if(!session&&!mic)rpc('accessStop').catch(()=>{})
      return
    }
    job.phase='listen'
    stage(job,'A ouvir…',true)
    const start=Date.now()
    let lastVoice=0,frames=0
    const poll=async()=>{
      if(session!==job||job.phase!=='listen')return
      if(!own(job)||!cleanDraft()){end();return}
      const level=await rpc('accessLevel')
      if(session!==job||job.phase!=='listen')return
      const now=Date.now()
      if(level<0){end('O microfone ficou indisponível.');return}
      if(level>.010){lastVoice=now;frames++}
      if(!lastVoice&&now-start>12000){end('Conversa por voz terminada por inatividade.');return}
      if(now-start>=24400||(frames>=2&&now-lastVoice>1550)){await finish(job);return}
      job.timer=setTimeout(()=>poll().catch(e=>failed(job,e)),245)
    }
    await poll()
  }
  async function finish(job){
    if(!own(job)||job.phase!=='listen')return
    clearTimeout(job.timer)
    job.phase='decode'
    stage(job,'A transcrever…')
    const text=String(await rpc('stopRecord')).trim()
    if(session!==job)return
    if((await rpc('remoteStatus')).running){if(session===job)end('A sessão remota interrompeu a conversa por voz.');return}
    if(!own(job)){if(job===session)end();return}
    if(!text||text.length>12000||!cleanDraft()||busy||sending||mic!==job){end();return}
    mic=null
    if(/^[/]/.test(text)){end('As ferramentas precisam de um pedido escrito.');return}
    draft().text='Por voz · '+text
    job.phase='send'
    stage(job,'A preparar a resposta…')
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
    stage(job,'A ler em voz alta…')
    const node=document.createElement('div')
    node.innerHTML=md.render(e.turn.text)
    const text=node.textContent.trim().slice(0,60000)
    if(!text){end();return}
    job.speech=speaking=e.turn.id
    job.readLimit=setTimeout(()=>{if(session===job)end()},6*60*1000)
    await rpc('speak',{text})
  }
  function start(){
    if(session||busy||sending||mic||speaking||!cleanDraft())throw Error('Abre uma conversa normal sem rascunhos, sessões remotas ou ações de agentes.')
    if(!state.models?.length)throw Error('Escolhe primeiro um modelo local instalado.')
    modal.close()
    const live=document.createElement('div')
    live.id='accessLive'
    live.innerHTML=icon('mic',18)+'<span aria-live="polite" role="status"></span>'+action('finishVoice','Terminei')+action('endVoice','Parar voz')
    document.body.append(live)
    const job=session={panel:live,state:'continuous',project:pid,generation:gener,
      status:live.querySelector('span'),finish:live.querySelector('button')}
    job.limit=setTimeout(()=>{if(session===job)end('Conversa por voz terminada após 10 minutos.')},10*60*1000)
    listen(job).catch(e=>failed(job,e))
  }

  function event(e){
    if(e.event==='accessError'){if(state)showToast(e.message);return}
    if(e.event==='accessProgress'){
      const label=$('#accessProgress')
      if(label&&importJob)label.textContent='A transcrever neste computador · '+e.value+' %'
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
        showToast('Fecha esta janela para rever o texto do acesso rápido.')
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
      if(e.failed){end('Verifica se tens uma voz local instalada.');return}
      job.phase='wait'
      stage(job,'A preparar o microfone…')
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
      case 'copy':await rpc('copy',{text:$('#accessWords').value});showToast('Texto copiado.');return
      case 'compose':return compose()
      case 'calendar':case 'note':case 'shortcut':return integration(id)
      case 'integrate':return integrate()
      case 'screen':
        canCapture()
        page('Capturar uma região',`<p>${desktop()?'Depois de autorizares, escolhe a região a recortar na pré-visualização do ecrã.':'A janela oculta-se enquanto selecionas a região. Prime Esc para cancelar. A imagem temporária é apagada após a leitura.'}</p>
          <p>Revê o anexo no rascunho antes de o enviares. Evita capturar dados de acesso ou informação pessoal de terceiros.</p>${footer('accessCapture','Selecionar região')}`)
        return
      case 'accessCapture':return capture()
      case 'crop':return addCrop()
      case 'transcript':
        page('Transcrever gravação',`<p>Escolhe um ficheiro local de áudio ou vídeo até 15 minutos e ${desktop()?'100':'500'} MiB. A transcrição em português depende dos formatos que o sistema consegue ler.</p>
          <p>O Orchard apresenta o texto para revisão. Confirma que tens autorização para transcrever esta gravação.</p>${footer('file','Escolher e transcrever')}`)
        return
      case 'file':return transcribe()
      case 'cancelTranscript':cancelTranscript();return panel()
      case 'voice':
        page('Iniciar conversa por voz?',`<p>O microfone escuta até 25 segundos por vez. Após uma pausa, o Orchard envia automaticamente a frase transcrita ao modelo local, guarda o texto no histórico e lê a resposta em voz alta.</p>
          <p>O microfone volta a ligar-se após cada resposta. A sessão termina ao sair da janela, após 10 minutos ou se deixares de falar. Usa <b>Parar voz</b> ou Esc para parar a escuta e a leitura.</p>
          <small>Usa uma conversa normal e verifica se o ambiente é privado. O áudio fica em memória apenas durante a transcrição.</small>
          ${footer('startVoice','Autorizar e iniciar')}`)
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
