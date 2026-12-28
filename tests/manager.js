  // Catálogo simulado. Nenhum modelo é transferido, aberto ou removido no computador.
  const check=(ok,message)=>{if(!ok)throw Error(message)}
  const manager=action=>'#modelManager [data-mgr="'+action+'"]'
  const go=(action,id)=>click(manager(action)+(id?'[data-model="'+id+'"]':''))
  const settled=()=>$('#modelManager[aria-busy=false]')
  const original=rpc, previous=state
  const tag='llama3.2:3b', llama='ollama:'+tag, mlx='mlx:teste'
  const local={
    '4':{engine:'MLX',label:'Qwen3.5 4B',name:'4',detail:'Original',size:2400000000},
    [llama]:{engine:'Ollama',label:'Llama 3.2',name:tag,detail:tag,size:2000000000,capabilities:['tools']},
    [mlx]:{engine:'MLX',label:'Família de teste',name:'teste',detail:'Modelo de texto',size:5200000000}
  }
  const favorite=[],hidden=[]
  let proposal,applied=0,cancelled=0,offline=false,pendingApply,reviewed=0
  const models=()=>({
    state:{...state,catalog:local,models:Object.keys(local),prefs:{...state.prefs},autoCandidates:['4']},
    favorites:favorite.slice(),hidden:hidden.slice(),online:!offline,mlxFolder:'Models',notice:'',
    suggestions:[{name:tag,label:'Llama 3.2',detail:'Conversa rápida',size:2000000000},
      {name:'gemma3:4b',label:'Gemma 3',detail:'Texto e imagem',size:3300000000}]
  })
  try{
    state={...state,prefs:{...state.prefs,model:'4',autoModel:false}}
    rpc=async(op,args={})=>{
      if(op==='managerList')return models()
      if(op==='managerFlag'){
        const rows=args.flag==='favorite'?favorite:hidden
        if(args.value)rows.push(args.model)
        else rows.splice(rows.indexOf(args.model),1)
        return models()
      }
      if(op==='prefs'){
        check(args.prefs.model===llama&&args.prefs.autoModel===false,'A escolha não foi manual')
        return {...state.prefs,...args.prefs}
      }
      if(op==='managerReview'){
        reviewed++
        proposal=args
        return {token:'consentimento',title:'Confirmar operação',detail:args.name+' <b>nome de teste</b>'}
      }
      if(op==='managerCancel'){
        cancelled++
        if(pendingApply)pendingApply({...models(),notice:'Cancelado.'})
        pendingApply=null
        return true
      }
      if(op==='managerApply'){
        check(args.confirmed&&args.token==='consentimento','Consentimento incorreto')
        applied++
        return new Promise(resolve=>{pendingApply=resolve})
      }
      if(op.startsWith('manager'))throw Error('Operação inesperada '+op)
      return original(op,args)
    }
    a('model')
    click('#popup [data-a=modelManager]')
    await wait(settled)
    check($$('.mgrRow').length===3&&$('#modelManager').innerText.includes('2,4 GB'),'Faltam modelos ou tamanhos')
    check(!applied&&!reviewed,'Pedido de instalação ao abrir')
    set('#mgrSearch','familia')
    check($$('.mgrRow').length===1&&$('.mgrRow strong').innerText==='Família de teste','Pesquisa com acentos')
    set('#mgrSearch','ferramentas')
    check($$('.mgrRow').length===1&&$('.mgrRow strong').innerText==='Llama 3.2','Pesquisa por capacidades')
    set('#mgrSearch','')
    go('favorite',llama)
    await wait(settled)
    check($('.mgrRow strong').innerText==='Llama 3.2','Favorito fora do topo')
    go('hidden',mlx)
    await wait(settled)
    check(!$(manager('hidden')+'[data-model="4"]:enabled'),'O modelo escolhido pode ser ocultado')
    const filter=value=>{$('#mgrFilter').value=value;$('#mgrFilter').dispatchEvent(new Event('change'))}
    filter('hidden')
    check($$('.mgrRow').length===1&&$('.mgrRow strong').innerText==='Família de teste','Filtro de ocultos')
    filter('all')
    check($('#modelManager').scrollWidth<=$('#modelManager').clientWidth,'Painel demasiado largo')
    await shot('manager-installed')
    go('close')
    await wait(()=>!modelManager.visible())
    a('model')
    const quick=$$('#popup [data-a=chooseModel]').map(b=>b.dataset.id)
    check(quick[0]===llama&&!quick.includes(mlx),'Favoritos ou visibilidade no menu')
    click('#popup [data-a=modelManager]')
    await wait(settled)
    go('catalog')
    check($$('.mgrRow').length===2&&$$(manager('pull')).length===1,'O catálogo propõe uma reinstalação')
    await shot('manager-catalog')
    set('#mgrSearch','grupo/outro:1b')
    go('pull')
    await wait(()=>!!$(manager('approve')))
    check(proposal.op==='pull'&&proposal.name==='grupo/outro:1b'&&!applied,'Transferência sem aprovação')
    check(!$('.mgrPlan b')&&$('.mgrPlan').textContent.includes('<b>'),'A autorização interpreta HTML')
    go('back')
    await wait(settled)
    check(cancelled===1&&!applied,'Revisão sem cancelamento')
    set('#mgrSearch','')
    go('pull','gemma3:4b')
    await wait(()=>!!$(manager('approve')))
    go('approve')
    await wait(()=>!!pendingApply)
    modelManager.progress({percent:43,message:'Teste'})
    check($('#modelManager progress').value===43&&$('#mgrStep').textContent.includes('43%'),'Progresso em falta')
    go('cancel')
    await wait(settled)
    check(cancelled===2&&applied===1,'A transferência não foi cancelada')
    go('delete',tag)
    await wait(()=>!!$(manager('approve')))
    check(proposal.name===tag&&proposal.op==='delete'&&applied===1,'Remoção sem revisão')
    go('back')
    await wait(settled)
    offline=true
    go('refresh')
    await wait(settled)
    go('catalog')
    check($(manager('setup'))&&$(manager('pull')).disabled,'Permite transferência com o motor desligado')
    go('local')
    go('mlx')
    check($(manager('folder'))&&$('#mgrConfirm').innerText.includes('Models'),'Não explica a importação MLX')
    go('back')
    await wait(settled)
    go('close')
    await wait(()=>!modelManager.visible())
    a('settings')
    click('[data-id=models]')
    set('#instructions','Texto por guardar')
    click('#modal [data-a=modelManager]')
    await wait(settled)
    go('choose',llama)
    await wait(()=>!modelManager.visible())
    check($('#instructions').value==='Texto por guardar'&&$('#pmodel').value===llama,'Perdeu as definições por guardar')
    check(state.prefs.model===llama&&$('#model').textContent.includes('Llama'),'Novo modelo não selecionado')
    a('close')
  }finally{rpc=original;state=previous;modelManager.reset()}
