  // Perfil de ensaio. Abrir o gestor não autoriza um motor nem transfere pesos.
  const key='lmx:lfm2.5-8b-a1b'
  const settled=()=>$('#modelManager[aria-busy=false]')
  const mgr=action=>click('#modelManager [data-mgr="'+action+'"]')
  const check=(v,m)=>{if(!v)throw Error(m)}
  const initial=state.models.slice()
  await modelManager.open()
  await wait(settled)
  mgr('lmx')
  await wait(()=>!!$('.mgrLmx'))
  check(!state.models.some(m=>m.startsWith('lmx:')),'O motor foi ligado sem consentimento.')
  check($('#mgrList').innerText.includes('LFM2.5')&&$('#mgrList').innerText.includes('Qwen 4'),'Opções da versão')
  await shot('lmx-disponibilidade')
  if(!$('#modelManager [data-mgr=connect]')){
    check($('#mgrFoot').innerText.includes('GitHub')||$('.mgrLmx').innerText.includes('LocalMaxxer'),'Estado da ligação')
    mgr('local');mgr('close')
    return
  }
  mgr('connect');await wait(()=>settled()&&!!$('[data-mgr=approve]'))
  check($('#mgrConfirm').innerText.includes('lmx-engine'),'Falta o motor a autorizar')
  mgr('back');await wait(settled)
  check(!state.models.includes(key),'Cancelar ativou o motor')
  mgr('connect');await wait(()=>settled()&&!!$('[data-mgr=approve]'))
  mgr('approve');await wait(()=>settled()&&$('#mgrFilter').value==='LocalMaxxer')
  check(state.models.some(m=>m.startsWith('lmx:'))&&initial.every(m=>state.models.includes(m)),'Inventário incorreto')
  await shot('lmx-instalados')
  mgr('lmx');mgr('disconnect');await wait(()=>settled()&&!state.models.some(m=>m.startsWith('lmx:')))
  check(initial.every(m=>state.models.includes(m)),'Perda de modelos')
  mgr('close')
