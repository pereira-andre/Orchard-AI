  // The built-in catalog advertises only the capabilities supported by Orchard.
  const check=(ok,message)=>{if(!ok)throw Error(message)}
  a('model');click('#popup [data-a=modelManager]')
  await wait(()=>$('#modelManager[aria-busy=false]')&&$('#mgrSearch')&&$('.mgrRow'))
  const row=()=>$$('.mgrRow').find(el=>el.querySelector('strong')?.textContent===modelLabel('4'))
  for(const label of ['Vision','Tools','Reasoning','Visão','Ferramentas','Raciocínio','raciocinio']){
    set('#mgrSearch',label)
    check(row(),'Could not find Qwen 4B by '+label)
    if(label==='Vision')check(!$$('.mgrRow').some(el=>/Heretic|Abliterated/.test(el.querySelector('strong')?.textContent)),'Vision on a text variant')
  }
  set('#mgrSearch','Vision')
  const details=row().querySelector('small').innerText
  check(['Vision','Tools','Reasoning'].every(label=>details.includes(label)),'Missing features in model details')
  check(!details.includes('Visão'),'Mismatched language')
  await shot('en-model-features')
