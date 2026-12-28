'use strict'
// Página independente sem a ponte de dados nem as ferramentas do Orchard.
;(()=>{
  const input=document.querySelector('#quickText'), choice=document.querySelector('#quickChoice')
  const go=document.querySelector('#quickCompose')
  if(uiEnglish()){
    for(const el of document.querySelectorAll('[data-en]'))el.textContent=el.dataset.en
    input.setAttribute('aria-label','Text for Orchard')
    input.placeholder='Ask a question or paste selected text from another app…'
    choice.setAttribute('aria-label','Action')
  }
  const send=data=>window.orchardQuick?window.orchardQuick.post(data):window.webkit.messageHandlers.orchardQuick.postMessage(data)
  const prompt={
    plain:'',explain:uiText('Explica este texto em português de Portugal.','Explain this text in English.'),
    fix:uiText('Corrige a escrita e conserva o sentido do texto.','Proofread this text while preserving its meaning.'),
    translate:uiText('Traduz este texto para português de Portugal.','Translate this text into European Portuguese.'),
    english:uiText('Traduz este texto para inglês.','Translate this text into English.'),digest:uiText('Resume este texto em português de Portugal.','Summarize this text in English.')
  }
  document.documentElement.dataset.theme=matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'
  input.oninput=()=>{go.disabled=!input.value.trim()}
  window.fillQuick=value=>{
    input.value=String(value||'').slice(0,11500)
    if(input.value)choice.value='explain'
    input.oninput()
    input.focus()
  }
  go.onclick=()=>{
    const hint=prompt[choice.value]
    if(input.value.trim())send({action:'compose',text:(hint?hint+'\n\n':'')+input.value.trim()})
  }
  const cancel=()=>send({action:'cancel'})
  document.querySelector('#quickCancel').onclick=cancel
  window.onkeydown=e=>{
    if(e.key==='Escape')cancel()
    if((e.metaKey||e.ctrlKey)&&e.key==='Enter'&&!e.isComposing){e.preventDefault();go.click()}
  }
  send({action:'ready'})
})()
