'use strict'

// Mantém o formulário de definições por baixo sem perder preferências por guardar.
const pcSetup = (()=>{
  const sheet=document.createElement('dialog')
  sheet.id='pcSetup'
  sheet.setAttribute('aria-labelledby','pcTitle')
  document.body.append(sheet)
  let info, working=false, first=false, generation=0
  const get=selector=>sheet.querySelector(selector)
  const size=bytes=>(bytes/1e9).toLocaleString(uiLocale(),{maximumFractionDigits:2})+' GB'
  const memory=bytes=>bytes?(bytes/1073741824).toLocaleString(uiLocale(),{maximumFractionDigits:1})+' GiB':uiText('desconhecida','unknown')
  const label=tag=>tag.startsWith('qwen3.5:')?'Qwen3.5 '+tag.split(':')[1].toUpperCase():tag
  const modes={fast:[uiText('Rapidez','Speed'),'send'],balanced:[uiText('Equilíbrio','Balanced'),'bulb'],quality:[uiText('Qualidade','Quality'),'brain']}
  const option=()=>get('input[name=pcChoice]:checked')
  const extras=()=>[...sheet.querySelectorAll('input[name=pcExtra]:checked')].map(e=>e.value)
  function head(title,picker=false){
    return '<div class="pcHeading"><img alt="" src="mark.svg"><h2 id="pcTitle">'+esc(title)+'</h2>'+
      (first&&picker?'<div class="pcLanguage">'+uiLanguagePicker()+'</div>':'')+'</div>'
  }
  function warning(text){
    get('#pcStatus').textContent=text
  }
  function actions(labelText){
    return '<div class="pcFoot"><button class="secondary" id="pcSkip">'+(first?uiText('Agora não','Not now'):uiText('Fechar','Close'))+
      '</button><div class="fill"></div><button class="primary" data-a="setupReview" id="pcNext">'+labelText+'</button></div>'
  }
  function radio(value,title,description,checked,disabled=false){
    return '<label class="pcOther"><input type="radio" name="pcChoice" value="'+esc(value)+'" '+
      (checked?'checked ':'')+(disabled?'disabled':'')+'><span>'+esc(title)+'<small>'+esc(description)+'</small></span></label>'
  }
  function choices(){
    const {source,hardware:h,options,installed,version,package:pkg}=info
    const active=source==='active'
    const current=installed.includes(state.prefs.model)?state.prefs.model:installed[0]
    const pref=options.find(o=>o.mode==='balanced'&&o.fits)||options.find(o=>o.fits)
    const modelCards=options.map(o=>{
      const [name,symbol]=modes[o.mode]
      const text=o.installed?uiText('Já instalado','Already installed'):size(o.bytes)
      return '<label class="pcCard"><span class="pcLine">'+icon(symbol,17)+name+
        '<input type="radio" name="pcChoice" value="'+esc(o.model)+'" data-mode="'+esc(o.mode)+'" '+
        (!current&&o===pref?'checked ':'')+(!o.fits?'disabled':'')+'></span>'+
        '<strong>'+esc(label(o.model))+'</strong><span class="pcBytes">'+esc(text)+'</span><small>'+esc(o.reason)+'</small></label>'
    }).join('')
    const device=['RAM '+memory(h.ramBytes),h.threads+uiText(' processadores lógicos',' logical processors'),size(h.freeBytes)+uiText(' livres',' free')]
    const status=active?'Ollama '+version+uiText(' ativo neste computador.',' is running on this computer.'):source==='install'?
        uiText('O Orchard vai instalar o Ollama na tua conta (','Orchard will install Ollama for your account (')+size(pkg.bytes)+').':uiText('Ollama instalado. O Orchard pode iniciá-lo por ti.','Ollama is installed. Orchard can start it for you.')
    const canInstallExtras=info.extras.some(e=>e.available&&!e.installed)
    const extrasOnly=canInstallExtras&&!current&&!pref&&(active||info.reserve>h.freeBytes)
    const additional=info.extras.map(e=>{
      const control=e.installed?icon('check',16):!e.available?icon('doc',16):
        '<input type="checkbox" name="pcExtra" value="'+esc(e.id)+'">'
      const action=e.installed?uiText('Instalado','Installed'):e.available?uiText('Opcional','Optional'):'Manual'
      return '<label class="pcOther">'+control+'<span>'+esc(e.title)+' · '+action+
        '<small>'+esc(e.description)+(e.installed?'':' '+esc(e.method))+'</small></span></label>'
    }).join('')
    sheet.innerHTML=head(first?uiText('Preparar o Orchard','Set up Orchard'):uiText('Modelos e componentes','Models and components'),true)+
      '<div class="pcBody"><div class="pcDevice">'+icon('cpu',20)+'<div>'+esc(device.join(' · '))+
      (h.gpu?'<small>'+esc(h.gpu)+(h.vramBytes?' · '+memory(h.vramBytes)+uiText(' de memória gráfica',' of video memory'):'')+'</small>':'')+
      '</div></div><p>'+esc(status)+uiText(' Escolhe o que mais valorizas.</p>',' Choose what matters most to you.</p>')+
      uiText('<div class="pcCards" role="radiogroup" aria-label="Modelos recomendados">','<div class="pcCards" role="radiogroup" aria-label="Recommended models">')+modelCards+'</div>'+
      uiText('<small class="pcNote">Estimativas para este computador. O desempenho depende do modelo e das outras aplicações abertas.</small>','<small class="pcNote">Estimates for this computer. Performance depends on the model and other apps running.</small>')+
      (current?radio(current,uiText('Manter ','Keep ')+label(current),uiText('Continua com o modelo local que já tens.','Continue with your existing local model.'),true):'')+
      (!active?radio('',uiText('Só o Ollama','Ollama only'),uiText('Escolhe um modelo mais tarde.','Choose a model later.'),!pref&&info.reserve<=h.freeBytes,info.reserve>h.freeBytes):'')+
      (info.extras.length?'<details id="pcOptions" '+(extrasOnly?'open':'')+'><summary>'+uiText('Componentes opcionais','Optional components')+'</summary>'+
        (canInstallExtras?radio('-',uiText('Configurar apenas os extras','Set up extras only'),uiText('Manter o Ollama e os modelos como estão.','Keep Ollama and models as they are.'),extrasOnly):'')+additional+'</details>':'')+
      uiText('<button class="secondary" id="pcManager">Gerir modelos e explorar outras famílias</button>','<button class="secondary" id="pcManager">Manage models and explore other families</button>')+
      (state.prefs.pcLaunch?uiText('<button id="pcAuto">Deixar de iniciar o Ollama com o Orchard</button>','<button id="pcAuto">Stop starting Ollama with Orchard</button>'):'')+
      '</div><div class="pcNote" id="pcTotal"></div><div id="pcStatus" role="status"></div>'+actions(uiText('Rever e autorizar','Review and authorize'))
    get('#pcNext').onclick=()=>perform(authorize)
    get('#pcManager').onclick=()=>perform(async()=>{
      if(working)return
      await skip()
      await modelManager.open()
    })
    get('#pcSkip').onclick=()=>perform(skip)
    if(get('#pcAuto'))get('#pcAuto').onclick=()=>perform(async()=>{
      await rpc('setupAuto',{enabled:false})
      state.prefs.pcLaunch=''
      get('#pcAuto').remove()
      warning(uiText('O arranque automático foi desativado a partir da próxima sessão.','Automatic startup will be off from your next session.'))
    })
    sheet.onchange=update
    update()
  }
  function update(){
    const selected=option()
    const o=info.options.find(o=>o.model===selected?.value)
    const chosen=extras().length
    const runtime=selected&&selected.value!=='-'?(info.package.bytes||0):0
    const bytes=runtime+(o&&!o.installed?o.bytes:0)
    const total=bytes?uiText('Transferência estimada de ','Estimated download of ')+size(bytes):uiText('Sem transferência de modelo','No model download')
    get('#pcTotal').textContent=total+(chosen?uiText(' · Extras à parte',' · Extras separate'):'')+uiText(' · Só avança após a tua confirmação.',' · Nothing starts until you confirm.')
    get('#pcNext').disabled=!selected||selected.disabled||(!chosen&&selected.value==='-')
    warning('')
  }
  async function skip(){
    if(working)return
    generation++
    if(first){
      await rpc('setupSkip')
      state.prefs.pcWelcome=true
    }
    sheet.close()
    if(!modal.open)box.focus()
  }
  async function open(welcome=false){
    if(working||busy||sending||creating||mic)throw Error(uiText('Conclui primeiro a tarefa em curso.','Finish the current task first.'))
    first=welcome
    info=null
    const id=++generation
    hidePopup()
    sheet.onchange=null
    sheet.innerHTML=head(uiText('A verificar este computador…','Checking this computer…'))+uiText('<p>Consulta local, sem transferências.</p>','<p>Local check only. No downloads.</p>')
    if(!sheet.open)sheet.showModal()
    try{
      const data=await rpc('setupInfo')
      if(generation!==id||!state||!sheet.open)return
      info=data
      choices()
    }catch(e){
      if(generation!==id||!sheet.open)return
      sheet.innerHTML=head(uiText('Configuração indisponível','Setup unavailable'),true)+'<p>'+esc(e.message)+'</p>'+actions(uiText('Voltar a verificar','Check again'))
      get('#pcNext').onclick=()=>perform(()=>open(first))
      get('#pcSkip').onclick=()=>perform(skip)
    }
  }
  function progress(row){
    if(!working||!get('#pcMeter'))return
    const meter=get('#pcMeter')
    get('#pcStep').textContent=row.text
    if(row.total>0){
      const fraction=Math.min(1,row.completed/row.total)
      meter.value=fraction
      get('#pcAmount').textContent=Math.floor(100*fraction)+'% · '+size(row.completed)+uiText(' de ',' of ')+size(row.total)
    }else{
      meter.removeAttribute('value')
      get('#pcAmount').textContent=''
    }
  }
  async function authorize(){
    if(working||!option()||option().disabled)return
    working=true
    const model=option().value, ids=extras()
    get('#pcNext').disabled=true
    get('#pcSkip').disabled=true
    const language=get('#uiLanguage')
    if(language)language.disabled=true
    let reviewing=true
    try{
      const {setupReview}=await rpc('setupPlan',{model,extras:ids})
      const controls=[...sheet.childNodes], scroll=get('.pcBody').scrollTop
      const applying=rpc('setupApply',{token:setupReview.token})
      reviewing=false
      sheet.onchange=null
      sheet.innerHTML=head(uiText('Preparar o Orchard','Set up Orchard'))+
        uiText('<div class="pcWork"><div id="pcStep" role="status">A aguardar autorização…</div>','<div class="pcWork"><div id="pcStep" role="status">Waiting for approval…</div>')+
        '<progress max="1" id="pcMeter"></progress><small id="pcAmount"></small>'+
        uiText('<div class="pcNote">Se cancelares, os componentes que já foram instalados ficam disponíveis. Uma instalação do sistema em curso pode ter de terminar.</div>','<div class="pcNote">If you cancel, installed components remain available. Your system may need to finish an installation already in progress.</div>')+
        uiText('<div class="bar"><button class="secondary" id="pcCancel">Cancelar</button></div></div>','<div class="bar"><button class="secondary" id="pcCancel">Cancel</button></div></div>')
      get('#pcCancel').onclick=()=>perform(async()=>{
        get('#pcCancel').disabled=true
        get('#pcCancel').textContent=uiText('A cancelar…','Canceling…')
        await rpc('setupCancel')
      })
      const response=await applying
      if(response.declined){
        sheet.replaceChildren(...controls)
        sheet.onchange=update
        get('#pcSkip').disabled=false
        get('.pcBody').scrollTop=scroll
        update()
        warning(uiText('Autorização recusada. Não foi feita nenhuma alteração.','Permission declined. No changes were made.'))
        return
      }
      state=response.state
      refreshDesktopModels()
      if(response.problem)throw Error(response.problem)
      first=false
      const result=model&&model!=='-'?uiText('O modelo ativo é ','The active model is ')+label(state.prefs.model)+'.':uiText('Podes rever a configuração em Definições → Modelos.','You can review your setup in Settings → Models.')
      sheet.innerHTML=head(uiText('Tudo pronto','All set'))+'<p>'+esc(result)+uiText('</p><div class="bar"><button class="primary" id="pcDone">Continuar</button></div>','</p><div class="bar"><button class="primary" id="pcDone">Continue</button></div>')
      get('#pcDone').onclick=()=>perform(skip)
      get('#pcDone').focus()
    }catch(e){
      if(reviewing){
        warning(e.message)
        get('#pcSkip').disabled=get('#pcNext').disabled=false
      }else{
        sheet.innerHTML=head(uiText('Configuração por concluir','Setup incomplete'),true)+'<p>'+esc(e.message)+'</p>'+actions(uiText('Voltar a verificar','Check again'))
        get('#pcSkip').onclick=()=>perform(skip)
        get('#pcNext').onclick=()=>perform(()=>open(first))
      }
    }finally{working=false;if(language)language.disabled=false}
  }
  sheet.addEventListener('change',async e=>{
    if(e.target.id!=='uiLanguage'||!first||working)return
    e.stopImmediatePropagation()
    const picker=e.target
    picker.disabled=true
    try { await changeUILanguage(picker.value) }
    catch(error) {
      picker.value=uiChoice
      picker.disabled=false
      warning(error.message)
    }
  },true)
  sheet.oncancel=e=>{e.preventDefault();if(!working)perform(skip)}
  sheet.addEventListener('keydown',e=>e.stopPropagation())
  sheet.addEventListener('click',e=>e.stopPropagation())
  return {open,progress}
})()
