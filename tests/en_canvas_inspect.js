  // Disposable project. Websites are only checked for syntax. Never run or contact either one.
  const node=(id,type,name,x,y,config={})=>({id,type,name,x,y,config})
  const edge=(from,to,port='out')=>({from,to,port})
  const graph={
    nodes:[
      node('dispatch','site','Dispatch log',0,0,{url:'https://example.com/dispatch'}),
      node('orders','site','Order list',0,176,{url:'https://example.org/orders'}),
      node('combine','merge','Compare orders',282,88),
      node('analysis','agent','Marta',564,88,{role:'List missing orders. Do not copy any addresses.'}),
      node('out','output','Daily brief',846,88)
    ],
    edges:[edge('dispatch','combine'),edge('orders','combine'),edge('combine','analysis'),edge('analysis','out')]
  }
  const saved=(await rpc('mesaSave',{pid,name:'Delivery checks',graph})).item
  const q=sel=>document.querySelector('#mesa '+sel),all=sel=>[...document.querySelectorAll('#mesa '+sel)]
  const m=key=>click('#mesa [data-m="'+key+'"]')
  const ready=()=>wait(()=>q('#ms-title')&&!q('#ms-title').disabled)
  const check=(v,msg)=>{if(!v)throw Error(msg+' '+q('#ms-notice')?.textContent)}
  const inspect=async()=>{
    m('runOptions');m('inspectPlan');await ready()
    await wait(()=>q('#ms-sheet[open] .mi-selected [data-m=inspectFocus]'))
  }
  a('mesa');await ready()
  await inspect()
  check(q('#ms-sheet').innerText.includes('Checks passed')&&!q('.mi-error'),'Valid circuit reported as invalid')
  check(all('.mi-node').length===5&&all('.mi-graph>svg>path').length===4&&all('.mi-lane').length===4,'Wrong dependency map')
  check(q('.mi-title').textContent.includes('2 parallel reads'),'Expected two independent reads')
  check(q('[data-mi=calls] strong').textContent==='1'&&q('[data-mi=steps] strong').textContent==='5','Call or step estimate')
  check(q('.mi-selected').textContent.includes('Order list')&&q('.mi-selected').textContent.includes('Dispatch log'),'Missing inputs')
  check(q('.mi-selected').textContent.includes('Marta'),'Missing output dependency')
  check(!q('#ms-sheet').innerText.includes('addresses')&&!q('#ms-sheet').innerText.includes('example.org'),'Configuration leaked')
  check(q('#ms-sheet [data-m=copilot]')&&!q('#ms-sheet [data-m=accept]'),'Inspection must not approve a run')
  await shot('en-canvas-inspect')
  click('#ms-sheet .mi-cost summary')
  check(q('.mi-cost').innerText.includes('Websites · 2')&&q('.mi-cost').innerText.includes('tokens/s'),'Resources missing')
  m('runOptions')
  click('#ms-parallel')
  m('inspectPlan');await ready()
  check(q('.mi-title').textContent.includes('Sequential run'),'Ignored sequential preference')
  click('#ms-sheet .mi-node[data-mi-id=analysis]')
  click('#ms-sheet .mi-selected [data-m=inspectFocus]')
  await wait(()=>!q('#ms-sheet').open)
  check(q('[data-field=name]').value==='Marta','Focus changed the wrong block')
  set('#mesa [data-field=role]','')
  await inspect()
  check(q('.mi-error')&&q('.mi-node.mi-bad[data-mi-id=analysis]')&&!q('.mi-metrics'),'Missing task must block estimates')
  await shot('en-canvas-repair')
  click('#ms-sheet .mi-issues [data-m=inspectFocus]')
  await wait(()=>!q('#ms-sheet').open)
  check(q('[data-field=name]').value==='Marta'&&!q('[data-field=role]').value,'Fix action lost the edit')
  check((await rpc('mesaList',{pid})).items[0].revision===saved.revision,'Diagnostic changed the saved circuit')
  check(!(await rpc('mesaStatus',{pid})).job&&!(await rpc('mesaInboxList',{pid})).items.length,'Inspection caused a run')
