'use strict'

const automaticHint=uiText("O Orchard escolhe entre os modelos Qwen3.5 originais instalados, conforme a tarefa e os recursos disponíveis.","Orchard chooses among installed original Qwen3.5 models based on the task and available resources.")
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
  if(canChooseAuto()||auto)items.unshift(['chooseAuto','wand',uiText("Automático","Automatic"),'',canChooseAuto()?
    uiText("Adapta o Qwen3.5 original a cada pedido","Choose the original Qwen3.5 model for each request"):uiText("Sem modelos compatíveis","No compatible models"),auto])
  const manage=['modelManager','settings',uiText("Gerir modelos","Manage models")]
  if(items.length>8)items.unshift(manage)
  else items.push(manage)
  items.push(['modelTests','clock',uiText("Desempenho e recursos","Performance and resources")])
  if(pc)items.push(['setupOpen','cpu',uiText("Modelos e componentes","Models and components")])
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
      uiText("Sem modelos compatíveis. Desativa a escolha automática para escolher um modelo manualmente.","No compatible models. Turn off automatic selection to choose a model manually.")):modelDetail(field.value)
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
  const number=(n,d=1)=>n.toLocaleString(uiLocale(),{maximumFractionDigits:d})
  const memory=n=>!Number.isFinite(n)?'—':n>=1024?number(n/1024,2)+' GiB':number(n,0)+' MiB'
  const selected=()=>[...sheet.querySelectorAll('input:checked')].map(e=>e.value)
  function progress(e){
    if(!visible()||!sheet.querySelector('#benchCancel:enabled:not([hidden])'))return
    sheet.querySelector('#benchStatus').textContent=uiText("A testar ","Testing ")+modelLabel(e.model)+' · '+e.index+uiText(" de "," of ")+e.total
    for(const input of sheet.querySelectorAll('input'))input.closest('.benchRow').classList.toggle('testing',input.value===e.model)
  }
  async function open(){
    if(visible()||busy||sending||creating||mic)throw Error(uiText("Conclui primeiro a tarefa em curso.","Finish the current task first."))
    const panel=sheet=document.createElement('dialog')
    panel.id='modelTests'
    panel.setAttribute('aria-labelledby','benchTitle')
    panel.innerHTML=`
      <div class="dialogTitle"><h2 id="benchTitle">${uiText("Desempenho e recursos","Performance and resources")}</h2>
        <button id="benchClose" class="icon" aria-label="${uiText("Fechar","Close")}">${icon('x')}</button></div>
      <div id="benchDevice">${icon('cpu',19)}<span>${uiText("A consultar os recursos locais…","Checking local resources…")}</span></div>
      <div class="benchBody">
        <p>${uiText("Compara os modelos com o mesmo pedido de teste, um de cada vez. As tuas conversas ficam de fora.","Compare models one at a time with the same test prompt. Your chats stay private.")}</p>
        <div class="benchHead"><span>${uiText("Modelo local","Local model")}</span><span>${uiText("Velocidade","Speed")}</span><span>${uiText("1.º texto","First text")}</span><span>${uiText("Memória","Memory")}</span></div>
        <div id="benchRows"></div>
        <small>${uiText("O tempo até à primeira resposta inclui o carregamento.","Time to first response includes loading.")} ${state.platform==='desktop'?
          uiText("A memória indica o espaço reservado pelo Ollama quando disponível.","Memory shows the space reserved by Ollama when available."):uiText("A memória indica o pico do MLX ou o espaço reservado pelo Ollama quando disponível.","Memory shows peak MLX usage or the space reserved by Ollama when available.")}
          ${uiText("Os resultados ficam neste computador e ajudam a escolha automática.","Results stay on this computer and help choose a model automatically.")}</small>
      </div>
      <div id="benchStatus" role="status" aria-live="polite"></div>
      <div class="bar">
        <button id="benchClear" class="secondary">${uiText("Limpar resultados","Clear results")}</button>
        <div class="fill"></div>
        <button id="benchNo" class="secondary" hidden>${uiText("Voltar","Back")}</button>
        <button id="benchYes" class="danger" hidden>${uiText("Limpar tudo","Clear all")}</button>
        <button id="benchCancel" class="secondary" hidden>${uiText("Cancelar teste","Cancel test")}</button>
        <button id="benchStart" class="primary">${uiText("Testar seleção","Test selection")}</button>
      </div>`
    document.body.append(panel)
    const get=id=>panel.querySelector('#bench'+id)
    const close=get('Close'),start=get('Start'),cancel=get('Cancel'),clear=get('Clear'),status=get('Status')
    let resources={},working=false,confirming=false
    const active=()=>panel===sheet&&visible()&&!!state
    function controls(){
      const count=selected().length
      start.disabled=!count||count>8||working
      start.textContent=count?uiText("Testar seleção (","Test selection (")+count+')':uiText("Testar seleção","Test selection")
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
        const when=result?new Date(result.measuredAt*1000).toLocaleString(uiLocale(),{dateStyle:'short',timeStyle:'short'}):''
        const latency=result?.firstMs
        const values=result?[number(result.tps)+' tokens/s',latency>=1000?number(latency/1000,2)+' s':number(latency,0)+' ms',memory(result.memoryMiB)]:['—','—','—']
        return `<label class="benchRow">
          <span class="benchModel"><input type="checkbox" value="${esc(id)}" aria-label="${esc(modelLabel(id))}" ${choices.includes(id)?'checked':''}>
          <span>${esc(modelLabel(id))}<small>${memory(resources.sizes?.[id])} ${uiText("no disco","on disk")}</small></span></span>
          ${values.map((v,i)=>`<span class="benchValue" data-title="${[uiText("Velocidade","Speed"),uiText("1.º texto","First text"),uiText("Memória","Memory")][i]}">${esc(v)}</span>`).join('')}
          ${when?`<small class="benchWhen">${uiText("Último teste ·","Last test ·")} ${esc(when)} · ${number(result.tokens,0)} ${uiText("tokens em","tokens in")} ${number(result.durationMs/1000,2)} s</small>`:''}
          ${failure?`<small class="benchWhen red">${esc(failure)}</small>`:''}
        </label>`
      }).join('')||uiText("<p>Sem modelos instalados para testar.</p>","<p>No installed models to test.</p>")
      controls()
    }
    function review(value){
      confirming=value
      controls()
      status.textContent=confirming?uiText("Limpar os resultados de todos os modelos? Os modelos instalados mantêm-se.","Clear results for all models? Installed models will stay in place."):''
      ;(confirming?get('No'):clear).focus()
    }
    async function run(){
      const models=selected()
      if(!models.length||models.length>8||working||confirming)return
      working=true
      controls()
      cancel.hidden=cancel.disabled=false
      cancel.focus()
      status.textContent=uiText("A preparar o teste…","Preparing the test…")
      for(const row of panel.querySelectorAll('.benchWhen.red'))row.remove()
      try{
        const result=await rpc('benchmark',{models})
        if(!active())return
        state.performance=result.performance
        state.loaded=null;state.preparation=null
        displayPreparation()
        rows(models,result.errors)
        status.textContent=result.cancelled?uiText("Teste cancelado.","Test canceled."):Object.keys(result.errors).length?
          uiText("Alguns testes falharam. Consulta os detalhes junto de cada modelo.","Some tests failed. See the details next to each model."):uiText("Teste concluído.","Test complete.")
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
      status.textContent=uiText("A cancelar o teste…","Canceling the test…")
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
        status.textContent=uiText("Resultados apagados.","Results cleared.")
      }catch(err){status.textContent=err.message}
      finally{if(active()){working=false;controls();close.focus()}}
    }
    panel.onchange=()=>{
      controls()
      status.textContent=selected().length>8?uiText("Escolhe até oito modelos de cada vez.","Choose up to eight models at a time."):''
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
        (Number.isFinite(resources.availableMiB)?' · '+memory(resources.availableMiB)+uiText(" disponíveis"," available"):'')+
        (Number.isFinite(resources.freeMiB)?' · '+memory(resources.freeMiB)+uiText(" livres no disco"," free on disk"):'')
      for(const field of panel.querySelectorAll('input')){
        field.closest('.benchModel').querySelector('small').textContent=memory(resources.sizes?.[field.value])+uiText(" no disco"," on disk")
      }
    }catch(err){get('Device').querySelector('span').textContent=err.message}
  }
  return {open,visible,progress,reset}
})()
