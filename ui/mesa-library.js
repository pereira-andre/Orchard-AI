'use strict'

// The service holds the saved designs. Only request the selected draft.
function mesaLibrary({call,ref,current,openDraft,openSheet,ask,btn,sheet}){
  const t=uiText
  const templates=t('Modelos de circuito','Circuit templates')
  const versions=t('Versões anteriores','Previous versions')
  const open=t('Abrir como rascunho','Open as draft')
  const create=t('Guardar como modelo','Save as template')
  const clear=t('Limpar versões','Clear versions')
  const remove=t('Apagar modelo','Delete template')
  const back=btn('library','back',t('Circuitos','Circuits'))
  const buttons=()=>'<div class="ms-transfer">'+btn('templates','book',templates)+(ref().circuit?btn('versions','clock',versions):'')+'</div>'
  let entries=[]
  async function list(history){
    const data=await call(history?'Versions':'Templates',history?ref():{})
    if(!sheet.open)return
    entries=data.items
    const copy=history?
      t('As 12 versões anteriores de cada circuito ficam neste projeto. Abre um rascunho para comparar. Só substituis o desenho atual quando guardares.',
        'This project keeps the last 12 versions of each circuit. Open a draft to compare. Save to replace the current design.'):
      t('Reutiliza um desenho neste projeto. A cópia abre sem permissões, resultados ou agendamentos.',
        'Reuse a design in this project. The copy opens without permissions, results or schedules.')
    const empty=t('Ainda não há desenhos nesta lista.','No saved designs here yet.')
    const rows=entries.map((entry,i)=>{
      const stamp=new Date(entry.created).toLocaleString(uiLocale())
      const del=history?'':'<button data-m="removeTemplate" data-index="'+i+'" title="'+remove+'" aria-label="'+esc(remove+' · '+entry.name)+'">'+icon('trash',16)+'</button>'
      return '<div class="ms-design"><button class="ms-row" data-m="'+(history?'restoreDraft':'useTemplate')+'" data-index="'+i+'">'+
        icon(history?'clock':'circuit',17)+'<span>'+esc(entry.name)+'<small>'+esc(stamp)+' · '+open+'</small></span></button>'+del+'</div>'
    }).join('')
    openSheet(history?versions:templates,'<p>'+copy+'</p>'+(rows||'<p>'+empty+'</p>'),
      back+(history?(rows?btn('clearVersions','trash',clear):''):btn('createTemplate','plus',create,create,'ms-primary')))
  }
  async function act(key,el){
    if(key==='templates'||key==='versions')return list(key==='versions')
    if(key==='clearVersions')return ask(clear,'<p>'+
      t('Apagar todas as versões anteriores deste circuito? O desenho atual, os seus horários e os modelos ficam intactos.',
        'Delete all earlier versions of this circuit? This keeps the current design, its schedule and your templates.')+'</p>',
      clear,()=>call('ClearVersions',{...ref(),confirmed:true}),true)
    if(key==='createTemplate'){
      openSheet(create,'<label>'+t('Nome','Name')+'<input autocomplete="off" id="ms-template-name" maxlength="80"></label><p>'+
        t('Revê os textos, caminhos e instruções. Ficam no modelo até o apagares, mesmo que apagues o circuito.',
          'Review the text, paths and instructions. They stay in the template until you delete it, even if you delete the circuit.')+'</p>',
        btn('templates','back',t('Voltar','Back'))+btn('saveTemplate','',create,create,'ms-primary'))
      const input=sheet.querySelector('#ms-template-name')
      input.value=current().name
      input.select()
      return
    }
    if(key==='saveTemplate'){
      const input=sheet.querySelector('#ms-template-name')
      if(!input.value.trim()){input.focus();return}
      await call('MakeTemplate',{name:input.value,graph:current().graph})
      return list(false)
    }
    const entry=entries[Number(el.dataset.index)]
    if(!entry)return
    const design=entry.id
    if(key==='removeTemplate')return ask(remove,'<p>'+esc(entry.name)+'</p>',remove,async()=>{
      await call('DeleteTemplate',{design})
      if(!sheet.closest('#mesa[open]'))return
      openSheet(templates,'')
      return list(false)
    },true)
    const history=key==='restoreDraft'
    const draft=await call(history?'RestoreDraft':'Template',history?{...ref(),design}:{design})
    if(sheet.open)openDraft(draft,history)
  }
  return {buttons,act}
}
