  // Projeto temporário. A Mesa só recebe perfis depois da confirmação.
  const q=sel=>document.querySelector('#mesa '+sel)
  const m=key=>click('#mesa [data-m="'+key+'"]')
  const s=key=>click('#ms-sheet[open] [data-m="'+key+'"]')
  const ready=()=>wait(()=>q('#ms-title')&&!q('#ms-title').disabled)
  const sheet=async key=>{
    await ready()
    await wait(()=>q('#ms-sheet[open] [data-m="'+key+'"]'))
  }
  const check=(v,text)=>{if(!v)throw Error(text+' '+q('#ms-notice')?.textContent)}
  const list=async()=> (await rpc('mesaTeamList',{pid})).items
  const preset=i=>click('#ms-sheet [data-m=teamPreset][data-index="'+i+'"]')
  const field=(k,v)=>set('#ms-sheet [data-mt="'+k+'"]',v)
  const approve=async()=>{
    s('teamSave');await sheet('accept');s('accept');await sheet('teamNew')
  }
  a('mesa');await ready();m('new')
  m('team');await sheet('teamBlank')
  preset(0);s('teamSave');await sheet('accept')
  check(q('#ms-sheet pre').textContent.includes('Criar agente'),'Idioma da autorização')
  s('dismiss');check(!(await list()).length,'Não guardar sem autorização')
  m('team');await sheet('teamBlank');preset(0)
  click('#ms-sheet [data-mt=memory]');click('#ms-sheet [data-mt=library]')
  await approve()
  for(const i of [1,4]){s('teamNew');preset(i);await approve()}
  const members=await list()
  check(members.map(p=>p.job).join('|')==='Análise financeira|Pesquisa|Supervisão','Funções da equipa')
  await shot('mesa-roster')
  s('teamLineup')
  for(const i of [1,0,2])click('#ms-sheet [data-m=teamStep][data-profile="'+members[i].id+'"]')
  field('title','Revisão semanal')
  field('brief','Revê as notas do projeto e resume as decisões em aberto.')
  click('#ms-sheet [data-mt=supervisor]')
  check(q('.mt-route').textContent==='Texto → Marta → Duarte → Sofia → Resultado','Ordem da equipa')
  await shot('mesa-handoff')
  s('teamBuild');await ready();m('save');await ready()
  const [saved]=(await rpc('mesaList',{pid})).items
  const {text}=await rpc('mesaExport',{pid,name:saved.name,graph:saved.graph})
  check(members.every(p=>!text.includes(p.id)&&!text.includes(p.instructions)),'Perfil privado na exportação')
  const imported=await rpc('mesaImport',{pid,text})
  check(imported.graph.nodes.filter(n=>n.config.member==='unbound').length===3,'Referência ativa após a importação')
  m('team');await sheet('teamEdit')
  for(const i of [2,3,5]){s('teamNew');preset(i);await approve()}
  set('#ms-sheet .mt-search input','documental')
  check(q('.mt-row:not([hidden])')?.textContent.includes('Inês'),'Pesquisa na equipa')
  set('#ms-sheet .mt-search input','')
  check(document.querySelectorAll('#ms-sheet .mt-row:not([hidden])').length===6,'Repor o filtro')
  s('teamEdit');s('teamDelete');await sheet('accept')
  check(q('#ms-sheet pre').textContent.includes('Duarte')&&(await list()).length===6,'Aguardar confirmação')
  s('accept');await sheet('teamNew')
  check((await list()).length===5,'Eliminar só o perfil escolhido')
  s('dismiss');m('back');await wait(()=>!document.querySelector('#mesa'))
