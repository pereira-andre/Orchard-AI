  const check=(ok,message)=>{if(!ok)throw Error(message)}
  const shown=()=>modal.open&&modal.dataset.kind==='review'
  a('mode')
  await shot('programmer-menu')
  a('programMode')
  await wait(()=>modal.open&&modal.dataset.kind==='project')
  set('#folder','ROOT_FOLDER')
  a('submit')
  await wait(()=>programmer&&agent&&!modal.open)
  check($('#mode').textContent==='Programador','Falta a indicação do modo')
  check($('#web').hidden&&$('#terminal').hidden&&!draft().entry,'As ferramentas avulsas devem ficar inativas')
  a('tools')
  check(!$('#popup [data-a=files],#popup [data-a=pickWeb],#popup [data-a=pickTerminal]'),'Operação na pasta original disponível no Programador')
  check(!!$('#popup [data-a=attach]'),'Os anexos devem continuar disponíveis')
  hidePopup()
  if(state.models.includes('9')){
    a('programModel')
    await wait(()=>state.prefs.model==='9'&&$('#programBar button').hidden)
  }else check(state.prefs.model==='4'&&$('#programBar button').hidden,'Modelo recomendado indisponível')
  set('#prompt','Cria um ficheiro exemplo.py com uma função que soma dois números.')
  await shot('programmer')
  a('send')
  await wait(()=>shown()&&busy?.proposal?.kind==='program_start')
  check(modal.textContent.includes('ROOT_FOLDER'),'Falta a pasta autorizada')
  check(document.activeElement.dataset.a==='decline','Foco inicial deve evitar aprovações acidentais')
  await shot('programmer-start')
  const taskID=cid,proposalToken=busy.proposal.token,taskProject=pid
  a('close')
  a('addProject')
  set('#pname','Outro projeto')
  a('submit')
  await wait(()=>!modal.open&&pid!==taskProject)
  check(!programmer&&!agent&&busy?.proposal?.token===proposalToken,'A mudança de projeto afetou o pedido')
  click('[data-a=project][data-id="'+taskProject+'"]')
  await wait(()=>pid===taskProject)
  click('[data-a=chat][data-id="'+taskID+'"]')
  await wait(()=>shown()&&programmer&&busy?.proposal?.token===proposalToken)
  a('close')
  a('review')
  a('decline')
  await wait(()=>!busy&&!modal.open)
  const result=turns.at(-1)
  check(result.meta.programmer&&!result.meta.written&&!result.meta.error,'Recusa não respeitada')
  check(!state.loaded||!(await rpc('init')).loaded,'A recusa não deve carregar o modelo')
  a('mode');a('chatMode')
  check(!programmer&&!agent&&!$('#web').hidden&&!$('#terminal').hidden,'Não recuperou o modo Conversa')

  // Propostas de demonstração. Nunca chamar o serviço para as aceitar.
  const checks=[
    {name:'Testes locais',ok:true,output:'OK\n<script>texto literal</script>'},
    {name:'Compilação',ok:true,output:'Orchard AI.app'}
  ]
  const files=[
    {path:'ui/index.html',created:false,diff:'@@ -1 +1 @@\n-<h1>Olá</h1>\n+<h1>Olá, mundo!</h1>'},
    {path:'tests/exemplo.py',created:true,diff:'@@ -0,0 +1 @@\n+assert 1 + 1 == 2'}
  ]
  const spec={goal:'Alterar a saudação',criteria:'Mostrar <h1>Olá, mundo!</h1>',verification:'Abrir a página e ler o título.'}
  const review='Verifiquei a saudação no título e a codificação.'
  const simulated={kind:'program_changes',token:'abc',root:'ROOT_FOLDER',overview:'Atualizei o texto de boas-vindas e criei um teste.',orchard:true,files,checks,spec,review}
  busy={cid,live:true,text:'',status:'',meta:{model:'9',agent:true,programmer:true,steps:[]}}
  receiveEvent({event:'proposal',cid,proposal:simulated})
  check(shown()&&$$('.changes details').length===2&&$$('.checks details').length===2,'O resumo está incompleto')
  check([spec.goal,spec.criteria,spec.verification,review].every(t=>modal.textContent.includes(t)),'Faltam os critérios ou a revisão')
  check(!modal.querySelector('h1,script')&&modal.querySelector('.review .add').textContent.includes('<h1>'),'O código deve ser mostrado como texto')
  const analysis=$('.programReview .modelNotes')
  check(analysis&&!analysis.open,'A análise deve começar recolhida')
  for(const section of ['.changes','.checks'])
    check(!!($('.programReview '+section).compareDocumentPosition(analysis)&Node.DOCUMENT_POSITION_FOLLOWING),'A análise está a esconder as alterações ou verificações')
  await shot('programmer-changes')
  click('.programReview .modelNotes summary')
  check(analysis.open&&analysis.innerText.includes(review),'A análise completa não está acessível')
  click('.changes details:nth-child(2) summary')
  check($$('.changes details[open]').length===2,'Falta a diferença do segundo ficheiro')
  const originalRpc=rpc
  let decisions=0
  try{
    rpc=async(op,req)=>{
      decisions++
      check(op==='decide'&&req.token==='abc'&&req.accept&&decisions===1,'Autorização inesperada')
      // O servidor já pediu a decisão seguinte antes da resposta à primeira.
      receiveEvent({event:'proposal',cid,proposal:{kind:'program_install',token:'def',path:'~/Applications/Orchard AI.app',summary:'A aplicação compilada foi verificada.'}})
      return true
    }
    await decide(true)
  }finally{rpc=originalRpc}
  check(decisions===1&&busy.proposal?.token==='def','A decisão inicial não pode confirmar nem apagar a instalação')
  check(shown()&&$('#modal [data-a=approve]').textContent==='Instalar aplicação','A instalação exige nova confirmação')
  check($('#modal [data-a=decline]').textContent.includes('Manter'),'Falta a alternativa a instalar')
  await shot('programmer-install')
  a('close')
  busy=null
  render(true)
  const sample=document.createElement('div')
  sample.innerHTML=turnHTML({id:'demo',role:'assistant',text:'Ficheiros atualizados.',meta:{programmer:true,model:'9',changed:files.map(f=>f.path),written:true,checks}},0)
  check(sample.querySelectorAll('.programReport li').length===2&&!sample.querySelector('script'),'Relatório incorreto')
  sample.innerHTML=programReport({programmer:true,checks,spec,review})
  check(sample.textContent.includes(spec.criteria)&&sample.textContent.includes(review)&&!sample.querySelector('h1'),'Relatório SDD incorreto')
  state.previousCode='Código do projeto · 2 ficheiros'
  state.previousApp='Orchard AI 1.3'
  for(const key of ['restoreCode','restoreApp']){
    a('settings');a(key)
    check(modal.open&&modal.dataset.kind==='recovery'&&$('#modal [data-a=recover]').dataset.id===key,'Falta confirmação de reposição')
    a('close')
  }
  if(state.orchardSource){
    a('tools');a('orchardProject')
    await wait(()=>programmer&&project().folder===state.orchardSource)
    await shot('programmer-orchard')
  }
