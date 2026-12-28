  // Modelo MLX real, documento e projeto descartáveis criados por window.sh.
  const check=(ok,message)=>{if(!ok)throw Error(message)}
  a('mode');a('agentMode')
  set('#folder','ROOT_FOLDER');a('submit')
  await wait(()=>agent&&!modal.open)
  set('#prompt','Lê o ficheiro receita.txt com read_file. Responde só com o nome do ingrediente especial.')
  a('send');await wait(()=>busy)
  await wait(()=>!busy||busy.proposal,120000)
  const verify=()=>{
    check(!busy&&turns.length===2,'Esperava uma pergunta e uma resposta')
    const last=turns.at(-1)
    check(last.meta.agent&&last.meta.steps.some(step=>step.includes('receita.txt'))&&
      /cardamomo/i.test(last.text),'A resposta não consultou o ficheiro no Agente')
    return last.id
  }
  const answer=verify(), dest=cid
  a('new');await wait(()=>!cid)
  click('[data-a=chat][data-id="'+dest+'"]')
  await wait(()=>cid===dest&&turns.length)
  check(!agent,'A reabertura não deve dar acesso à pasta por si só')
  a('retry');await wait(()=>modal.open)
  check(modal.textContent.includes('Repetir em Agente')&&document.activeElement.dataset.a==='close','Falta a escolha de modo')
  await shot('repetir-agente')
  click('#modal .secondary[data-a=close]');await wait(()=>!modal.open)
  check(!busy&&!agent&&verify()===answer&&(await rpc('turns',{cid})).at(-1).id===answer,'Cancelar alterou a resposta anterior')
  a('retry');await wait(()=>modal.open);a('submit')
  await wait(()=>agent&&busy&&!modal.open)
  await wait(()=>!busy||busy.proposal,120000)
  check(verify()!==answer,'Não foi criada uma nova resposta')
  check((await rpc('turns',{cid})).length===2,'Duplicou mensagens ao repetir')
