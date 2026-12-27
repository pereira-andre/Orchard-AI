  const check=(ok,message)=>{if(!ok)throw Error(message)}
  const ui=name=>document.querySelector('[data-a="guardian'+name+'"]')
  await guardianPanel()
  check(ui('Start')&&!(await rpc('guardianState')).enabled,'Iniciou sem consentimento')
  await shot('guardian-start')
  a('guardianStart')
  check(!(await rpc('guardianState')).enabled,'A revisão iniciou a observação')
  const original=rpc
  let approved=false,visible=false
  const summary={at:Date.now(),processes:38,connections:21,listeners:4,startup:5}
  const change={title:'Itens de arranque',items:'<b>Teste</b>',why:'Confere estas alterações nas definições do sistema.'}
  try{
    // Testar a confirmação sem observar processos ou ligações da pessoa.
    rpc=async(op,options)=>{
      if(op==='guardianStart'){approved=options.confirmed===true;visible=approved;return {}}
      if(op==='guardianStop')visible=false
      if(op.startsWith('guardian'))return visible?{enabled:true,reference:summary,last:summary,
         current:[change],notices:[{at:summary.at,changes:[change]}]}:{enabled:false}
      return original(op,options)
    }
    a('submit')
    await wait(()=>ui('Check'))
    check(approved&&$('#guardianView').textContent.includes('<b>Teste</b>')&&!$('#guardianView b'),'Falha da confirmação ou escape')
    await shot('guardian-check')
    a('guardianStop')
    await wait(()=>ui('Start'))
    check(!visible,'Não parou a observação')
    a('close')
  }finally{rpc=original}
