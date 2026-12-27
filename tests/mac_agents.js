  // Janela de ensaio sem identidade de distribuição. Nenhuma notificação externa.
  const check=(ok,message)=>{if(!ok)throw Error(message)}
  const list=()=>rpc('routineList')
  const schedule=async()=>{
    const item={kind:'reminder',schedule:'once',at:Date.now()+1800,pid,name:'Ensaio local'}
    const {token}=await rpc('routinePreview',{item})
    return rpc('routineApprove',{token})
  }
  check(!state.prefs.routineNotifications&&!state.prefs.routineBackground,'Opções ativas sem autorização')
  const result=await rpc('notificationPermission')
  check(!result.allowed&&result.message,'A janela oculta não deve perguntar ao sistema')
  let blocked=false
  try{await rpc('routineWindow',{visible:false})}catch{blocked=true}
  check(blocked,'A página não pode simular o estado da janela')
  await schedule()
  sendTest('CLOSE_AGENTS')
  await sleep(4800)
  check((await list()).summary.unread===0,'O lembrete foi entregue sem autorização de segundo plano')
  sendTest('REOPEN_AGENTS')
  await wait(()=>state.routines.unread===1)
  await rpc('routineReadAll')
  await prefs({routineBackground:true})
  await schedule()
  sendTest('CLOSE_AGENTS')
  await wait(()=>state.routines.unread===1)
  check((await list()).summary.active===0,'O lembrete em segundo plano não foi executado')
  sendTest('OPEN_AGENT_NOTICE')
  await wait(()=>modal.open&&$('#routinePanel .routineRow'))
  check($$('#routinePanel .routineRow').length===1,'O aviso deve abrir os agentes por ler')
  a('close')
  await prefs({routineBackground:false})
