'use strict'

const automaticHint='O Orchard escolhe entre os modelos Qwen3.5 originais instalados, conforme a tarefa e os recursos disponíveis.'
const canChooseAuto=()=>!!state.autoCandidates?.length

function modelMenu(el){
  const pc=state.platform==='desktop'
  if(pc&&!state.models.length)return pcSetup.open()
  if(!state.models.length)return modelManager.open()
  const auto=state.prefs.autoModel
  const {favorites=[],hidden=[]}=state.modelManager||{}
  const items=state.models.filter(m=>!hidden.includes(m)||(!auto&&state.prefs.model===m))
    .sort((a,b)=>Number(favorites.includes(b))-Number(favorites.includes(a)))
    .map(m=>['chooseModel',favorites.includes(m)?'pin':'cpu',esc(modelLabel(m)),m,esc(modelDetail(m)),!auto&&state.prefs.model===m])
  if(canChooseAuto()||auto)items.unshift(['chooseAuto','wand','Automático','',canChooseAuto()?
    'Adapta o Qwen3.5 original a cada pedido':'Sem modelos compatíveis',auto])
  const manage=['modelManager','settings','Gerir modelos']
  if(items.length>8)items.unshift(manage)
  else items.push(manage)
  items.push(['modelTests','clock','Desempenho e recursos'])
  if(pc)items.push(['setupOpen','cpu','Modelos e componentes'])
  menu(el,items)
}

function bindModelSettings(){
  const field=$('#pmodel'),auto=$('#autoModel')
  auto.parentElement.hidden=!canChooseAuto()&&!state.prefs.autoModel
  auto.disabled=auto.parentElement.hidden
  auto.checked=!!state.prefs.autoModel
  field.onchange=auto.onchange=()=>{
    field.disabled=!state.models.length||auto.checked
    $('#modelDetail').textContent=auto.checked?(canChooseAuto()?automaticHint:
      'Sem modelos compatíveis. Desativa a escolha automática para escolher um modelo manualmente.'):modelDetail(field.value)
  }
  field.onchange()
}

