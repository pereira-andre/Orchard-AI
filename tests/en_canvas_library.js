  // Data-only preview and insertion. No model, source or schedule is launched.
  const q=s=>document.querySelector('#mesa '+s), all=s=>[...document.querySelectorAll('#mesa '+s)]
  const m=key=>click('#mesa [data-m="'+key+'"]')
  const ready=()=>wait(()=>q('#ms-title')&&!q('#ms-title').disabled)
  const sheet=async key=>{await wait(()=>q('#ms-sheet[open] [data-m="'+key+'"]'));await ready()}
  const check=(v,msg)=>{if(!v)throw Error(msg+' '+q('#ms-notice')?.textContent)}
  const filter=(id,value)=>{const el=q(id);el.value=value;el.dispatchEvent(new Event('change',{bubbles:true}))}
  const index=async()=> (await rpc('mesaTemplates',{pid})).items
  const rows=()=>all('.ml-list .ms-design')
  const pick=async (name,action)=>{
    const row=rows().find(el=>el.innerText.includes(name))
    check(row,'Missing gallery entry '+name)
    row.click();await sheet(action)
  }
  a('mesa');await ready()
  m('browseLibrary');await sheet('openExample')
  check(rows().length>=9,'Missing samples')
  await pick('Two-agent review','insertTemplate')
  check(q('.ml-needs').innerText.includes('Local model'),'Undeclared model')
  check(all('.ml-node').length===5&&all('.ml-view path[stroke]').length===5,'Missing branches')
  check(q('.ml-preview').scrollWidth<=q('.ml-preview').clientWidth+1,'Preview overflow')
  const action=q('.ml-apply').getBoundingClientRect()
  check(action.bottom<=q('.ml-preview').getBoundingClientRect().bottom+1,'Primary actions obscured')
  await shot('en-canvas-library')
  filter('#ml-kind','source');await sheet('openExample')
  check(q('.ml-needs').innerText.includes('Internet')&&!q('[data-m=insertTemplate]'),'Website access or input')
  filter('#ml-kind','')
  set('#ml-search','Does not exist')
  check(!rows().length&&!q('[data-m=openExample]'),'Old preview still available')
  set('#ml-search','Organize text');await sheet('insertTemplate')
  m('duplicateTemplate');await sheet('saveTemplate')
  set('#ms-template-name','Order <b>items</b>');m('saveTemplate');await sheet('useTemplate')
  check(!q('.ml-title b')&&!q('.ml-list b')&&(await index()).length===1,'Unescaped or missing copy')
  m('renameTemplate');await sheet('saveTemplate')
  set('#ms-template-name','Sort and format');m('saveTemplate');await sheet('useTemplate')
  const [base]=await index()
  check(base.name==='Sort and format','Rename failed')
  m('duplicateTemplate');await sheet('saveTemplate')
  set('#ms-template-name','Sorted list');m('saveTemplate');await sheet('useTemplate')
  const [copy,original]=await index()
  check(copy.name==='Sorted list'&&base.id===original.id&&copy.id!==original.id,'Copy replaced the original')
  filter('#ml-source','saved');await sheet('insertTemplate')
  check(rows().length===2,'Saved filter')
  const before=all('.mc-node').length
  m('insertTemplate');await ready()
  check(all('.mc-node').length===before+1&&q('[data-type=subcircuit]'),'Missing inserted subcircuit')
  m('save');await ready()
  const [parent]=(await rpc('mesaList',{pid})).items
  const sub=parent.graph.nodes.find(n=>n.type==='subcircuit')
  check(sub.config.name===copy.name&&!parent.minutes,'Insertion changed schedule or source')
  check(JSON.parse(sub.config.design).nodes.find(n=>n.type==='text').config.text==='','Copied the original input')
  m('undo');await ready()
  check(all('.mc-node').length===before&&!q('[data-type=subcircuit]'),'Undo did not remove the copy')
