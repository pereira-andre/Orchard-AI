'use strict'

// Mantém o formulário de definições por baixo sem perder preferências por guardar.
const pcSetup = (()=>{
  const sheet=document.createElement('dialog')
  sheet.id='pcSetup'
  sheet.setAttribute('aria-labelledby','pcTitle')
  document.body.append(sheet)
  let info, working=false, first=false, generation=0
  const get=selector=>sheet.querySelector(selector)
  const size=bytes=>(bytes/1e9).toLocaleString('pt-PT',{maximumFractionDigits:2})+' GB'
  const memory=bytes=>bytes?(bytes/1073741824).toLocaleString('pt-PT',{maximumFractionDigits:1})+' GiB':'desconhecida'
  const label=tag=>tag.startsWith('qwen3.5:')?'Qwen3.5 '+tag.split(':')[1].toUpperCase():tag
  const modes={fast:['Rapidez','send'],balanced:['Equilíbrio','bulb'],quality:['Qualidade','brain']}
  const option=()=>get('input[name=pcChoice]:checked')
  const extras=()=>[...sheet.querySelectorAll('input[name=pcExtra]:checked')].map(e=>e.value)
  function head(title){
    return '<div class="pcHeading"><img alt="" src="mark.svg"><h2 id="pcTitle">'+esc(title)+'</h2></div>'
  }
  function warning(text){
    get('#pcStatus').textContent=text
  }
  function actions(labelText){
    return '<div class="pcFoot"><button class="secondary" id="pcSkip">'+(first?'Agora não':'Fechar')+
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
      const text=o.installed?'Já instalado':size(o.bytes)
      return '<label class="pcCard"><span class="pcLine">'+icon(symbol,17)+name+
        '<input type="radio" name="pcChoice" value="'+esc(o.model)+'" data-mode="'+esc(o.mode)+'" '+
        (!current&&o===pref?'checked ':'')+(!o.fits?'disabled':'')+'></span>'+
        '<strong>'+esc(label(o.model))+'</strong><span class="pcBytes">'+esc(text)+'</span><small>'+esc(o.reason)+'</small></label>'
    }).join('')
    const device=['RAM '+memory(h.ramBytes),h.threads+' processadores lógicos',size(h.freeBytes)+' livres']
    const status=active?'Ollama '+version+' ativo neste computador.':source==='install'?
        'O Orchard vai instalar o Ollama na tua conta ('+size(pkg.bytes)+').':'Ollama instalado. O Orchard pode iniciá-lo por ti.'
    const canInstallExtras=info.extras.some(e=>e.available&&!e.installed)
    const extrasOnly=canInstallExtras&&!current&&!pref&&(active||info.reserve>h.freeBytes)
    const additional=info.extras.map(e=>{
      const control=e.installed?icon('check',16):!e.available?icon('doc',16):
        '<input type="checkbox" name="pcExtra" value="'+esc(e.id)+'">'
      const action=e.installed?'Instalado':e.available?'Opcional':'Manual'
      return '<label class="pcOther">'+control+'<span>'+esc(e.title)+' · '+action+
        '<small>'+esc(e.description)+(e.installed?'':' '+esc(e.method))+'</small></span></label>'
    }).join('')
    sheet.innerHTML=head(first?'Preparar o Orchard':'Modelos e componentes')+
      '<div class="pcBody"><div class="pcDevice">'+icon('cpu',20)+'<div>'+esc(device.join(' · '))+
      (h.gpu?'<small>'+esc(h.gpu)+(h.vramBytes?' · '+memory(h.vramBytes)+' de memória gráfica':'')+'</small>':'')+
      '</div></div><p>'+esc(status)+' Escolhe o que mais valorizas.</p>'+
      '<div class="pcCards" role="radiogroup" aria-label="Modelos recomendados">'+modelCards+'</div>'+
      '<small class="pcNote">Estimativas para este computador. O desempenho depende do modelo e das outras aplicações abertas.</small>'+
      (current?radio(current,'Manter '+label(current),'Continua com o modelo local que já tens.',true):'')+
      (!active?radio('','Só o Ollama','Escolhe um modelo mais tarde.',!pref&&info.reserve<=h.freeBytes,info.reserve>h.freeBytes):'')+
      (info.extras.length?'<details id="pcOptions" '+(extrasOnly?'open':'')+'><summary>Componentes opcionais</summary>'+
        (canInstallExtras?radio('-','Configurar apenas os extras','Manter o Ollama e os modelos como estão.',extrasOnly):'')+additional+'</details>':'')+
      '<button class="secondary" id="pcManager">Gerir modelos e explorar outras famílias</button>'+
      (state.prefs.pcLaunch?'<button id="pcAuto">Deixar de iniciar o Ollama com o Orchard</button>':'')+
      '</div><div class="pcNote" id="pcTotal"></div><div id="pcStatus" role="status"></div>'+actions('Rever e autorizar')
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
      warning('O arranque automático foi desativado a partir da próxima sessão.')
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
    const total=bytes?'Transferência estimada de '+size(bytes):'Sem transferência de modelo'
    get('#pcTotal').textContent=total+(chosen?' · Extras à parte':'')+' · Só avança após a tua confirmação.'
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
    if(working||busy||sending||creating||mic)throw Error('Conclui primeiro a tarefa em curso.')
    first=welcome
    info=null
    const id=++generation
    hidePopup()
    sheet.onchange=null
    sheet.innerHTML=head('A verificar este computador…')+'<p>Consulta local, sem transferências.</p>'
    if(!sheet.open)sheet.showModal()
    try{
      const data=await rpc('setupInfo')
      if(generation!==id||!state||!sheet.open)return
      info=data
      choices()
    }catch(e){
      if(generation!==id||!sheet.open)return
      sheet.innerHTML=head('Configuração indisponível')+'<p>'+esc(e.message)+'</p>'+actions('Voltar a verificar')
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
      get('#pcAmount').textContent=Math.floor(100*fraction)+'% · '+size(row.completed)+' de '+size(row.total)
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
    let reviewing=true
    try{
      const {setupReview}=await rpc('setupPlan',{model,extras:ids})
      const controls=[...sheet.childNodes], scroll=get('.pcBody').scrollTop
      const applying=rpc('setupApply',{token:setupReview.token})
      reviewing=false
      sheet.onchange=null
      sheet.innerHTML=head('Preparar o Orchard')+
        '<div class="pcWork"><div id="pcStep" role="status">A aguardar autorização…</div>'+
        '<progress max="1" id="pcMeter"></progress><small id="pcAmount"></small>'+
        '<div class="pcNote">Se cancelares, os componentes que já foram instalados ficam disponíveis. Uma instalação do sistema em curso pode ter de terminar.</div>'+
        '<div class="bar"><button class="secondary" id="pcCancel">Cancelar</button></div></div>'
      get('#pcCancel').onclick=()=>perform(async()=>{
        get('#pcCancel').disabled=true
        get('#pcCancel').textContent='A cancelar…'
        await rpc('setupCancel')
      })
      const response=await applying
      if(response.declined){
        sheet.replaceChildren(...controls)
        sheet.onchange=update
        get('#pcSkip').disabled=false
        get('.pcBody').scrollTop=scroll
        update()
        warning('Autorização recusada. Não foi feita nenhuma alteração.')
        return
      }
      state=response.state
      refreshDesktopModels()
      if(response.problem)throw Error(response.problem)
      first=false
      const result=model&&model!=='-'?'O modelo ativo é '+label(state.prefs.model)+'.':'Podes rever a configuração em Definições → Modelos.'
      sheet.innerHTML=head('Tudo pronto')+'<p>'+esc(result)+'</p><div class="bar"><button class="primary" id="pcDone">Continuar</button></div>'
      get('#pcDone').onclick=()=>perform(skip)
      get('#pcDone').focus()
    }catch(e){
      if(reviewing){
        warning(e.message)
        get('#pcSkip').disabled=get('#pcNext').disabled=false
      }else{
        sheet.innerHTML=head('Configuração por concluir')+'<p>'+esc(e.message)+'</p>'+actions('Voltar a verificar')
        get('#pcSkip').onclick=()=>perform(skip)
        get('#pcNext').onclick=()=>perform(()=>open(first))
      }
    }finally{working=false}
  }
  sheet.oncancel=e=>{e.preventDefault();if(!working)perform(skip)}
  sheet.addEventListener('keydown',e=>e.stopPropagation())
  sheet.addEventListener('click',e=>e.stopPropagation())
  return {open,progress}
})()
