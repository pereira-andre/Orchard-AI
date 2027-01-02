  // Only the explicit question and block topology can reach the local model.
  const g={
    nodes:[
      {id:'start',type:'text',name:'Order notes',x:0,y:0,config:{text:'Private note for this test'}},
      {id:'review',type:'agent',name:'Order summary',x:282,y:0,config:{role:'Summarize orders'}},
      {id:'end',type:'output',name:'Daily report',x:564,y:0,config:{}}
    ],
    edges:[{from:'start',to:'review',port:'out'},{from:'review',to:'end',port:'out'}]
  }
  await rpc('mesaSave',{pid,name:'Order review',graph:g})
  const q=s=>document.querySelector('#mesa '+s),m=k=>click('#mesa [data-m="'+k+'"]')
  const s=k=>click('#ms-sheet[open] [data-m="'+k+'"]')
  const check=(v,msg)=>{if(!v)throw Error(msg)}
  const ready=()=>wait(()=>q('#ms-title')&&!q('#ms-title').disabled)
  const count=()=>document.querySelectorAll('#mesa .mc-node').length
  a('mesa');await ready();m('runOptions');s('copilot')
  set('#ms-question','I need a human to approve the result before delivery. Which connection should change?')
  await shot('en-copilot')
  s('copilotAsk')
  await wait(()=>q('#ms-sheet[open] .mo-answer p')||q('#ms-sheet[open] .ms-error'),160000)
  check(q('#ms-sheet .mo-answer p')?.textContent.trim(),'No model review')
  check(count()===3&&!q('#ms-sheet').innerText.includes('Private note for this test'),'Review altered the circuit or exposed an input')
  await shot('en-copilot-reply')
  check(q('#ms-sheet .mo-answer [data-m=copilotChange], #ms-sheet .mo-answer [data-m=inspectPlan]'),'Unmapped suggestion')
  click('#ms-sheet [data-m=copilotChange][data-index="0"]');await wait(()=>q('[data-m=copilotApply]'));await ready()
  check(count()===3,'Change applied without confirmation')
  s('copilotApply');await ready()
  check(count()===4&&q('.mc-node[data-type=approval]'),'Missing gate')
  m('undo');check(count()===3&&!q('.mc-node[data-type=approval]'),'Undo')
  check(!(await rpc('mesaHistoryList',{pid})).items.length,'Review recorded as run')
  check((await rpc('mesaList',{pid})).items[0].graph.nodes.length===3,'Changed saved graph')
