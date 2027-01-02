  // Só os seletores nativos são substituídos. O serviço lê e valida o JSON real.
  const real=window.rpc
  let file=null
  window.rpc=async(op,data)=>{
    if(op==='saveCircuit'){file={text:data.text};return true}
    if(op==='pickCircuit')return file
    return real(op,data)
  }
  const m=key=>click('#mesa [data-m="'+key+'"]')
  const sel=s=>document.querySelector('#mesa '+s)
  const ready=()=>wait(()=>sel('#ms-title')&&!sel('#ms-title').disabled)
  const accept=async()=>{await wait(()=>sel('#ms-sheet[open] [data-m=accept]'));await ready();m('accept');await ready()}
  const requireUI=(result,why)=>{if(!result)throw Error(why)}
  try{
    a('mesa');await ready()
    m('examples');click('[data-example="1"]')
    m('save');await ready()
    const original=sel('#ms-title').value
    m('library');await shot('mesa-json')
    m('export')
    requireUI(sel('#ms-sheet').textContent.includes('texto simples'),'Falta aviso de privacidade')
    await accept()
    const payload=JSON.parse(file.text)
    requireUI(payload.name===original&&payload.format==='orchard-mesa'&&!('minutes' in payload),'Exportação incorreta')
    set('#ms-title','Rascunho')
    m('library');m('import');await accept()
    requireUI(sel('#ms-sheet').textContent.includes('Rascunho'),'Perda de trabalho por guardar')
    m('dismiss')
    requireUI(sel('#ms-title').value==='Rascunho','Mudou ao cancelar')
    m('library');m('import');await accept();await accept()
    requireUI(sel('#ms-title').value===original&&!sel('#ms-edited').hidden,'Falta cópia por guardar')
    requireUI(!sel('[data-m=schedule]').classList.contains('ms-on'),'Horário ativo')
    m('save');await ready()
    m('library')
    requireUI(document.querySelectorAll('#ms-sheet [data-item]').length===2,'Substituiu o original')
    const unavailable={nodes:[
      {id:'f',name:'Documento',type:'file',config:{path:'Missing.txt'}},
      {id:'s',name:'Revisão',type:'supervisor',config:{model:'missing',role:'Apenas texto válido'}},
      {id:'h',name:'Decisão',type:'approval',config:{question:'Posso continuar?'}},
      {id:'o',name:'Fim',type:'output'}
    ],edges:[{from:'f',to:'s',port:'out'},{from:'s',to:'h',port:'out'},{from:'h',to:'o',port:'out'}]}
    file={text:JSON.stringify({...payload,version:2,graph:unavailable})}
    m('import');await ready()
    requireUI(sel('#ms-sheet .ms-error')?.querySelectorAll('li').length>=2,'Faltam avisos de ficheiro e modelo na importação')
    requireUI(sel('#ms-sheet').innerText.includes('Posso continuar?')&&sel('#ms-sheet').innerText.includes('Apenas texto válido'),'Falta a revisão dos blocos de autorização')
    await accept()
    requireUI(['file','supervisor'].every(type=>sel('[data-type="'+type+'"]').dataset.state==='error'),'Bloco importado sem sinalização')
    requireUI(!sel('#ms-edited').hidden&&(await rpc('mesaList',{pid})).items.length===2,'A importação gravou o desenho')
    m('library');click('#ms-sheet [data-item="0"]');await accept()
    m('library')
    m('duplicate');await ready()
    requireUI(!sel('#ms-edited').hidden&&sel('#ms-title').value.startsWith('Cópia de '),'Duplicação sem rascunho')
    m('back')
    requireUI(sel('#ms-sheet[open] [data-m=accept]'),'A cópia desapareceu sem aviso')
    m('dismiss');m('library')
    file={text:JSON.stringify({...payload,minutes:60})}
    m('import');await ready()
    requireUI(sel('#ms-notice').textContent.includes('JSON'),'Aceitou um horário externo')
    m('back')
  }finally{window.rpc=real}
