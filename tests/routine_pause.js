  // Only a local text circuit in an isolated profile. No timed work in real projects.
  const graph={nodes:[{id:'a',type:'text',name:'Entrada',config:{text:'Olá'}},{id:'b',type:'output',name:'Saída'}],edges:[{from:'a',to:'b',port:'out'}]}
  const saved=(await rpc('mesaSave',{pid,name:'Revisão',graph})).item
  const payload={pid,circuit:saved.id,revision:saved.revision,minutes:60}
  const review=await rpc('mesaSchedule',payload)
  await rpc('mesaSchedule',{...payload,token:review.token})
  a('routines')
  await wait(()=>$('[data-a=routinePauseAll]'))
  if((await rpc('routineList')).summary.active!==1)throw Error('Falta o circuito ativo.')
  a('routinePauseAll')
  await wait(()=>!$('[data-a=routinePauseAll]'))
  if((await rpc('routineList')).summary.active)throw Error('Pausa incompleta.')
  const [item]=(await rpc('mesaList',{pid})).items
  if(item.minutes||item.due||item.revision===saved.revision)throw Error('O horário ainda está autorizado.')
