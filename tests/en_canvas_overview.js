  // Disposable project. Changing the saved source never edits an embedded design silently.
  const node=(id,type,name,x,y,config={})=>({id,type,name,x,y,config})
  const edge=(from,to,port='out')=>({from,to,port})
  const child=(template,text)=>({
    nodes:[
      node('input','text','Places',0,0,{text}),
      node('step','repeat','Format each stop',282,0,{op:'template',template,limit:'10'}),
      node('out','output','Itinerary',564,0)
    ],edges:[edge('input','step'),edge('step','out')]
  })
  const name='Route format', template='{{index}}. {{item}}'
  const saved=await rpc('mesaSave',{pid,name,graph:child(template,'Source input stays private')})
  const embedded={name,design:JSON.stringify(child('Stop {{index}} · {{item}}',''))}
  const graph={
    nodes:[
      node('batch','json','Delivery batch',0,217,{value:JSON.stringify({stops:'Lisboa\nCoimbra\nPorto',quantity:28})}),
      node('stops','extract','Destinations',425,0,{path:'stops'}),
      node('route','subcircuit','Format route',677,0,embedded),
      node('qty','extract','Units in stock',290,365,{path:'quantity'}),
      node('check','condition','Enough stock?',575,365,{op:'gte',contains:'24'}),
      node('join','merge','Dispatch list',932,217),
      node('ok','output','Ready to ship',1214,217),
      node('low','output','Restock',870,365)
    ],
    edges:[edge('batch','stops'),edge('stops','route'),edge('batch','qty'),edge('qty','check'),
      edge('route','join'),edge('check','join','yes'),edge('join','ok'),edge('check','low','no')]
  }
  const main=(await rpc('mesaSave',{pid,name:'Dispatch overview',graph})).item
  const q=s=>document.querySelector('#mesa '+s),m=key=>click('#mesa [data-m="'+key+'"]')
  const ready=()=>wait(()=>q('#ms-title')&&!q('#ms-title').disabled)
  const check=(v,msg)=>{if(!v)throw Error(msg+' '+q('#ms-notice')?.textContent)}
  const face=id=>click('#mesa [data-node="'+id+'"] .mc-face')
  const review=async()=>{
    m('compareSub')
    await wait(()=>q('#ms-sheet[open] [data-m=updateSub]')&&!q('#ms-title').disabled)
    check(!q('#ms-sheet').textContent.includes('Source input stays private'),'Leaked input')
  }
  const run=async()=>{
    m('run')
    await wait(()=>!q('#ms-title').disabled&&q('#ms-status').textContent.includes('Completed'))
  }
  a('mesa');await ready()
  check(q('#ms-title').value==='Dispatch overview','Open newest circuit')
  face('route')
  check(q('.ms-sub-status').textContent.includes('differs'),'Missing saved edit')
  await review()
  check(q('.ms-sub-old pre').textContent.includes('Stop')&&q('.ms-sub-new pre').textContent===template,'Old and new settings')
  await shot('en-canvas-update')
  m('dismiss')
  await run()
  check(q('#ms-side pre').textContent.includes('Stop 1 · Lisboa'),'Dismissing changed the copy')
  face('route')
  await review()
  m('updateSub');await ready()
  check(q('.ms-sub-status').textContent.includes('Matches'),'Copy not updated')
  m('undo')
  check(q('.ms-sub-status').textContent.includes('differs'),'Undo did not restore the embedded version')
  m('redo')
  check(q('.ms-sub-status').textContent.includes('Matches'),'Redo lost the approved version')
  m('save');await ready()
  const fresh=(await rpc('mesaList',{pid})).items.find(s=>s.id===main.id)
  check(fresh.revision!==main.revision&&!fresh.minutes&&!JSON.stringify(fresh).includes('Source input stays private'),'Unsafe save')
  m('hide');m('fit')
  const transform=()=>q('.mc-world').style.transform,width=()=>q('.mc-board').clientWidth
  const full=width(),start=transform()
  await run()
  check(q('#ms-side pre').textContent.includes('1. Lisboa'),'Updated version did not run')
  check(q('#ms-side.ms-floating')&&width()===full&&transform()===start,'Opening results moved the diagram')
  click('.mc-monitor')
  const wire=index=>{
    const route=q('.mc-route')
    route.value=String(index)
    route.dispatchEvent(new Event('change',{bubbles:true}))
  }
  wire(4)
  check(q('.mc-value').textContent.includes('3. Porto')&&!q('.mc-value').hidden,'Value missing from wire')
  await shot('en-canvas-overview')
  wire(7)
  check(q('.mc-value').hidden&&q('.mc-phase').textContent==='Skipped','Skipped path showed a value')
  click('.mc-next')
  check(q('.mc-route').value==='0'&&q('.mc-details').dataset.wire==='json','Wrap to first connection')
  click('.mc-monitor')
  click('.mc-dock-report')
  check(width()<full,'Docking results')
  click('.mc-dock-report')
  check(width()===full,'Floating results')
  m('hide')
  click('.mc-locate')
  set('#mesa .mc-query','enough')
  q('.mc-query').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}))
  check(q('[data-node=check] .mc-face[aria-pressed=true]')&&q('.mc-finder').hidden,'Jump to matching block')
  face('route')
  await rpc('mesaSave',{pid,name,circuit:saved.item.id,revision:saved.item.revision,graph:child(template,'Another example')})
  m('compareSub');await ready()
  check(q('#ms-sheet[open]').textContent.includes('connections match')&&!q('[data-m=updateSub]'),'Substituted text should not trigger an update')
  m('dismiss')
  await rpc('mesaSave',{pid,name,graph:child('Pickup {{item}}','Another example')})
  m('compareSub');await ready()
  check(document.querySelectorAll('#ms-sheet[open] [data-m=reviewSub]').length===2&&!q('[data-m=updateSub]'),'Ambiguous source chosen automatically')
  m('reviewSub');await ready()
  check(q('[data-m=updateSub]')&&q('.ms-sub-new').textContent.includes('Pickup'),'Explicit source selection')
  m('dismiss')
  check(q('.ms-sub-status').textContent.includes('share this name'),'Picker left stale source status')
  m('back');await wait(()=>!document.querySelector('#mesa'))
