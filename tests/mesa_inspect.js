  // Subcircuito incorporado e decisão com dois ramos. A previsão não lê o texto nem executa o modelo.
  const node=(id,type,name,x,y,config={})=>({id,type,name,x,y,config})
  const edge=(from,to,port='out')=>({from,to,port})
  const inner={
    nodes:[
      node('input','text','Entrada',0,0,{text:''}),
      node('timer','wait','Aguardar',282,0,{seconds:'9',mode:'timer'}),
      node('agent','agent','Marta',564,0,{role:'Resume numa frase.'}),
      node('end','output','Resumo',846,0)
    ],edges:[edge('input','timer'),edge('timer','agent'),edge('agent','end')]
  }
  const graph={
    nodes:[
      node('input','text','Envios',0,0,{text:'O inventário ainda tem perdas.'}),
      node('review','subcircuit','Análise',282,0,{name:'Revisão',design:JSON.stringify(inner)}),
      node('decision','condition','Há atrasos?',564,0,{op:'contains',contains:'atraso'}),
      node('notify','notify','Avisar',846,0,{title:'Atrasos nas entregas'}),
      node('end','output','Prioridade',1128,0),node('normal','output','Fila normal',846,176)
    ],edges:[edge('input','review'),edge('review','decision'),edge('decision','notify','yes'),
      edge('notify','end'),edge('decision','normal','no')]
  }
  await rpc('mesaSave',{pid,name:'Revisão das entregas',graph})
  const q=sel=>document.querySelector('#mesa '+sel)
  const m=key=>click('#mesa [data-m="'+key+'"]')
  const ready=()=>wait(()=>q('#ms-title')&&!q('#ms-title').disabled)
  const check=(v,msg)=>{if(!v)throw Error(msg+' '+q('#ms-notice')?.textContent)}
  const performance=state.performance
  const inspect=async()=>{
    m('runOptions');m('inspectPlan');await ready()
    await wait(()=>q('#ms-sheet[open] .mi-selected [data-m=inspectFocus]'))
  }
  a('mesa');await ready()
  try{
    state.performance={[state.prefs.model]:{firstMs:3000,tps:10,memoryMiB:2048}}
    await inspect()
    const value=key=>q('[data-mi='+key+'] strong').textContent
    check(q('.mi-status').innerText.includes('Verificação concluída'),'Circuito válido')
    check(value('calls')==='1'&&value('steps')==='7–10','Contagem de passos incorporados')
    check(value('deliveries')==='0–1','Entrega condicional')
    check(value('duration')==='12–25 s','Temporizador, velocidade e latência')
    check(!q('#ms-sheet').innerText.includes('inventário'),'Exposição da entrada')
    click('#ms-sheet .mi-node[data-mi-id=decision]')
    check(q('.mi-selected').textContent.includes('(sim)')&&q('.mi-selected').textContent.includes('(não)'),'Sentido dos ramos')
    check(q('.mi-graph path[data-port=no]')&&q('.mi-graph path[data-port=yes]'),'Faltam cabos da condição')
    click('#ms-sheet .mi-cost summary')
    check(q('.mi-cost').innerText.includes('10 tokens/s')&&q('.mi-cost').innerText.includes('2 GiB'),'Medição local')
    m('dismiss')
  }finally{state.performance=performance}
  await inspect()
  click('#ms-sheet .mi-node[data-mi-id=decision]')
  await shot('mesa-inspect')
  click('#ms-sheet .mi-selected [data-m=inspectFocus]')
  await wait(()=>!q('#ms-sheet').open)
  set('#mesa [data-field=contains]','')
  await inspect()
  check(q('.mi-issues button[data-mi-id=decision]')&&q('.mi-error'),'Falta aviso da condição')
  await shot('mesa-repair')
  check(!(await rpc('mesaInboxList',{pid})).items.length,'O diagnóstico enviou um aviso')
