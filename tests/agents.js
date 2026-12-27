  // Base de teste isolada. Os pedidos de notificação são simulados e nenhum site é ativado.
  const check=(ok,message)=>{if(!ok)throw Error(message)}
  const ui=key=>$('#routinePanel [data-a="routine'+key+'"]')
  const on=key=>ui(key)?.getAttribute('aria-checked')==='true'
  const panelText=()=>$('#routinePanel').textContent
  const list=()=>rpc('routineList')
  const original=rpc
  const example=n=>{
    click('[data-a=routineExample][data-id="'+n+'"]')
    a('routineDraft')
  }
  window.receive({event:'showRoutineSettings'})
  await wait(()=>ui('Notifications'))
  check(!on('Notifications')&&!on('Background'),'Opções ativadas sem consentimento')
  a('routineBackground')
  await wait(()=>on('Background'))
  check(state.prefs.routineBackground,'A preferência de segundo plano não foi aplicada')
  a('routineBackground')
  await wait(()=>!on('Background'))
  let allowed=false
  const calls=[]
  try{
    rpc=async(op,req)=>{
      if(op==='notificationPermission'){
        calls.push(op)
        return {allowed,message:allowed?'':'<em>Recusado</em>'}
      }
      if(op==='prefs')calls.push(req.prefs.routineNotifications)
      return original(op,req)
    }
    a('routineNotifications')
    await wait(()=>$('#routinePermissionStatus').textContent.includes('Recusado'))
    check(!$('#routinePermissionStatus em')&&!on('Notifications')&&calls.length===1,'Autorização recusada ignorada')
    allowed=true
    a('routineNotifications')
    await wait(()=>on('Notifications'))
    a('routineNotifications')
    await wait(()=>!on('Notifications'))
    check(calls.join(',')==='notificationPermission,notificationPermission,true,false','Ordem incorreta ao pedir autorização')
    window.receive({event:'notificationError',message:'Avisos indisponíveis'})
    check($('#routinePermissionStatus').textContent==='Avisos indisponíveis','Falha do sistema invisível')
  }finally{rpc=original}
  a('routineBack')
  a('routineDescribe')
  example(0)
  await wait(()=>$('#routineNote'))
  check($('#routineSchedule').value==='once'&&$('#routineTime').value==='09:00','Lembrete incompleto')
  a('routineBack')
  example(1)
  await wait(()=>$('#routinePrice'))
  check($('#routinePrice').value==='300,00'&&$('#routineSchedule').value==='daily','Preço ou frequência inválidos')
  check(!$('#routineKeepDiff').checked&&!$('#routineFollowMinutes').value,'Opções de privacidade ativadas por omissão')
  window.receive({event:'openRoutines'})
  window.receive({event:'showRoutineSettings'})
  check($('#routinePrice')?.value==='300,00','Um evento externo substituiu o formulário')
  set('#routinePrice','299,995')
  a('routinePreview')
  await wait(()=>$('#err').textContent)
  check(!ui('Approve'),'Foi possível confirmar um preço com fração de cêntimo')
  set('#routinePrice','299,95')
  set('#routineTerm','<b>Produto</b>')
  click('.routineOptions summary')
  click('#routineKeepDiff')
  set('#routineFollowMinutes','14')
  a('routinePreview')
  await wait(()=>$('#err').textContent)
  check(!ui('Approve'),'Foi possível agendar um lembrete abaixo do mínimo')
  set('#routineFollowMinutes','30')
  a('routinePreview')
  await wait(()=>ui('Approve'))
  check(['299,95','<b>Produto</b>','30 min','Excertos'].every(s=>panelText().includes(s))&&!$('#routinePanel b'),
        'Condições em falta ou termo interpretado como HTML')
  check(modal.scrollWidth<=modal.clientWidth+1,'Autorização demasiado larga')
  await shot('agents-price')
  a('routineBack')
  check($('#routineKeepDiff').checked&&$('#routineFollowMinutes').value==='30'&&$('#routinePrice').value==='299,95',
        'Voltar perdeu condições')
  set('#routineSchedule','once')
  check($('#routineFollow').hidden,'Lembrete adicional apresentado numa única execução')
  a('routineBack')
  check($('#routineDescription').value.includes('300 €'),'Pedido perdido ao voltar')
  check(!(await list()).items.length,'Ativação indevida durante a elaboração da proposta')
  example(3)
  await wait(()=>$('.routineFields[data-kind=digest]'))
  check($('#routineSchedule').options.length===2&&$('#routineSchedule').value==='weekly'&&
        $('#routineDay').value==='5'&&$('#routineTime').value==='18:00','Horário do resumo incompleto')
  a('routinePreview')
  await wait(()=>ui('Approve'))
  a('routineApprove')
  await wait(()=>ui('Detail'))
  const digest=(await list()).items[0]
  check(digest.kind==='digest'&&digest.schedule==='weekly'&&digest.enabled,'Resumo não ativado')
  a('routineDetail')
  a('routineRun')
  a('routineConfirm')
  await wait(()=>$('.routineLog')&&ui('Read'))
  a('close')
  window.receive({event:'openRoutines'})
  await wait(()=>ui('Detail'))
  check($('[data-a=routineFilter][data-id=unread][aria-pressed=true]'),'O aviso não abriu os agentes por ler')
  a('close')
  // Dados de apresentação simulados para testar o histórico sem aceder à rede.
  const entry={at:Date.now(),status:'alert',price:29995,message:'299,95 € · abaixo de 300,00 €.',
    diff:{before:'<b>antigo</b>',after:'<i>novo</i>',truncated:true}}
  const site={...digest,kind:'site',name:'Produto',url:'https://exemplo.pt',priceBelow:30000,
    keepDiff:true,followMinutes:30,followAt:Date.now()+1800000,history:[entry]}
  try{
    rpc=async(op,req)=>op==='routineList'?{items:[site],summary:{active:1,unread:0}}:original(op,req)
    window.receive({event:'openRoutines'})
    await wait(()=>ui('Detail'))
    check($('[data-a=routineFilter][data-id=all][aria-pressed=true]'),'Lista vazia depois de ler os avisos')
    a('routineDetail')
    click('.routineDiff summary')
    check(!$('.routineDiff b')&&!$('.routineDiff i')&&panelText().includes('<i>novo</i>')&&
          panelText().includes('Lembrete agendado')&&$('.routinePrice').textContent.includes('299,95'),'Histórico incompleto')
    const previous=$('.routineDiff')
    window.receive({event:'routine',summary:{active:1,unread:0}})
    await wait(()=>!previous.isConnected)
    check($('.routineDiff').open,'O histórico fechou durante a atualização')
    await shot('agents-diff')
  }finally{rpc=original}
  a('close')
  a('addProject')
  set('#pname','Documentos')
  set('#folder','ROOT_FOLDER')
  a('submit')
  await wait(()=>!modal.open&&project().name==='Documentos')
  a('routines')
  await wait(()=>ui('New'))
  a('routineNew')
  a('routineDescribe')
  example(2)
  await wait(()=>$('#routinePath'))
  check($('#routinePath').value==='Notas/agenda.md'&&$('#routineMinutes').value==='30','Caminho ou intervalo incorreto')
  set('#routinePath','receita.txt')
  click('.routineOptions summary')
  click('#routineKeepDiff')
  set('#routineFollowMinutes','15')
  a('routinePreview')
  await wait(()=>ui('Approve'))
  check(panelText().includes('ROOT_FOLDER/receita.txt')&&panelText().includes('Excertos'),'Permissão de ficheiro incompleta')
  a('routineApprove')
  await wait(()=>$$('.routineRow').length===2)
  const file=(await list()).items.find(r=>r.kind==='file')
  check(file.keepDiff&&file.followMinutes===15&&file.pid===pid,'Perdeu o projeto ou as opções do ficheiro')
  click('[data-a=routineDetail][data-id="'+file.rid+'"]')
  await wait(()=>$('.routineLog')&&ui('Run'))
  check(!$('.routineLog .red')&&!$('.routineDiff'),'Falha na leitura de referência')
  a('close')
