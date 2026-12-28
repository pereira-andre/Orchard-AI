  // Arranque MLX real. A preparação não deve criar um pedido implícito.
  const check=(ok,message)=>{if(!ok)throw Error(message)}
  const settingsModels=async()=>{
    a('settings');click('button[data-id=models]')
    await wait(()=>$('#preloadModel')?.offsetWidth)
  }
  const events=[]
  const original=window.receive
  window.receive=e=>{if(e.event==='preload')events.push(e);return original(e)}
  check(!state.prefs.preloadModel&&!state.loaded,'Preparação deve começar desligada')
  await settingsModels()
  click('#preloadModel')
  set('#idleMinutes','1')
  await shot('preparar')
  a('submit')
  await wait(()=>!modal.open&&events.length,25000)
  check(events[0].state==='loading',JSON.stringify(events))
  check(!cid&&!turns.length&&!state.chats.length&&state.prefs.preloadModel,'A preparação criou uma conversa')
  set('#prompt','Quanto é 2 + 6? Responde só com o número.')
  a('send');await wait(()=>busy)
  await wait(()=>!busy,120000)
  check(turns.length===2&&turns[1].text.includes('8')&&state.loaded==='4','Pedido durante a preparação falhou')
  check(events.map(e=>e.state).join()==='loading,ready','Pedido duplicado ou falha durante o arranque')
  const t=performance.now()
  set('#prompt','E 2 + 3? Responde só com o número.')
  a('send');await wait(()=>busy)
  await wait(()=>!busy,90000)
  sendTest('Modelo preparado · resposta seguinte em '+(performance.now()-t)+' ms')
  check(turns.length===4&&turns[3].text.includes('5')&&events.length===2,'Não reutilizou o motor')
  const snapshot=await rpc('init')
  check(snapshot.loaded==='4'&&snapshot.prefs.preloadModel&&snapshot.prefs.idleMinutes===1,'Não guardou a preferência')
  await settingsModels()
  click('#modal [data-a=unload]')
  await wait(()=>!state.loaded)
  check(!(await rpc('init')).loaded,'O modelo continua carregado')
  click('#preloadModel');a('submit')
  await wait(()=>!modal.open&&!state.prefs.preloadModel)
  check((await rpc('preload'))===false,'Voltou a carregar sem autorização')