// Diálogo independente para manter as alterações por guardar nas definições.
const modelTests=(()=>{
  let sheet
  const visible=()=>!!sheet?.open
  const reset=()=>{
    sheet?.close()
    sheet?.remove()
    sheet=null
  }
  const number=(n,d=1)=>n.toLocaleString('pt-PT',{maximumFractionDigits:d})
  const memory=n=>!Number.isFinite(n)?'—':n>=1024?number(n/1024,2)+' GiB':number(n,0)+' MiB'
  const selected=()=>[...sheet.querySelectorAll('input:checked')].map(e=>e.value)
  function progress(e){
    if(!visible()||!sheet.querySelector('#benchCancel:enabled:not([hidden])'))return
    sheet.querySelector('#benchStatus').textContent='A testar '+modelLabel(e.model)+' · '+e.index+' de '+e.total
    for(const input of sheet.querySelectorAll('input'))input.closest('.benchRow').classList.toggle('testing',input.value===e.model)
  }
  async function open(){
    if(visible()||busy||sending||creating||mic)throw Error('Conclui primeiro a tarefa em curso.')
    const panel=sheet=document.createElement('dialog')
    panel.id='modelTests'
    panel.setAttribute('aria-labelledby','benchTitle')
    panel.innerHTML=`
      <div class="dialogTitle"><h2 id="benchTitle">Desempenho e recursos</h2>
        <button id="benchClose" class="icon" aria-label="Fechar">${icon('x')}</button></div>
      <div id="benchDevice">${icon('cpu',19)}<span>A consultar os recursos locais…</span></div>
      <div class="benchBody">
        <p>Compara os modelos com o mesmo pedido de teste, um de cada vez. As tuas conversas ficam de fora.</p>
        <div class="benchHead"><span>Modelo local</span><span>Velocidade</span><span>1.º texto</span><span>Memória</span></div>
        <div id="benchRows"></div>
        <small>O tempo até à primeira resposta inclui o carregamento. ${state.platform==='desktop'?
          'A memória indica o espaço reservado pelo Ollama quando disponível.':'A memória indica o pico do MLX ou o espaço reservado pelo Ollama quando disponível.'}
          Os resultados ficam neste computador e ajudam a escolha automática.</small>
      </div>
      <div id="benchStatus" role="status" aria-live="polite"></div>
      <div class="bar">
        <button id="benchClear" class="secondary">Limpar resultados</button>
        <div class="fill"></div>
        <button id="benchNo" class="secondary" hidden>Voltar</button>
        <button id="benchYes" class="danger" hidden>Limpar tudo</button>
        <button id="benchCancel" class="secondary" hidden>Cancelar teste</button>
        <button id="benchStart" class="primary">Testar seleção</button>
      </div>`
    document.body.append(panel)
    const get=id=>panel.querySelector('#bench'+id)
    const close=get('Close'),start=get('Start'),cancel=get('Cancel'),clear=get('Clear'),status=get('Status')
    let resources={},working=false,confirming=false
    const active=()=>panel===sheet&&visible()&&!!state
    function controls(){
      const count=selected().length
      start.disabled=!count||count>8||working
      start.textContent=count?'Testar seleção ('+count+')':'Testar seleção'
      start.hidden=working||confirming
      clear.hidden=working||confirming||!Object.keys(state.performance||{}).length
      close.disabled=working
      get('No').hidden=get('Yes').hidden=!confirming
      for(const field of panel.querySelectorAll('input'))field.disabled=working||confirming
    }
    function rows(choices,errors={}){
      get('Rows').innerHTML=state.models.map(id=>{
        const result=Object.hasOwn(state.performance||{},id)?state.performance[id]:null
        const failure=Object.hasOwn(errors,id)?errors[id]:''
        const when=result?new Date(result.measuredAt*1000).toLocaleString('pt-PT',{dateStyle:'short',timeStyle:'short'}):''
        const latency=result?.firstMs
        const values=result?[number(result.tps)+' tokens/s',latency>=1000?number(latency/1000,2)+' s':number(latency,0)+' ms',memory(result.memoryMiB)]:['—','—','—']
        return `<label class="benchRow">
          <span class="benchModel"><input type="checkbox" value="${esc(id)}" aria-label="${esc(modelLabel(id))}" ${choices.includes(id)?'checked':''}>
          <span>${esc(modelLabel(id))}<small>${memory(resources.sizes?.[id])} no disco</small></span></span>
          ${values.map((v,i)=>`<span class="benchValue" data-title="${['Velocidade','1.º texto','Memória'][i]}">${esc(v)}</span>`).join('')}
          ${when?`<small class="benchWhen">Último teste · ${esc(when)} · ${number(result.tokens,0)} tokens em ${number(result.durationMs/1000,2)} s</small>`:''}
          ${failure?`<small class="benchWhen red">${esc(failure)}</small>`:''}
        </label>`
      }).join('')||'<p>Sem modelos instalados para testar.</p>'
      controls()
    }
    function review(value){
      confirming=value
      controls()
      status.textContent=confirming?'Limpar os resultados de todos os modelos? Os modelos instalados mantêm-se.':''
      ;(confirming?get('No'):clear).focus()
    }
    async function run(){
      const models=selected()
      if(!models.length||models.length>8||working||confirming)return
      working=true
      controls()
      cancel.hidden=cancel.disabled=false
      cancel.focus()
      status.textContent='A preparar o teste…'
      for(const row of panel.querySelectorAll('.benchWhen.red'))row.remove()
      try{
        const result=await rpc('benchmark',{models})
        if(!active())return
        state.performance=result.performance
        state.loaded=null;state.preparation=null
        displayPreparation()
        rows(models,result.errors)
        status.textContent=result.cancelled?'Teste cancelado.':Object.keys(result.errors).length?
          'Alguns testes falharam. Consulta os detalhes junto de cada modelo.':'Teste concluído.'
      }catch(err){
        status.textContent=err.message
      }finally{
        if(active()){
          working=false
          cancel.hidden=true
          controls()
          start.focus()
        }
      }
    }
    async function interrupt(){
      if(!working||cancel.hidden||cancel.disabled)return
      cancel.disabled=true
      status.textContent='A cancelar o teste…'
      try{await rpc('cancelBenchmark')}
      catch(err){if(!cancel.hidden){status.textContent=err.message;cancel.disabled=false}}
    }
    async function remove(){
      if(working||!confirming)return
      confirming=false
      working=true
      controls()
      try{
        await rpc('clearBenchmarks')
        if(!active())return
        state.performance={}
        rows(selected())
        status.textContent='Resultados apagados.'
      }catch(err){status.textContent=err.message}
      finally{if(active()){working=false;controls();close.focus()}}
    }
    panel.onchange=()=>{
      controls()
      status.textContent=selected().length>8?'Escolhe até oito modelos de cada vez.':''
    }
    panel.oncancel=e=>{
      e.preventDefault()
      if(working)interrupt()
      else if(confirming)review(false)
      else reset()
    }
    panel.onkeydown=e=>e.stopPropagation()
    panel.onclick=e=>e.stopPropagation()
    close.onclick=reset
    start.onclick=e=>{if(e.isTrusted||window.webkit.messageHandlers.test)run()}
    cancel.onclick=interrupt
    clear.onclick=()=>review(true)
    get('No').onclick=()=>review(false)
    get('Yes').onclick=e=>{if(e.isTrusted||window.webkit.messageHandlers.test)remove()}
    const initial=state.models.includes(state.prefs.model)?state.prefs.model:state.models[0]
    rows([initial])
    panel.showModal()
    try{
      resources=await rpc('modelResources')
      if(!active())return
      get('Device').querySelector('span').textContent='RAM '+memory(resources.ramMiB)+
        (Number.isFinite(resources.availableMiB)?' · '+memory(resources.availableMiB)+' disponíveis':'')+
        (Number.isFinite(resources.freeMiB)?' · '+memory(resources.freeMiB)+' livres no disco':'')
      for(const field of panel.querySelectorAll('input')){
        field.closest('.benchModel').querySelector('small').textContent=memory(resources.sizes?.[field.value])+' no disco'
      }
    }catch(err){get('Device').querySelector('span').textContent=err.message}
  }
  return {open,visible,progress,reset}
})()
