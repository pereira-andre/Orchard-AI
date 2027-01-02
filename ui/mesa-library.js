'use strict'

// Templates stay in the current project. Only load a full design when selected.
function mesaLibrary({call,ref,current,openDraft,openSheet,ask,btn,sheet,types,examples,sample,describe,member,insert}){
  const t=uiText
  const templates=t('Modelos de circuito','Circuit templates')
  const versions=t('Versões anteriores','Previous versions')
  const open=t('Abrir como rascunho','Open as draft')
  const create=t('Guardar como modelo','Save as template')
  const clear=t('Limpar versões','Clear versions')
  const remove=t('Apagar modelo','Delete template')
  const rename=t('Mudar o nome','Rename')
  const duplicate=t('Duplicar','Duplicate')
  const embed=t('Inserir subcircuito','Insert subcircuit')
  const local=t('Neste projeto','This project')
  const builtIn=t('Exemplos','Examples')
  const back=btn('library','back',t('Circuitos','Circuits'))
  const buttons=()=>'<div class="ms-transfer">'+btn('templates','book',templates)+(ref().circuit?btn('versions','clock',versions):'')+'</div>'
  const q=selector=>sheet.querySelector(selector)
  const normalize=value=>value.normalize('NFD').replace(/[\u0300-\u036f]/g,'').trim().toLowerCase()
  const count=n=>n+t(n===1?' bloco':' blocos',n===1?' block':' blocks')
  let entries=[],draft=null,selected=null,block=null,edit=null,generation=0
  const groups=[
    ['ai',t('Com IA','With AI'),['agent','supervisor']],
    ['source',t('Ficheiros e sites','Files and websites'),['file','site','image','project']],
    ['data',t('Dados do projeto','Project data'),['memory','compare','database','library']],
    ['delivery',t('Entregas e avisos','Reports and alerts'),['document','notify']],
    ['branch',t('Com decisões','With decisions'),['condition','approval','supervisor']],
    ['nested',t('Com subcircuitos','With subcircuits'),['subcircuit']]
  ]
  const guides=[
    t('Troca os apontamentos por notas tuas. Confere os responsáveis e os prazos no resultado.','Replace the notes with your own. Check each owner and deadline in the result.'),
    t('Experimenta o pedido original e depois escreve «Não é urgente». Segue o ramo assinalado em cada caso.','Try the original request, then change it to “Not urgent”. Follow the highlighted branch each time.'),
    t('Substitui a página de exemplo por uma página HTTPS pública. Confirma o endereço antes de executar.','Replace the example URL with a public HTTPS page. Check its address before running.'),
    t('Adiciona uma linha repetida à lista. Compara a entrada com o texto ordenado no fim.','Add a duplicate line. Compare the input with the sorted list at the end.'),
    t('Altera a pessoa e o prazo. Compara as duas respostas no bloco Juntar.','Change the person and deadline. Compare the two answers at the Merge block.'),
    t('Altera um destino no JSON e executa. Abre o PDF na Caixa do projeto.','Change a destination in the JSON and run it. Open the PDF in the project inbox.'),
    t('Executa uma vez, muda o estado e repete. Consulta o aviso na Caixa do projeto.','Run once, change the status and run again. Check the alert in the project inbox.'),
    t('Escreve uma tarefa por linha. O subcircuito recebe a lista e formata cada tarefa.','Enter one task per line. The subcircuit receives the list and formats each task.'),
    t('Ativa um documento na biblioteca do projeto e escreve uma pergunta sobre ele. Confere as passagens encontradas.','Enable a document in the project library. Ask a question about it and check the matching passages.')
  ]

  // A compact layout by dependency depth also works for overlapping or off-screen blocks.
  function diagram(graph){
    const levels=new Map(),columns=[],positions=new Map()
    function rank(id){
      if(!levels.has(id)){
        const before=graph.edges.filter(e=>e.to===id).map(e=>rank(e.from))
        levels.set(id,1+Math.max(-1,...before))
      }
      return levels.get(id)
    }
    for(const n of graph.nodes)(columns[rank(n.id)]??=[]).push(n)
    const rows=Math.max(1,...columns.map(column=>column.length))
    const dx=Math.min(145,Math.max(98,Math.floor(455/columns.length))), dy=62
    const width=columns.length*dx+8,height=dy*rows+12
    columns.forEach((column,x)=>column.forEach((n,y)=>{
      positions.set(n.id,{x:4+(x+.5)*dx,y:6+(y+(rows-column.length+1)/2)*dy})
    }))
    const paths=graph.edges.map(e=>{
      const a=positions.get(e.from),b=positions.get(e.to),m=(a.x+b.x)/2
      const color=e.port==='yes'?'#4b9b77':e.port==='no'?'#cc8743':'var(--faint)'
      return '<path stroke="'+color+'" d="M'+a.x+' '+a.y+' C'+m+' '+a.y+' '+m+' '+b.y+' '+b.x+' '+b.y+'"/>'
    }).join('')
    const boxes=graph.nodes.map(n=>{
      const p=positions.get(n.id),[label,symbol,color]=types[n.type]
      return '<span class="ml-node" title="'+esc(label+' · '+n.name)+'" style="--mc-color:'+color+
        ';width:'+(dx-20)+'px;left:'+p.x+'px;top:'+p.y+'px">'+icon(symbol,15)+'<span>'+esc(n.name)+'</span></span>'
    }).join('')
    return '<div class="ml-view" tabindex="0" role="group" aria-label="'+t('Diagrama do circuito','Circuit diagram')+'">'+
      '<div style="width:'+width+'px;height:'+height+'px"><svg aria-hidden="true" width="'+width+
      '" height="'+height+'" fill="none" stroke-width="1.5">'+paths+'</svg>'+boxes+'</div></div>'
  }

  function walk(graph,visit,nested=false){
    for(const node of graph.nodes){
      visit(node,nested)
      if(node.type==='subcircuit'&&node.config.design)walk(JSON.parse(node.config.design),visit,true)
    }
  }
  function review(graph){
    const needs=new Set(),details=[]
    walk(graph,(n,nested)=>{
      const c=n.config
      const label=types[n.type][0]
      let info=describe(n).subtitle||''
      if(n.type==='text'&&nested)info=t('Entrada do circuito principal','Input from parent circuit')
      if(n.type==='agent'||n.type==='supervisor'){
        needs.add(t('Modelo local','Local model'))
        if(c.member){
          const profile=member?.(c.member)
          needs.add(profile?t('Perfil da equipa','Team profile'):t('Escolher agente','Choose agent'))
          if(profile){
            if(profile.memory)needs.add(t('Memória do agente','Agent memory'))
            if(profile.library)needs.add(t('Biblioteca do projeto','Project library'))
            if(profile.vision)needs.add(t('Visão','Vision'))
            info=[profile.name,modelLabel(profile.model||state.prefs.model),info].filter(Boolean).join(' · ')
          }
          info+=t(' · Revê o perfil e os acessos antes de executar.',' · Review the profile and permissions before running.')
        }else info+=' · '+(c.model?modelLabel(c.model):t('Modelo atual','Current model'))
      }
      if(n.type==='site')needs.add(t('Internet','Internet'))
      if(['project','image','file'].includes(n.type))needs.add(t('Pasta do projeto','Project folder'))
      if(n.type==='image')needs.add(t('Visão','Vision'))
      if(n.type==='library')needs.add(t('Biblioteca do projeto','Project library'))
      if(n.type==='database'||n.type==='memory'||(n.type==='compare'&&c.op==='previous')){
        needs.add(t('Dados do projeto','Project data'))
        if(n.type==='database'&&c.key)info+=' · '+c.key
      }
      if(n.type==='document')info+=' · '+c.name
      if(n.type==='repeat'&&c.op==='template')info+=' · '+c.template
      if(n.type==='variable'&&c.op==='template')info+=' · '+c.template
      if(n.type==='compare'&&c.op==='literal')info+=' · '+c.value
      if(n.type==='wait'&&c.mode!=='timer')needs.add(t('Sinal ou aviso','Signal or alert'))
      if(n.type==='document'||n.type==='notify')needs.add(t('Caixa do projeto','Project inbox'))
      if(n.type==='approval')needs.add(t('Aprovação manual','Manual approval'))
      details.push('<li><strong>'+esc(n.name)+' · '+esc(label)+'</strong><span>'+esc(String(info))+'</span></li>')
    })
    if(!needs.size)needs.add(t('Só dados do desenho','Only data in the design'))
    return '<div class="ml-needs">'+[...needs].map(s=>'<span>'+esc(s)+'</span>').join('')+
      '</div><details><summary>'+t('Ver entradas e opções dos blocos','View inputs and block settings')+
      '</summary><ol>'+details.join('')+'</ol></details>'
  }

  async function fit(copy){
    if(!mesaData.embeddable(copy.graph))throw Error(t('Para inserir, usa um único bloco Texto e pelo menos um Resultado.',
      'Insertion needs exactly one Text block and at least one Result.'))
    const graph=current().graph
    const name=copy.name,design=JSON.stringify(mesaData.snapshot(copy.graph))
    if(Array.from(design).length>256000)throw Error(t('O desenho excede 256 000 caracteres.','The design exceeds 256,000 characters.'))
    const preset={name,config:{name,design}}
    const taken=new Set([...graph.nodes,...(graph.notes||[]),...(graph.groups||[])].map(n=>n.id))
    let i=0
    while(taken.has('lib'+i))i++
    const node={id:'lib'+i,type:'subcircuit',...preset}
    await call('TemplateFit',{graph:{...graph,nodes:[...graph.nodes,node]}})
    return preset
  }

  async function choose(index){
    const host=q('.ml-preview')
    if(!host||!sheet.open)return
    const serial=++generation
    const valid=()=>sheet.open&&q('.ml-preview')===host&&serial===generation
    const entry=entries[index]
    for(const row of sheet.querySelectorAll('[data-m=chooseDesign]'))
      row.setAttribute('aria-pressed',String(Number(row.dataset.index)===index))
    selected=entry
    draft=block=edit=null
    host.scrollTop=0
    host.innerHTML=entry?'<p>'+t('A abrir…','Opening…')+'</p>':''
    if(!entry)return
    const saved=!!entry.id
    const manage=saved?btn('renameTemplate','pen','',rename)+btn('removeTemplate','trash','',remove):''
    let copy
    try{
      copy=saved?await call('Template',{design:entry.id}):sample(entry.sample)
    }catch(error){
      if(valid())host.innerHTML='<p class="ms-error">'+esc(error.message)+'</p>'+manage
      return
    }
    if(!valid())return
    const graph=copy.graph
    const intro=saved?count(graph.nodes.length)+' · '+new Date(entry.created).toLocaleString(uiLocale()):entry.description
    const tip=saved?'':'<p class="ml-tip">'+icon('bulb',16)+'<span>'+esc(guides[entry.sample]||entry.description)+'</span></p>'
    const info=review(graph),view=diagram(graph)
    let issue='',preset
    try{preset=await fit(copy)}catch(error){issue=error.message}
    if(!valid())return
    block=preset
    draft=copy
    const hint=preset?t('Ao inserir, a ligação substitui o texto de exemplo.','When inserted, the wire supplies the text input.'):issue
    host.innerHTML='<div class="ml-detail"><div class="ml-title"><strong>'+esc(copy.name)+'</strong>'+
      btn('duplicateTemplate','copy','',saved?duplicate:create)+manage+'</div><small>'+esc(intro)+'</small>'+
      view+tip+'<div class="ms-small">'+t('Dados e acessos ao executar','Data and access when running')+'</div>'+info+
      '</div><div class="ml-apply"><small>'+esc(hint)+'</small><div>'+
      (preset?btn('insertTemplate','plus',embed,embed,'ms-outline'):'')+
      btn(saved?'useTemplate':'openExample','circuit',open,open,'ms-primary')+'</div></div>'
  }

  function filter(){
    const term=normalize(q('#ml-search').value)
    const from=q('#ml-source').value, key=q('#ml-kind').value
    const kinds=groups.find(g=>g[0]===key)?.[2]
    let first=-1
    const rows=entries.map((entry,i)=>{
      if((from==='saved'&&!entry.id)||(from==='examples'&&entry.id))return ''
      if(kinds&&!entry.types.some(kind=>kinds.includes(kind)))return ''
      if(!normalize([entry.name,entry.description,...entry.types.map(k=>types[k][0])].join(' ')).includes(term))return ''
      if(first===-1)first=i
      const title=entry.id?local:builtIn
      const repeat=entry.id&&entries.some(other=>other!==entry&&other.id&&other.name===entry.name)
      const stamp=repeat?' · #'+entry.id.slice(-6):''
      const symbol=entry.id?'folder':types[examples[entry.sample][2][1]][1]
      return '<button data-m="chooseDesign" class="ms-design" data-index="'+i+'">'+icon(symbol,17)+
        '<span>'+esc(entry.name)+'<small>'+title+' · '+count(entry.blocks)+esc(stamp)+'</small></span></button>'
    }).join('')
    const list=q('.ml-list')
    list.innerHTML=rows||'<p>'+t('Sem resultados. Experimenta outro filtro.','No matches. Try a different filter.')+'</p>'
    list.scrollTop=0
    return choose(first)
  }

  async function gallery(){
    openSheet(templates,'<p class="ml-loading">'+t('A abrir…','Opening…')+'</p>')
    const loading=q('.ml-loading')
    const data=await call('Templates',{overview:true})
    if(!sheet.open||q('.ml-loading')!==loading)return
    entries=data.items.concat(examples.map(([name,description],i)=>{
      const graph=sample(i).graph,kinds=new Set()
      walk(graph,n=>kinds.add(n.type))
      return {name,description,sample:i,blocks:graph.nodes.length,types:[...kinds]}
    }))
    const search=t('Pesquisar por nome ou bloco','Search by name or block')
    const origin=t('Origem','Source'),kind=t('Filtro por função','Filter by purpose')
    const bar='<div class="ml-bar"><label>'+icon('search',16)+'<input autocomplete="off" type="search" id="ml-search" aria-label="'+
      search+'" placeholder="'+search+'"></label><select id="ml-source" aria-label="'+origin+'"><option value="">'+
      t('Tudo','All sources')+'</option><option value="saved">'+local+'</option><option value="examples">'+builtIn+
      '</option></select><select id="ml-kind" aria-label="'+kind+'"><option value="">'+t('Todas as funções','All purposes')+'</option>'+
      groups.map(([key,label])=>'<option value="'+key+'">'+label+'</option>').join('')+'</select></div>'
    const safety=t('As cópias abrem sem autorizações, resultados ou horários.','Copies open without permissions, results or schedules.')
    openSheet(templates,'<div class="ml-gallery">'+bar+'<div class="ml-body"><div class="ml-list"></div>'+
      '<section class="ml-preview" aria-live="polite"></section></div></div>',back+
      '<small class="ml-private">'+icon('lock',13)+safety+'</small>'+btn('createTemplate','plus',create,create,'ms-outline'))
    const changed=()=>filter().catch(err=>{if(q('.ml-preview'))q('.ml-preview').textContent=err.message})
    q('#ml-search').oninput=changed
    q('#ml-source').onchange=q('#ml-kind').onchange=changed
    q('#ml-search').focus()
    await filter()
  }
  async function history(){
    const data=await call('Versions',ref())
    if(!sheet.open)return
    entries=data.items
    const copy=t('As 12 versões anteriores de cada circuito ficam neste projeto. Abre um rascunho para comparar. Só substituis o desenho atual quando guardares.',
      'This project keeps the last 12 versions of each circuit. Open a draft to compare. Save to replace the current design.')
    const rows=entries.map((entry,i)=>'<div class="ms-design"><button class="ms-row" data-m="restoreDraft" data-index="'+i+'">'+
      icon('clock',17)+'<span>'+esc(entry.name)+'<small>'+esc(new Date(entry.created).toLocaleString(uiLocale()))+
      ' · '+open+'</small></span></button></div>').join('')
    openSheet(versions,'<p>'+copy+'</p>'+(rows||'<p>'+t('Ainda não há desenhos nesta lista.','No saved designs here yet.')+'</p>'),
      back+(rows?btn('clearVersions','trash',clear):''))
  }

  function nameForm(key){
    const naming=key==='renameTemplate'
    const copy=key==='createTemplate'?current():draft
    if(!copy||(naming&&!selected?.id))return
    const copying=key==='duplicateTemplate'&&selected?.id
    const action=naming?rename:copying?duplicate:create
    const initial=copying?t('Cópia de ','Copy of ')+copy.name:copy.name
    edit=naming?{op:'RenameTemplate',args:{design:selected.id,previous:copy.name}}:{op:'MakeTemplate',args:{graph:copy.graph}}
    const hint=naming?t('O nome dos circuitos e das cópias existentes fica intacto.','Existing circuits and copies keep their names.'):
      t('Revê os textos, caminhos e instruções. Ficam no modelo até o apagares, mesmo que apagues o circuito.',
        'Review the text, paths and instructions. They stay in the template until you delete it, even if you delete the circuit.')
    openSheet(action,'<label>'+t('Nome','Name')+'<input autocomplete="off" id="ms-template-name" maxlength="80"></label><p>'+hint+
      '</p><p class="ms-error" role="alert" hidden></p>',btn('templates','back',t('Voltar','Back'))+btn('saveTemplate','',action,action,'ms-primary'))
    const input=q('#ms-template-name')
    input.value=Array.from(initial).slice(0,80).join('')
    input.select()
  }

  async function act(key,el){
    if(key==='templates'||key==='browseLibrary')return gallery()
    if(key==='versions')return history()
    if(key==='clearVersions')return ask(clear,'<p>'+
      t('Apagar todas as versões anteriores deste circuito? O desenho atual, os seus horários e os modelos ficam intactos.',
        'Delete all earlier versions of this circuit? This keeps the current design, its schedule and your templates.')+'</p>',
      clear,()=>call('ClearVersions',{...ref(),confirmed:true}),true)
    if(key==='restoreDraft'){
      const entry=entries[Number(el.dataset.index)]
      if(!entry)return
      const previous=await call('RestoreDraft',{...ref(),design:entry.id})
      if(sheet.open)return openDraft(previous,true)
      return
    }
    if(key==='chooseDesign')return choose(Number(el.dataset.index))
    if(['createTemplate','renameTemplate','duplicateTemplate'].includes(key))return nameForm(key)
    if(key==='saveTemplate'){
      const input=q('#ms-template-name')
      if(!edit||!input)return
      if(!input.value.trim()){input.focus();return}
      try{
        await call(edit.op,{...edit.args,name:input.value.trim()})
      }catch(error){
        if(!sheet.open||q('#ms-template-name')!==input)return
        const failure=q('.ms-error')
        failure.textContent=error.message
        failure.hidden=false
        return
      }
      if(sheet.open&&q('#ms-template-name')===input)return gallery()
      return
    }
    if(key==='removeTemplate'&&selected?.id){
      const entry=selected
      return ask(remove,'<p>'+esc(entry.name)+'</p>',remove,async()=>{
        await call('DeleteTemplate',{design:entry.id})
        if(sheet.closest('#mesa[open]'))return gallery()
      },true)
    }
    if((key==='useTemplate'||key==='openExample')&&draft&&sheet.open)return openDraft(draft,false)
  }
  sheet.addEventListener('close',()=>{
    if(!sheet.open){
      generation++
      entries=[]
      draft=selected=edit=block=null
    }
  })
  return {buttons,act,insert(){
    if(!block||!sheet.open||!q('.ml-preview'))return
    const preset=block
    sheet.close()
    insert(preset)
  }}
}
