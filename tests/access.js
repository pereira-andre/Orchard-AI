  // Todos os dispositivos, permissões e destinos estão simulados.
  const check=(condition,message)=>{if(!condition)throw Error(message)}
  const press=id=>click('[data-access="'+id+'"]')
  const original=rpc
  const calls=[]
  let remote=false,sendCount=0,recordCount=0,restored=false
  const hidden=Object.getOwnPropertyDescriptor(document,'hidden')
  try{
    await accessPanel()
    const control=$('[data-access=accessShortcut]')
    check(control?.getAttribute('aria-checked')==='false','O atalho é opcional')
    await shot('access')
    rpc=async(op,req)=>{
      calls.push(op)
      if(op==='accessInfo')return {shortcut:false}
      if(op==='accessShortcut')return req.enabled
      if(op==='accessIntegration')return false
      if(op==='accessTranscribe')return 'Gravação de teste <script>1</script>'
      if(op==='remoteStatus')return {running:remote}
      if(op==='record'){recordCount++;return true}
      if(op==='accessLevel')return .04
      if(op==='stopRecord')return 'Texto ditado de teste'
      if(op==='accessStop'||op==='speak')return true
      if(op==='send'){
        check(!req.agent&&!req.programmer&&!req.team&&!req.entry,'Não ativar ferramentas')
        check(req.text.includes('Texto ditado de teste'),'Frase não recebida')
        sendCount++
        return {state,turns:[],cid:'access-fixture',model:'4'}
      }
      return original(op,req)
    }
    press('accessShortcut')
    await wait(()=>control.getAttribute('aria-checked')==='true')
    press('calendar')
    check(!calls.includes('accessIntegration'),'Pedido ao sistema sem autorização')
    set('#accessValue','Evento fictício')
    press('integrate')
    await wait(()=>calls.includes('accessIntegration'))
    check(!!$('#accessValue'),'Recusa eliminou o rascunho do evento')
    press('back')
    press('transcript')
    press('file')
    await wait(()=>$('#accessWords'))
    check($('#accessWords').value.endsWith('<script>1</script>')&&!modal.querySelector('script'),'Dados interpretados como HTML')
    press('compose')
    await wait(()=>!modal.open)
    check(!sendCount&&draft().text.includes('Gravação'),'Transcrição enviada sem revisão')
    set('#prompt','')
    window.receive({event:'accessText',text:'Seleção de outra app'})
    check($('#accessWords').value==='Seleção de outra app','Texto de acesso rápido')
    press('compose')
    check(!sendCount&&draft().text==='Seleção de outra app','Seleção enviada sem confirmação')
    set('#prompt','')
    Object.defineProperty(document,'hidden',{value:false,configurable:true})
    remote=true
    await accessPanel()
    press('voice')
    press('startVoice')
    await wait(()=>calls.includes('remoteStatus')&&!$('#accessLive'))
    check(!recordCount&&!sendCount,'O acesso remoto não pode ativar o microfone')
    remote=false
    await accessPanel()
    press('voice')
    press('startVoice')
    await wait(()=>recordCount===1&&!$('[data-access=finishVoice]').hidden)
    press('finishVoice')
    await wait(()=>sendCount===1&&busy)
    await sleep(100)
    window.receive({event:'end',cid:'access-fixture',turn:{id:'access-answer',role:'assistant',text:'Resposta de teste',meta:{model:'4'}}})
    await wait(()=>calls.includes('speak'))
    window.receive({event:'speechEnded'})
    await wait(()=>recordCount===2)
    window.receive({event:'accessHidden'})
    check(!mic&&!$('#accessLive'),'Microfone ainda ativo ao ocultar a janela')
    window.receive({event:'speechEnded'})
    await sleep(750)
    check(recordCount===2&&sendCount===1,'Leitura reiniciou microfone após terminar')
  }finally{
    rpc=original
    if(hidden)Object.defineProperty(document,'hidden',hidden)
    else delete document.hidden
  }
