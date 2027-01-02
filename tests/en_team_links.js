  // Nested team references can be repaired without replacing or editing their sources.
  const part=(type,id,config={})=>({id,type,name:id,config,x:id==='start'?0:id==='end'?564:282,y:0})
  const wrap=middle=>({nodes:[part('text','start',{text:'Incoming sample'}),middle,part('output','end')],
    edges:[{from:'start',to:middle.id,port:'out'},{from:middle.id,to:'end',port:'out'}]})
  const copy=(id,inside)=>part('subcircuit',id,{name:id,design:JSON.stringify(inside)})
  const name='Nested import'
  const graph=wrap(copy('Report',wrap(copy('Formatting',wrap(part('agent','Research',{member:'unbound',role:'Preserve headings'}))))))
  await rpc('mesaSave',{pid,name,graph})
  const q=s=>document.querySelector('#mesa '+s),m=key=>click('#mesa [data-m="'+key+'"]')
  const ready=()=>wait(()=>q('#ms-title')&&!q('#ms-title').disabled)
  const sheet=async key=>{await ready();await wait(()=>q('#ms-sheet[open] [data-m="'+key+'"]'))}
  const check=(v,msg)=>{if(!v)throw Error(msg)}
  a('mesa');await ready()
  m('team');await sheet('teamBlank')
  click('#ms-sheet [data-m=teamPreset][data-index="0"]')
  m('teamSave');await sheet('accept');m('accept');await sheet('teamNew');m('dismiss')
  const [member]=(await rpc('mesaTeamList',{pid})).items
  const saved=async()=> (await rpc('mesaList',{pid})).items[0].graph
  click('[data-node=Report] .mc-face')
  m('teamLinks');await sheet('linkApply')
  check(q('#ms-sheet').innerText.includes('Formatting → Research'),'Path in embedded circuit')
  check(q('[data-link-index]').value==='','Imported link should be empty')
  set('#ms-sheet [data-link-index]',member.id)
  m('linkApply');await ready()
  check(!(q('#ms-sheet').open),'Selection applied')
  check(JSON.stringify(await saved()).includes('unbound'),'Link must not be saved yet')
  m('undo');click('[data-node=Report] .mc-face');m('teamLinks');await sheet('linkApply')
  check(q('[data-link-index]').value==='','Undo team link')
  m('dismiss');m('redo');m('save');await ready()
  const changed=await saved()
  check(JSON.stringify(changed).includes(member.id),'Repaired link')
  check(!(await rpc('mesaCheck',{pid,graph:changed})).issues.length,'Valid embedded link')
  const {text}=await rpc('mesaExport',{pid,name,graph:changed})
  check(JSON.parse(text).version===5&&text.includes('unbound')&&!text.includes(member.id),'Link on export')
  m('back');await wait(()=>!document.querySelector('#mesa'))
