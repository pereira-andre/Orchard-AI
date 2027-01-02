  // Disposable project. The only scheduled circuit transforms local text.
  const item={pid,kind:'reminder',name:'Review the weekly plan',note:'Check the next milestones',schedule:'once',at:Date.now()+7200000}
  const draft=await rpc('routinePreview',{item})
  await rpc('routineApprove',{token:draft.token})
  const graph={nodes:[{id:'a',type:'text',name:'Brief',config:{text:'New request'}},{id:'b',type:'output',name:'Result'}],edges:[{from:'a',to:'b',port:'out'}]}
  const target=(await rpc('mesaSave',{pid,name:'Morning briefing',graph})).item
  const plan={pid,circuit:target.id,revision:target.revision,minutes:360}
  const {token}=await rpc('mesaSchedule',plan)
  await rpc('mesaSchedule',{...plan,token})
  await rpc('mesaSave',{pid,name:'Sort incoming requests',graph})
  a('routines')
  await wait(()=>$('[data-a=routineCenter]'))
  a('routineCenter')
  const rows=()=>document.querySelectorAll('#routineControl [data-cc=details]')
  await wait(()=>rows().length===3)
  for(const label of ['Control Center','Scheduled','Resources','Permissions','Morning briefing','Pause all projects']){
    if(!modal.innerText.includes(label))throw Error(label+' missing from '+modal.innerText)
  }
  await shot('en-center')
  click('#routineControl [data-value=next]')
  await wait(()=>rows().length===2)
  click('#routineControl [data-cc=all]')
  await wait(()=>!$('#routineControl [data-cc=all]')&&rows().length===0)
  if((await rpc('routineList')).summary.active)throw Error('An automation is still active')
  click('#routineControl [data-value=all]')
  await wait(()=>rows().length===3)
  if($('#routineControl').innerText.includes('Próxima'))throw Error('Unexpected translation')
  // Delay validation so we can exercise the double-click window deterministically.
  const real=window.rpc
  let proceed, checks=0
  window.rpc=async(op,data)=>{
    if(op==='mesaCheck'){
      checks++
      await new Promise(resolve=>{proceed=resolve})
    }
    return real(op,data)
  }
  try{
    click('#routineControl [data-value="circuit/'+target.id+'"]')
    await wait(()=>$('#routineControl [data-cc=run]'))
    click('#routineControl [data-cc=run]')
    await wait(()=>proceed)
    const run=$('#mesa [data-m=run]')
    if(!run.disabled||!$('#ms-title').disabled)throw Error('Control Center did not lock the canvas during checks')
    run.click()
    if(checks!==1)throw Error('More than one check was started')
  }finally{window.rpc=real;proceed?.()}
  await wait(()=>$('#ms-status')?.textContent.includes('Completed'))
  if($('#ms-side pre').textContent!=='New request')throw Error('Wrong circuit output')
