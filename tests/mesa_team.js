  // Mesmo modelo local em dois papéis. Apenas dados sintéticos e sem rede.
  const blocks=[
    ['n','text','Pedido',{text:'A Rita envia o novo orçamento na sexta-feira.'}],
    ['a','agent','Inês',{role:'Identifica a pessoa responsável pelo orçamento. Responde só com o nome.',model:'4'}],
    ['b','agent','Luís',{role:'Indica apenas o dia da semana previsto para enviar o orçamento.',model:'4'}],
    ['m','merge','Combinar',{}],['r','output','Conclusão',{}]
  ]
  const nodes=blocks.map(([id,type,name,config])=>({id,type,name,config,x:0,y:0}))
  const edges=[['n','a'],['n','b'],['a','m'],['b','m'],['m','r']].map(([from,to])=>({from,to,port:'out'}))
  await rpc('mesaSave',{pid,name:'Revisão por dois agentes',graph:{nodes,edges}})
  a('mesa')
  await wait(()=>document.querySelectorAll('#mesa .mc-node').length===5)
  click('#mesa [data-m=arrange]')
  click('#mesa [data-m=run]')
  await wait(()=>document.querySelector('#ms-status').textContent.includes('Concluído'),120000)
  const output=document.querySelector('#ms-side pre').textContent.toLowerCase()
  if(!output.includes('rita')||!output.includes('sexta'))throw Error(output)
  click('#mesa [data-m=hide]')
  await shot('mesa-team')
  click('#mesa [data-node="m"] .mc-face')
  if(!document.querySelector('#ms-io').innerText.toLowerCase().includes('rita'))throw Error('Falta o resultado da junção.')
  if((await rpc('init')).chats.length)throw Error('A execução alterou o histórico de conversa.')

  click('#mesa [data-m=undo]')
  click('#mesa [data-m=examples]')
  click('#mesa [data-example="4"]')
  await wait(()=>!!document.querySelector('#mesa [data-node="b4"]'))
  click('#mesa [data-m=run]')
  await wait(()=>document.querySelector('#ms-status').textContent.includes('Concluído'),120000)
  const example=document.querySelector('#ms-side pre').textContent.toLowerCase()
  if(!example.includes('rita')||!example.includes('sexta'))throw Error(example)
  click('#mesa [data-m=hide]')
  await shot('mesa-exemplo-equipa')
