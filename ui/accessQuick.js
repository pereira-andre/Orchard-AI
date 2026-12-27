'use strict'
// Página independente sem a ponte de dados nem as ferramentas do Orchard.
;(()=>{
  const input=document.querySelector('#quickText'), choice=document.querySelector('#quickChoice')
  const go=document.querySelector('#quickCompose')
  const send=data=>window.orchardQuick?window.orchardQuick.post(data):window.webkit.messageHandlers.orchardQuick.postMessage(data)
  const prompt={
    plain:'',explain:'Explica este texto em português de Portugal.',
    fix:'Corrige a escrita e conserva o sentido do texto.',
    translate:'Traduz este texto para português de Portugal.',
    english:'Traduz este texto para inglês.',digest:'Resume este texto em português de Portugal.'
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
