  // Conversas artificiais, sem pedidos ao modelo ou ao armazenamento de sessões.
  const check=(ok,message)=>{if(!ok)throw Error(message)}
  smartReady=false
  clearTimeout(smartTimer)
  cid='ensaio'
  state.chats.unshift({id:cid,pid,title:'Teste de fluidez'})
  const question=i=>({id:'m'+i,cid,role:'user',text:'Podes explicar como fazer este bolo?',meta:{}})
  const answer=i=>({id:'m'+i,cid,role:'assistant',
    text:'A receita usa **cardamomo** e canela.\n\n1. Junta os ingredientes.\n2. Leva ao forno durante 30 minutos.',
    meta:{model:'4',tps:19,steps:['Consultar o ficheiro']}})
  const original=md.render
  let calls=0
  md.render=function(...args){calls++;return original.apply(this,args)}
  const measure=fn=>{
    const start=performance.now()
    fn()
    void document.body.offsetHeight
    void thread.scrollHeight
    return performance.now()-start
  }
  for(const n of [20,500]){
    turns=Array.from({length:n},(_,i)=>i%2?answer(i):question(i))
    turns[1].meta.selection='Escolha automática'
    const initial=measure(()=>render(true))
    await sleep(120)
    const row=$('#messages article')
    const times=[]
    calls=0
    for(let i=0;i<8;i++){
      const elapsed=measure(()=>render(true))
      if(i)times.push(elapsed)
    }
    sendTest('Fluidez · '+n+' mensagens · abertura '+initial+' ms · mediana de nova apresentação '+times.sort((a,b)=>a-b)[3]+' ms')
    check(row===$('#messages article')&&calls===0,'Recriou mensagens ou reprocessou o Markdown do histórico')
  }

  box.blur()
  const details=$('#messages details.steps'), metric=$('#messages details.chosenModel')
  details.open=metric.open=true
  thread.scrollTop=70
  thread.onscroll()
  const top=thread.scrollTop
  check(!scrolling&&top>0,'Falta uma posição intermédia de leitura')
  const paragraph=$('#messages .markdown p')
  const range=document.createRange(),selection=window.getSelection()
  range.selectNodeContents(paragraph)
  selection.removeAllRanges()
  selection.addRange(range)
  const intact=()=>{
    check(details.isConnected&&details.open&&metric.isConnected&&metric.open,'Perdeu detalhes expandidos')
    check(paragraph.isConnected&&selection.toString()===paragraph.textContent,'Perdeu a seleção de texto')
    check(Math.abs(thread.scrollTop-top)<2,'Alterou a posição de leitura')
  }

  check($$('#messages [data-a=retry]').length===1,'Falta a opção de repetir a última resposta')
  busy={cid,live:true,text:'',status:'A iniciar…',meta:{model:'4',steps:[]}}
  turns=[...turns,question(500)]
  calls=0
  const sendTime=measure(()=>render(true))
  sendTest('Fluidez · enviar depois de 500 mensagens · '+sendTime+' ms')
  check(calls===1&&!$('#messages [data-a=retry]'),'Reprocessou o histórico ou deixou repetir uma resposta em curso')
  intact()
  receiveEvent({event:'step',cid,text:'Ler ficheiro'})
  const steps=$('#live .steps')
  steps.open=true
  receiveEvent({event:'step',cid,text:'Rever resultados'})
  check(steps.open&&steps.textContent.includes('Rever resultados'),'Perdeu detalhes ao apresentar outra operação')
  receiveEvent({event:'delta',cid,text:'Viva'})
  const live=$('#live'), firstText=$('#live .markdown p').firstChild
  busy.nextPaint=0
  receiveEvent({event:'delta',cid,text:' mundo'})
  check(firstText.isConnected&&firstText.data==='Viva mundo','Substituiu texto já apresentado')
  intact()
  const completed={...answer(501),text:busy.text,meta:busy.meta}
  receiveEvent({event:'end',cid,turn:completed})
  intact()
  check(!$('#live')&&live.dataset.turn==='m501'&&steps.isConnected&&steps.open,'Não preservou a última resposta')
  check(live.querySelector('[data-a=retry]')&&$$('#messages [data-a=retry]').length===1,'Opção de repetição desatualizada')

  busy={cid:'outro',live:true,text:'',meta:{model:'4',steps:[]}}
  render()
  check(!$('#messages [data-a=retry]'),'Permitiu repetir durante outra tarefa')
  calls=0
  receiveEvent({event:'end',cid:'outro',turn:{...answer(502),cid:'outro'}})
  check(calls===0&&live.querySelector('[data-a=retry]')&&turns.length===502,'O fim de outra conversa afetou a atual')
  intact()
  turns[1].meta.starred=true
  speaking='m1'
  messages()
  check($('#messages [data-a=smartStar]').getAttribute('aria-pressed')==='true'&&
    $('#messages [data-a=speak]').classList.contains('playing'),'Favorito ou leitura desatualizados')
  receiveEvent({event:'speechEnded'})
  check(!$('#messages .playing'),'Não terminou a leitura')
  state.prefs.webhook='/teste'
  messages()
  check(!!live.querySelector('[data-a=automate]'),'Falta o botão do n8n')
  state.prefs.webhook=''
  messages()
  check(!$('#messages [data-a=automate]'),'Manteve o botão do n8n')
  intact()
  turns=turns.slice(0,-1)
  render(true)
  check(!live.isConnected&&$$('#messages article').length===501,'Deixou uma resposta removida no histórico')
  intact()
  turns=[{...question(0),text:'Histórico atualizado'}]
  render(true)
  check(!paragraph.isConnected&&$('#messages .bubble').textContent==='Histórico atualizado','Reutilizou uma mensagem antiga ao reabrir')
  turns=[]
  cid=null
  render(true)
  check(!$('#messages').childElementCount,'A conversa nova manteve o histórico anterior')
  md.render=original
