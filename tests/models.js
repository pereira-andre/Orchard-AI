  const check=(ok,message)=>{if(!ok)throw Error(message)}
  const ids=window.expectedModels||[...state.models]
  check(ids.includes('4')&&ids.length===new Set(ids).size,'Expected a unique inventory with a 4B model')
  const checkInstalled=values=>check(values.length===ids.length&&ids.every(id=>values.includes(id)),'Modelos inesperados '+values.join(', '))
  checkInstalled(state.models)
  const verifyChoice=async id=>{
    await wait(()=>!modal.open&&state.prefs.model===id&&$('#model').textContent===state.catalog[id].label)
    const saved=await rpc('init')
    check(saved.prefs.model===id,'Modelo não guardado '+id)
    check(!saved.loaded&&!busy&&!turns.length,'Selecionar um modelo iniciou uma conversa ou carregou o modelo')
  }
  for(const id of ids){
    a('model')
    const buttons=$$('#popup [data-a=chooseModel]')
    checkInstalled(buttons.map(b=>b.dataset.id))
    for(const button of buttons){
      const {label,detail}=state.catalog[button.dataset.id]
      check(button.querySelector('span').textContent===label+detail,'Falta o nome ou a descrição de '+label)
    }
    check(popup.scrollWidth<=popup.clientWidth&&popup.getBoundingClientRect().right<=innerWidth,'O menu excede a largura da janela')
    if(state.prefs.model==='9-abliterated')await shot('models')
    click('[data-a=chooseModel][data-id="'+id+'"]')
    await verifyChoice(id)
  }
  for(const id of ids){
    a('settings')
    check($('#pmodel').value===state.prefs.model,'Modelo errado nas definições')
    checkInstalled($$('#pmodel option').map(o=>o.value))
    set('#pmodel',id)
    $('#pmodel').dispatchEvent(new Event('change'))
    const {label,detail}=state.catalog[id]
    check($('#pmodel').selectedOptions[0].textContent===label&&$('#modelDetail').textContent===detail,'Definições incompletas para '+id)
    a('submit')
    await verifyChoice(id)
    const sample=document.createElement('div')
    sample.innerHTML=turnHTML({id:'sample',role:'assistant',text:'Olá',meta:{model:Number(id)||id,tps:10}},0)
    check(sample.querySelector('.metrics').textContent===label+' · 10 tokens/s','Modelo errado no histórico '+id)
  }
