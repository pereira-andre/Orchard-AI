  // The block picker must validate snapshots as carefully as the gallery.
  const node=(id,type,x,config={})=>({id,type,x,y:0,config})
  const wrap=inner=>{
    const nodes=[node('source','text',0,{text:'Private source sample'})]
    if(inner)nodes.push(node('child','subcircuit',282,{name:'Child',design:JSON.stringify(inner)}))
    nodes.push(node('result','output',564))
    return {nodes,edges:nodes.slice(1).map((n,i)=>({from:nodes[i].id,to:n.id,port:'out'}))}
  }
  const save=async(name,graph)=>(await rpc('mesaSave',{pid,name,graph})).item
  await save('Disconnected example',{...wrap(),edges:[]})
  await save('Three nested levels',wrap(wrap(wrap(wrap()))))
  const earlier=await save('Changed example',wrap())
  await save('Working example',wrap())
  const parent=wrap(wrap())
  parent.nodes[0].config.text='Parent input'
  parent.nodes[1].config={}
  const saved=await save('Parent circuit',parent)
  const q=s=>document.querySelector('#mesa '+s)
  const m=key=>click('#mesa [data-m="'+key+'"]')
  const ready=()=>wait(()=>q('#ms-title:enabled'))
  const check=(v,msg)=>{if(!v)throw Error(msg+' '+q('#ms-notice')?.textContent)}
  const pick=async(name,change)=>{
    m('chooseSub')
    const rows=[...document.querySelectorAll('#ms-sheet[open] [data-m=bindSub]')]
    const row=rows.find(b=>b.textContent.includes(name))
    check(row,'Missing saved circuit '+name)
    if(change)await change()
    click('#ms-sheet [data-m=bindSub][data-index="'+row.dataset.index+'"]')
    await ready()
  }
  a('mesa');await ready()
  click('#mesa [data-node=child] .mc-face')
  for(const name of ['Disconnected example','Three nested levels','Changed example']){
    await pick(name,name==='Changed example'?()=>rpc('mesaSave',{pid,circuit:earlier.id,revision:earlier.revision,
      name:'New version',graph:wrap()}):null)
    check(!q('#ms-notice').hidden&&!q('.ms-sub-status'),'Invalid or stale source accepted')
    check(q('#ms-edited').hidden&&q('[data-m=undo]').disabled,'Rejected copy changed the drawing')
  }
  await pick('Working example')
  check(q('.ms-sub-status')&&!q('#ms-edited').hidden,'Valid source rejected')
  m('save');await ready()
  const row=(await rpc('mesaList',{pid})).items.find(item=>item.id===saved.id)
  const copy=row.graph.nodes.find(n=>n.id==='child').config
  check(copy.name==='Working example'&&!copy.design.includes('Private source sample'),'Incorrect or unredacted copy')
