  // Projeto descartável com duas versões de um subcircuito.
  const node=(id,type,name,x,y,config={})=>({id,type,name,x,y,config})
  const edge=(from,to,port='out')=>({from,to,port})
  const child=(template,text)=>({
    nodes:[
      node('input','text','Destinos',0,0,{text}),
      node('step','repeat','Formatar cada paragem',282,0,{op:'template',template,limit:'10'}),
      node('out','output','Itinerário',564,0)
    ],edges:[edge('input','step'),edge('step','out')]
  })
  const name='Formato do percurso', template='{{index}}. {{item}}'
  const saved=await rpc('mesaSave',{pid,name,graph:child(template,'O texto original é privado')})
  const embedded={name,design:JSON.stringify(child('Paragem {{index}} · {{item}}',''))}
  const graph={
    nodes:[
      node('batch','json','Encomendas',0,217,{value:JSON.stringify({stops:'Lisboa\nCoimbra\nPorto',quantity:28})}),
      node('stops','extract','Destinos',425,0,{path:'stops'}),
      node('route','subcircuit','Preparar percurso',677,0,embedded),
      node('qty','extract','Unidades em stock',290,365,{path:'quantity'}),
      node('check','condition','Stock suficiente?',575,365,{op:'gte',contains:'24'}),
      node('join','merge','Lista de expedição',932,217),
      node('ok','output','Pronto a expedir',1214,217),
      node('low','output','Repor stock',870,365)
    ],
    edges:[edge('batch','stops'),edge('stops','route'),edge('batch','qty'),edge('qty','check'),
      edge('route','join'),edge('check','join','yes'),edge('join','ok'),edge('check','low','no')]
  }
  await rpc('mesaSave',{pid,name:'Planeamento de entregas',graph})
  const q=s=>document.querySelector('#mesa '+s),m=key=>click('#mesa [data-m="'+key+'"]')
  const ready=()=>wait(()=>q('#ms-title')&&!q('#ms-title').disabled)
  const check=(v,msg)=>{if(!v)throw Error(msg+' '+q('#ms-notice')?.textContent)}
  const face=id=>click('#mesa [data-node="'+id+'"] .mc-face')
  const review=async()=>{
    m('compareSub')
    await wait(()=>q('#ms-sheet[open] [data-m=updateSub]')&&!q('#ms-title').disabled)
    check(!q('#ms-sheet').textContent.includes('O texto original é privado'),'Entrada original exposta')
  }
  const run=async()=>{
    m('run')
    await wait(()=>!q('#ms-title').disabled&&q('#ms-status').textContent.includes('Concluído'))
  }
  a('mesa');await ready()
  check(q('#ms-title').value==='Planeamento de entregas','Abrir circuito mais recente')
  face('route')
  check(q('.ms-sub-status').textContent.includes('diferente'),'Falta a diferença entre versões')
  await review()
  check(q('.ms-sub-old pre').textContent.includes('Paragem')&&q('.ms-sub-new pre').textContent===template,'Versões anterior e atual')
  await shot('mesa-update')
  // Uma edição concorrente não substitui a versão que acabou de ser revista.
  await rpc('mesaSave',{pid,circuit:saved.item.id,revision:saved.item.revision,name,graph:child(template,'Nova entrada de teste')})
  m('updateSub');await ready()
  check(q('#ms-notice').textContent.includes('mudou entretanto'),'Não detetou a alteração concorrente')
  await review()
  m('updateSub');await ready()
  check(q('.ms-sub-status').textContent.includes('Sem diferenças'),'Falhou a atualização')
  m('save');await ready()
  m('hide');m('fit')
  await run()
  check(q('#ms-side.ms-floating pre').textContent.includes('1. Lisboa'),'Não usou a nova cópia')
  q('.mc-hit[data-probe="4"]').dispatchEvent(new MouseEvent('click',{bubbles:true}))
  check(q('.mc-route').value==='4'&&q('.mc-value').textContent.includes('2. Coimbra'),'Inspeção da ligação')
  await shot('mesa-overview')
  click('.mc-next')
  check(q('.mc-details').dataset.wire==='decision','Cor do ramo')
  q('.mc-route').dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))
  check(q('.mc-reading').hidden&&!q('.mc-reading-now'),'Fechar inspetor sem sair da Mesa')
  m('back');await wait(()=>!document.querySelector('#mesa'))
