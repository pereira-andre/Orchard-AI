'use strict'

// A Mesa partilha o projeto e os modelos com a conversa, nunca o histórico.
const mesa=(()=>{
  let session=null
  const types={
    ...mesaData.types,
    text:[uiText('Texto','Text'),'text','#c48a36',{text:''}],
    project:[uiText('Projeto','Project'),'folder','#c48a36',{}],
    file:[uiText('Ficheiro','File'),'doc','#c48a36',{path:''}],
    site:[uiText('Site','Website'),'globe','#c48a36',{url:''}],
    agent:[uiText('Agente','Agent'),'brain','#9374cd',{role:uiText('Resume os pontos principais em três frases.','Summarize the main points in three sentences.'),model:''}],
    approval:[uiText('Aprovação','Approval'),'check','#bd7945',{question:uiText('Aprovas esta entrada para o passo seguinte?','Approve this input for the next step?')}],
    supervisor:[uiText('Supervisor','Supervisor'),'brain','#bd7945',{role:uiText('A entrada deve ser uma frase completa e coerente.','The input must be a complete and coherent sentence.'),model:''}],
    fn:[uiText('Função','Function'),'function','#558abe',{op:'trim'}],
    code:[uiText('Código','Code'),'code','#558abe',{expr:'text.strip().upper()'}],
    condition:[uiText('Condição','Condition'),'branch','#558abe',{op:'affirmed',contains:''}],
    merge:[uiText('Juntar','Merge'),'n8n','#558abe',{}],
    output:[uiText('Resultado','Result'),'check','#3f996a',{}]
  }
  const ops={trim:uiText('Aparar espaços','Trim whitespace'),upper:uiText('Maiúsculas','Uppercase'),lower:uiText('Minúsculas','Lowercase'),sort:uiText('Ordenar linhas','Sort lines'),unique:uiText('Remover linhas repetidas','Remove duplicate lines'),count:uiText('Contar palavras','Count words'),lines:uiText('Contar linhas','Count lines'),first:uiText('Primeira linha','First line')}
  const reportOps=['changed','unchanged','first']
  const conditions={affirmed:uiText('Sem negação direta','Without direct negation'),contains:uiText('Contém','Contains'),
    not_contains:uiText('Não contém','Does not contain'),equals:uiText('Texto igual a','Text equals'),
    changed:uiText('Comparar · Alterado','Compare · Changed'),unchanged:uiText('Comparar · Sem alterações','Compare · Unchanged'),
    first:uiText('Comparar · Primeiro valor','Compare · First value'),
    gt:uiText('Maior que','Greater than'),gte:uiText('Maior ou igual a','Greater than or equal to'),
    lt:uiText('Menor que','Less than'),lte:uiText('Menor ou igual a','Less than or equal to')}
  const intervals={0:uiText('Sem agendamento','Not scheduled'),60:uiText('De hora a hora','Every hour'),360:uiText('A cada 6 horas','Every 6 hours'),1440:uiText('A cada 24 horas','Every 24 hours')}
  const examples=[
    [uiText('Notas da reunião','Meeting notes'),uiText('A Clara transforma apontamentos em tarefas.','Clara turns meeting notes into tasks.'),['text','agent','output']],
    [uiText('Triagem de pedidos','Request routing'),uiText('Separa os pedidos urgentes dos restantes.','Separate urgent requests from other requests.'),['text','condition','output','output']],
    [uiText('Vigiar uma página','Monitor a web page'),uiText('Lê uma página pública e destaca os pontos importantes.','Read a public web page and highlight key points.'),['site','agent','output']],
    [uiText('Organizar texto','Organize text'),uiText('Elimina repetições, ordena e formata uma lista.','Remove duplicates, sort and format a list.'),['text','fn','fn','code','output']],
    [uiText('Revisão por dois agentes','Two-agent review'),uiText('A Inês identifica a pessoa e o Luís procura o prazo.','Inês identifies the person and Luís finds the deadline.'),['text','agent','agent','merge','output']]
  ]
  examples.push(...mesaData.examples)
  function sample(i){
    if(i>=5)return mesaData.sample(i-5,types)
    const labels=[
      [uiText('Apontamentos','Notes'),'Clara',uiText('Próximos passos','Next steps')],
      [uiText('Pedido recebido','Incoming request'),uiText('É urgente?','Is it urgent?'),uiText('Prioridade alta','High priority'),uiText('Fila normal','Standard queue')],
      [uiText('Página pública','Public web page'),'Duarte',uiText('Boletim','Bulletin')],
      [uiText('Lista de compras','Shopping list'),uiText('Sem repetições','Remove duplicates'),uiText('Ordem alfabética','Sort alphabetically'),uiText('Formatar','Format'),uiText('Lista final','Final list')],
      [uiText('Pedido','Request'),'Inês','Luís',uiText('Combinar','Combine'),uiText('Conclusão','Conclusion')]
    ][i]
    const options=[
      [{text:uiText('A Marta envia o orçamento até sexta. O Tiago confirma a sala amanhã. A Ana apresenta a proposta na terça-feira.','Marta will send the quote by Friday. Tiago will confirm the room tomorrow. Ana will present the proposal on Tuesday.')},{role:uiText('Extrai as tarefas. Indica o responsável e o prazo de cada uma. Escreve «por definir» se faltar algum dado. Responde em lista e não inventes dados.','List the tasks. Give the owner and deadline for each one. Use “to be decided” for missing information. Do not invent details.')}],
      [{text:uiText('Urgente! Confirmar entrega antes das 16h.','Urgent! Confirm delivery before 4 pm.')},{op:'affirmed',contains:uiText('urgente','urgent')}],
      [{url:'https://example.com/'},{role:uiText('Identifica o assunto e resume as novidades visíveis nesta página. Se não houver novidades, diz isso.','Identify the topic and summarize any updates visible on this page. Say if there are no updates.')}],
      [{text:uiText('peras\nmaçãs\nperas\nbananas','pears\napples\npears\nbananas')},{op:'unique'},{op:'sort'},{expr:'text.title()'}],
      [{text:uiText('A Rita envia o novo orçamento na sexta-feira.','Rita will send the new quote on Friday.')},{role:uiText('Identifica a pessoa responsável pelo orçamento. Responde só com o nome.','Identify the person responsible for the quote. Reply with the name only.')},
       {role:uiText('Indica apenas o dia da semana previsto para enviar o orçamento.','Give only the day of the week when the quote will be sent.')}]
    ][i]
    const nodes=examples[i][2].map((type,n)=>({id:'b'+n,type,name:labels[n],config:{...types[type][3],...options[n]},
      x:(i===4?[0,1,1,2,3][n]:i===1?Math.min(2,n):n)*282,
      y:i===4?[0,-72,72,0,0][n]:i===1&&n>=2?(n===2?-86:86):0}))
    const links=i===4?[[0,1],[0,2],[1,3],[2,3],[3,4]]:
      i===1?[[0,1],[1,2,'yes'],[1,3,'no']]:nodes.slice(1).map((_,n)=>[n,n+1])
    const edges=links.map(([from,to,port='out'])=>({from:'b'+from,to:'b'+to,port}))
    return {name:examples[i][0],graph:{nodes,edges}}
  }
  const labels={rejected:uiText('Revisão recusada','Review rejected'),preview:uiText('Simulação','Simulation'),done:uiText('Concluído','Completed'),skipped:uiText('Ramo ignorado','Branch skipped'),error:uiText('Erro','Error'),waiting:uiText('Em espera','Waiting'),running:uiText('A executar…','Running…'),stopped:uiText('Interrompido','Stopped')}
  const blocks=n=>n+uiText(n===1?' bloco':' blocos',n===1?' block':' blocks')
  const counts=g=>blocks(g.nodes.length)+' · '+g.edges.length+uiText(g.edges.length===1?' ligação':' ligações',g.edges.length===1?' connection':' connections')
  const clone=data=>JSON.parse(JSON.stringify(data))
  const btn=(act,symbol,label,title=label,cls='')=>`<button type="button" class="${cls}" data-m="${act}" aria-label="${esc(title||label)}" title="${esc(title||label)}">${symbol?icon(symbol,17):''}${label?`<span>${esc(label)}</span>`:''}</button>`
  const opt=(value,name,selected)=>`<option value="${esc(value)}" ${value===String(selected)?'selected':''}>${esc(name)}</option>`
  const desc=(type,body)=>`<div class="ms-small">${esc(type)}</div><pre>${esc(body||uiText('Sem conteúdo','No content'))}</pre>`
  function describe(node){
    const [label,symbol,color]=types[node.type], c=node.config
    const subtitle=Object.hasOwn(mesaData.types,node.type)?mesaData.subtitle(node):{
      text:c.text||uiText('Escreve a entrada','Enter text'),file:c.path||uiText('Escolhe o caminho','Choose a path'),site:c.url||uiText('Página HTTPS','HTTPS page'),
      supervisor:c.role,approval:c.question,project:project().name,agent:c.role||uiText('Define a função','Describe the role'),fn:ops[c.op],code:c.expr,
      condition:reportOps.includes(c.op)?conditions[c.op]:c.contains?conditions[c.op||'contains']+' · '+c.contains:uiText('Sim ou não','Yes or no'),merge:uiText('Por ordem de ligação','In connection order'),output:uiText('Mostrar na Mesa','Show on canvas')
    }[node.type]
    return {label,color,icon:icon(symbol,17),subtitle}
  }
  function palette(){
    return [[uiText('Entradas','Inputs'),mesaData.sources],
      [uiText('Processamento','Processing'),['agent','fn','code','condition','merge','extract','repeat','variable']],
      [uiText('Projeto','Project'),['memory','compare','database','library']],
      [uiText('Controlo','Control'),['wait','subcircuit','approval','supervisor']],
      [uiText('Saída','Output'),['notify','document','output']]]
      .map(([group,list])=>`<div class="ms-group"><div class="ms-small">${group}</div>${list.map(k=>{
        const [name,symbol,color]=types[k]
        return `<button type="button" data-block="${k}" draggable="true" style="--mc-color:${color}" title="${uiText('Clica ou arrasta para adicionar','Click or drag to add')}"><i>${icon(symbol,16)}</i>${name}${icon('plus',14)}</button>`
      }).join('')}</div>`).join('')
  }
  function markup(){
    return `<div class="ms-bar ${state.platform==='desktop'?'ms-pc':''}">
      ${btn('back','back','',uiText('Voltar à conversa','Back to chat'))}
      <button data-m="library" id="ms-library" title="${uiText('Os meus circuitos','My circuits')}">${icon('circuit',21)}<span>${uiText('Mesa de agentes','Agent Canvas')}<small>${esc(project().name)}</small></span>${icon('down',14)}</button>
      <span class="ms-divider"></span><input id="ms-title" aria-label="${uiText('Nome do circuito','Circuit name')}" title="${uiText('Mudar o nome do circuito','Rename circuit')}" maxlength="80">
      <span id="ms-edited" hidden title="${uiText('Alterações por guardar','Unsaved changes')}"></span>
      <div class="ms-spacer dragbar"></div>
      ${btn('schedule','clock','',uiText('Agendar e consultar o último resultado','Schedule and view the latest result'))}
      ${btn('save','save',uiText('Guardar','Save'),uiText('Guardar circuito','Save circuit'),'ms-label')}
      ${btn('plan','wand',uiText('Criar com IA','Create with AI'),uiText('Desenhar um circuito com o modelo local','Design a circuit with the local model'),'ms-outline')}
      ${btn('runOptions','down',uiText('Testar','Test'),uiText('Verificar, simular ou avançar passo a passo','Check, simulate or step through'),'ms-label')}
      <button id="ms-run" data-m="run" class="ms-primary"></button>
    </div>
    <div class="ms-main">
      <div class="ms-palette">
        <div class="ms-tools">${btn('new','plus',uiText('Novo circuito','New circuit'),'','ms-outline')}</div>
        <div class="ms-mode">${btn('simple','bulb',uiText('Simples','Simple'))}${btn('advanced','circuit',uiText('Avançado','Advanced'))}</div>
        <div class="ms-strip">
          ${btn('searchBlocks','search','',uiText('Procurar blocos · ⌘/Ctrl K','Find blocks · ⌘/Ctrl K'))}
          ${btn('history','clock','',uiText('Histórico de execuções','Run history'))}
          ${btn('note','pin','',uiText('Adicionar nota','Add note'))}
          ${btn('pasteBlocks','doc','',uiText('Colar blocos','Paste blocks'))}
        </div>
        <div id="ms-guide" hidden><span></span><select id="ms-branch" aria-label="${uiText('Ramo','Branch')}">
          <option value="yes">${uiText('Sim','Yes')}</option><option value="no">${uiText('Não','No')}</option></select></div>
        <div id="ms-team"></div>
        <div class="ms-blocks">${palette()}</div>
        <div class="ms-records">${btn('inbox','inbox',uiText('Caixa','Inbox'))}${btn('data','database',uiText('Dados','Data'))}</div>
        <div class="ms-examples">${btn('browseLibrary','folder',uiText('Modelos','Templates'))}${btn('autosave','save',uiText('Auto. desligado','Autosave off'))}${btn('examples','book',uiText('Exemplos','Examples'))}${btn('help','bulb',uiText('Como usar','How to use'))}</div>
      </div>
      <div class="ms-area">
        <div id="ms-host"></div>
        <div id="ms-selection" hidden><span></span>
          ${btn('copyBlocks','copy','',uiText('Copiar blocos','Copy blocks'))}
          ${btn('duplicateBlocks','plus','',uiText('Duplicar seleção','Duplicate selection'))}
          ${btn('group','folder',uiText('Agrupar','Group'))}
          ${btn('removeSelection','trash','',uiText('Remover seleção','Remove selection'))}
          ${btn('hideSelection','x','',uiText('Limpar seleção','Clear selection'))}
        </div>
        <div id="ms-empty" hidden><div>${icon('circuit',33)}</div><strong>${uiText('O que vamos montar?','What would you like to build?')}</strong>
          <p>${uiText('Arrasta um bloco para aqui ou escolhe um exemplo.','Drag a block here or choose an example.')}</p>
          ${btn('examples','book',uiText('Ver exemplos','View examples'),'','ms-outline')} ${btn('plan','wand',uiText('Criar com IA','Create with AI'),'','ms-outline')}</div>
        <div id="ms-hint">${uiText('Liga uma saída a uma entrada com dois cliques ou arrasta o cabo.','Click an output and then an input to connect them, or drag the wire.')}</div>
        <div class="ms-controls">
          <div class="ms-dock">${btn('undo','undo','',uiText('Desfazer','Undo'))}${btn('redo','undo','',uiText('Refazer','Redo'))}<span class="ms-divider"></span>
          ${btn('minus','','−',uiText('Reduzir','Zoom out'))}<button id="ms-scale" data-m="fit" title="${uiText('Ajustar à janela','Fit to window')}">100%</button>${btn('plus','plus','',uiText('Ampliar','Zoom in'))}${btn('fit','frame','',uiText('Ajustar à janela','Fit to window'))}${btn('arrange','circuit','',uiText('Organizar blocos','Arrange blocks'))}</div>
          <button id="ms-status" data-m="report"></button>
        </div>
        <div id="ms-notice" hidden role="status"></div>
      </div>
      <div id="ms-side" hidden></div>
    </div>
    <dialog id="ms-sheet"></dialog>`
  }
  function create(){
    const root=document.createElement('dialog')
    root.id='mesa'
    root.setAttribute('aria-label',uiText('Mesa de agentes','Agent Canvas'))
    root.innerHTML=markup()
    document.body.append(root)
    const find=sel=>root.querySelector(sel), button=key=>find('[data-m="'+key+'"]')
    const side=find('#ms-side'), title=find('#ms-title'), sheet=find('#ms-sheet'), projectId=pid
    let items=[], item={}, graph={nodes:[],edges:[]}, selected=null, selection=[], report=false
    let job='', pending=true, automatic=false, noticeTimer, original='', request=''
    let undo=[], redo=[], editKey='', run=Object.create(null), result=null, confirm=null
    let waiting=null, checkpoint=null, lastRun=null
    const locked=()=>pending||!!job
    const active=()=>root.open
    const snap=()=>JSON.stringify({name:title.value,graph})
    const dirty=()=>original!==snap()
    const node=id=>graph.nodes.find(n=>n.id===id)
    const call=(op,data={})=>rpc('mesa'+op,{pid:projectId,...data})
    const ref=()=>({circuit:item.id||'',revision:item.revision||''})
    function addMember(profile,x,y){
      if(!profile)return notice(uiText('Escolhe um agente deste projeto.','Choose an agent in this project.'))
      editor.add('agent',x,y,undefined,team.block(profile))
    }
    function drop(type,x,y){
      if(type.startsWith('member-'))return addMember(team.get(type.slice(7)),x,y)
      editor.add(type,x,y)
    }
    function describeHere(n){
      const base=describe(n)
      if(!n.config.member)return base
      const p=team.get(n.config.member)
      base.subtitle=p?(team.display(p)===p.name?n.config.role||p.job:team.choice(p)):uiText('Escolhe um agente','Choose an agent')
      return base
    }
    const canvas=mesaCanvas(find('#ms-host'),{
      describe:describeHere,locked,select,selectMany,connect,error:notice,drop,
      zoomed:v=>{find('#ms-scale').textContent=Math.round(100*v)+'%'},
      move:(id,x,y)=>editor.moveMany([{id,x,y}]),moveMany:items=>editor.moveMany(items),
      moveNote:(...args)=>editor.moveNote(...args),editNote:id=>editor.editNote(id),editGroup:id=>editor.editGroup(id),
      pick:c=>editor.pick(c),openPicker:c=>editor.pick(c),
      removeEdge:index=>{if(!locked()){before();graph.edges.splice(index,1);paint()}},
      edit:id=>{select(id);(find('[data-field]:not([data-field="name"])')||find('[data-field="name"]'))?.focus()}
    })
    const editor=mesaEditor({root,find,btn,openSheet,sheet,types,notice,locked,before,paint,current:()=>graph,
      selectMany,canvas,selection:()=>selection,blocks,clone})
    const records=mesaRecords({call,openSheet,ask,btn,sheet,notice,active,types,describe:describeHere,items:()=>items,graph:()=>graph,member:id=>team.get(id),current:()=>node(selected),before,paint})
    const team=mesaTeam({root,call,openSheet,ask,btn,sheet,notice,active,projectId,current:()=>node(selected),
      before,paint,change,add:addMember,types})
    let parallel=true, recordHistory=true
    const inspect=mesaInspect({call:(op,data)=>call(op,{...data,parallel}),openSheet,sheet,btn,graph:()=>graph,select,types,member:id=>team.get(id),active:()=>active()&&!job})
    const playback=mesaHistory({call,openSheet,sheet,btn,ask,active,types,labels})
    const copilot=mesaCopilot({call,openSheet,sheet,btn,types,active,graph:()=>graph,select,
      replace:(next,id)=>{before();graph=next;select(id);canvas.fit()},
      begin:id=>{dropRetry();notice('');job=id;run=Object.create(null);result={state:'running',plan:true,copilot:true}}})
    // A portable design never selects a profile. Rebind the local copy, even when
    // references are several levels down, without changing the saved source.
    function teamLinks(n,selectProfile){
      const links=[]
      function visit(design,names){
        const copy=JSON.parse(design)
        for(const child of copy.nodes){
          const cfg=child.config
          if(cfg.member){
            const index=links.push({path:[...names,child.name].join(' → '),member:cfg.member})-1
            if(selectProfile)cfg.member=selectProfile(index)
          }
          if(child.type==='subcircuit'&&cfg.design){
            cfg.design=visit(cfg.design,[...names,child.name])
          }
        }
        return selectProfile?JSON.stringify(copy):design
      }
      const design=visit(n.config.design,[])
      return {links,design}
    }
    function teamLinkButton(n){
      if(n.type!=='subcircuit'||!n.config.design)return ''
      const {links}=teamLinks(n)
      if(!links.length)return ''
      return btn('teamLinks','team',uiText('Ligações à equipa','Team links'),'','ms-outline')+
        (links.some(link=>!team.get(link.member))?'<p class="ms-error">'+uiText('Há agentes por escolher.','Choose the missing team members.')+'</p>':'')
    }
    function editTeamLinks(){
      const n=node(selected)
      if(n?.type!=='subcircuit'||!n.config.design)return
      const {links}=teamLinks(n), profiles=team.here()
      if(!links.length)return
      const explanation=profiles.length?
        uiText('Escolhe um agente deste projeto para cada bloco. Só a cópia incorporada será alterada.',
          'Choose an agent from this project for each block. This only changes the embedded copy.'):
        uiText('Cria primeiro um agente para este projeto em Equipa.','Create an agent for this project in Team first.')
      const rows=links.map(({path,member},i)=>'<label>'+esc(path)+'<select data-link-index="'+i+'">'+
        opt('',uiText('Escolhe um agente','Choose an agent'),'')+
        profiles.map(p=>opt(p.id,team.choice(p),member)).join('')+'</select></label>').join('')
      openSheet(uiText('Ligações à equipa','Team links'),'<p>'+explanation+'</p>'+rows,
        btn('dismiss','x',uiText('Cancelar','Cancel'))+(profiles.length?
        btn('linkApply','check',uiText('Aplicar','Apply'),'','ms-primary'):btn('team','team',uiText('Equipa','Team'))))
    }
    async function applyTeamLinks(){
      const n=node(selected)
      if(n?.type!=='subcircuit'||!n.config.design||!sheet.open)return
      const choices=[...sheet.querySelectorAll('select[data-link-index]')]
      const missing=choices.find(el=>!team.get(el.value))
      if(missing){
        missing.focus()
        missing.setCustomValidity(uiText('Escolhe um agente.','Choose an agent.'))
        missing.reportValidity()
        missing.onchange=()=>missing.setCustomValidity('')
        return
      }
      const {design,links}=teamLinks(n,i=>choices[i].value)
      if(!links.some((l,i)=>l.member!==choices[i].value))return sheet.close()
      const candidate={...graph,nodes:graph.nodes.map(b=>b===n?{...b,config:{...b.config,design}}:b)}
      // Server validation covers nested graph size and maximum depth. Other
      // incomplete blocks may be fixed after this edit.
      await call('Check',{graph:candidate})
      if(!active()||job||!sheet.open||node(selected)!==n)return
      before()
      n.config.design=design
      sheet.close()
      paint()
    }
    const drafts=mesaDrafts({call,ref,snap,dirty,active,notice,find,btn,ask,openSheet,close,sheet,
      restore:d=>{
        const base=items.find(b=>b.id===d.circuit&&b.revision===d.revision)
        load(base||{name:d.name,graph:d.graph},!base)
        graph=clone(d.graph)
        title.value=d.name
        paint()
        canvas.fit()
      }})
    function noticeError(err){if(active())notice(err.message)}
    function notice(msg){
      const area=find('#ms-notice')
      area.textContent=msg
      area.hidden=!msg
      clearTimeout(noticeTimer)
      if(msg)noticeTimer=setTimeout(()=>{area.hidden=true},5500)
    }
    function before(key='',visual=false){
      if(!visual&&checkpoint&&key!=='title'&&!key.startsWith(checkpoint.node+':'))dropRetry()
      if(!key||editKey!==key){
        undo.push(snap())
        if(undo.length>60)undo.shift()
        redo=[]
      }
      editKey=key
      if(visual)return
      run=Object.create(null)
      result=null
      report=false
    }
    function restore(from,to){
      if(!from.length||locked())return
      to.push(snap())
      const prev=JSON.parse(from.pop())
      if(mesaExecutionKey(graph)!==mesaExecutionKey(prev.graph)){
        dropRetry()
        run=Object.create(null)
        result=null
        report=false
      }
      title.value=prev.name
      graph=prev.graph
      editKey=''
      selection=selection.filter(node)
      selected=selection.length===1?selection[0]:null
      paint()
    }
    function load(next,draft=false){
      dropRetry()
      // A historical draft belongs to the current saved circuit. Keep the saved
      // execution plan for comparison before a scheduled replacement.
      if(!draft||!next.id||next.id!==item.id)item=next
      graph=clone(next.graph)
      title.value=next.name
      original=draft?'':snap()
      selected=null;selection=[];report=false;editKey=''
      editor.resetBranch()
      undo=[];redo=[];result=null;run=Object.create(null)
      notice('')
      paint()
      canvas.fit()
    }
    function selectMany(ids){
      selection=[...new Set(ids.filter(node))]
      selected=selection.length===1?selection[0]:null
      report=false
      editKey=''
      editor.resetBranch()
      paint()
    }
    function select(id){
      selectMany(id?[id]:[])
      if(selected)canvas.reveal(selected)
    }
    function arrange(){
      if(locked()||graph.nodes.length<2)return
      const levels=new Map(),columns=[]
      function level(id){
        if(!levels.has(id)){
          const upstream=graph.edges.filter(e=>e.to===id).map(e=>level(e.from))
          levels.set(id,1+Math.max(-1,...upstream))
        }
        return levels.get(id)
      }
      before('',true)
      for(const b of graph.nodes)(columns[level(b.id)]??=[]).push(b)
      columns.forEach((column,x)=>column.forEach((b,y)=>{
        b.x=282*x
        b.y=144*y-72*(column.length-1)
      }))
      paint()
      canvas.fit()
    }
    function connect(from,to,port){
      if(locked()||!node(from)||!node(to))return
      if(graph.edges.length>=64)return notice(uiText('O circuito já tem 64 ligações.','The circuit already has 64 connections.'))
      if(graph.edges.some(e=>e.from===from&&e.port===port&&e.to===to))return notice(uiText('Essa ligação já existe.','This connection already exists.'))
      if(node(to).type!=='merge'&&graph.edges.some(e=>e.to===to))return notice(uiText('A entrada já está ligada. Usa «Juntar» para combinar dados.','This input is already connected. Use Merge to combine data.'))
      const visited=new Set()
      function reaches(id){
        if(visited.has(id))return false
        visited.add(id)
        return id===from||graph.edges.some(e=>e.from===id&&reaches(e.to))
      }
      if(reaches(to))return notice(uiText('Esta ligação criaria um ciclo. Escolhe outra entrada.','This connection would create a cycle. Choose another input.'))
      before()
      graph.edges.push({from,to,port})
      paint()
    }
    function fields(n){
      const c=n.config
      const input=(key,label,max,placeholder='',rows=0)=>`<label>${label}${rows?
        `<textarea rows="${rows}" data-field="${key}" maxlength="${max}" placeholder="${esc(placeholder)}">${esc(c[key])}</textarea>`:
        `<input data-field="${key}" maxlength="${max}" placeholder="${esc(placeholder)}" value="${esc(key==='name'?n.name:c[key])}">`}</label>`
      const tip=s=>`<p>${esc(s)}</p>`
      const body=()=>{
        if(Object.hasOwn(mesaData.types,n.type))return mesaData.fields(n,input,tip,opt,btn,items)+teamLinkButton(n)
        switch(n.type){
          case 'text':return input('text',uiText('Texto de entrada','Input text'),12000,uiText('Escreve ou cola um texto…','Type or paste text…'),7)
          case 'project':return tip(uiText('Passa o nome e as instruções de «'+project().name+'». Os ficheiros e as conversas ficam de fora.', 'Passes the name and instructions for “'+project().name+'”. Files and chats are excluded.'))
          case 'file':return input('path',uiText('Caminho no projeto','Project file path'),1024,uiText('notas/reuniao.txt','notes/meeting.txt'))+tip(project().folder?
            uiText('Pasta autorizada · ','Allowed folder · ')+project().folder+uiText(' · Lê um excerto de texto.',' · Reads a text excerpt.'):uiText('Associa uma pasta ao projeto antes de ler ficheiros.','Link a folder to the project before reading files.'))
          case 'site':return input('url',uiText('Página pública','Public web page'),2048,'https://…')+tip(uiText('Lê texto de uma página HTTPS pública. Só contacta o site depois de autorizares.','Read text from a public HTTPS page. Orchard contacts the site only with your permission.'))
          case 'approval':return input('question',uiText('Pedido de aprovação','Approval request'),500,'',4)+tip(uiText('Para até confirmares a entrada. Só funciona em execuções manuais.','Pauses until you approve the input. Manual runs only.'))
          case 'supervisor':
          case 'agent':{
            if(c.member)return team.fields(n,input)
            const review=n.type==='supervisor'
            const ids=state.models.slice()
            if(c.model&&!ids.includes(c.model))ids.push(c.model)
            return team.fields(n,input)+input('role',review?uiText('Critérios de revisão','Review criteria'):uiText('Função do agente','Agent role'),2000,uiText('O que deve fazer com a entrada?','What should the agent do with the input?'),5)+
              `<label>${uiText('Modelo local','Local model')}<select data-field="model">${opt('',state.models.length?uiText('Atual · ','Current · ')+modelLabel(state.prefs.model):uiText('Sem modelo instalado','No model installed'),c.model)}${ids.map(m=>opt(m,modelLabel(m)+(state.models.includes(m)?'':uiText(' · indisponível',' · unavailable')),c.model)).join('')}</select></label>`+
              (review?tip(uiText('O modelo local verifica o texto e interrompe o percurso se o recusar. Pode enganar-se. Usa Aprovação para decidires pessoalmente.','The local model checks the text and stops the run on rejection. Models can be wrong. Use Approval to decide in person.')):tip(uiText('Só recebe a função e a entrada deste bloco, até 12 000 caracteres.','Receives only the role and input of this block, up to 12,000 characters.')))
          }
          case 'fn':return `<label>${uiText('Operação','Operation')}<select data-field="op">${Object.entries(ops).map(([v,name])=>opt(v,name,c.op)).join('')}</select></label>`
          case 'code':return input('expr',uiText('Expressão de texto','Text expression'),2000,'text.strip().upper()',4)+tip(uiText("Usa text com strip, upper, lower, title ou replace. Exemplo: text.replace('a', 'b'). Sem acesso ao sistema.",'Use text with strip, upper, lower, title or replace. Try text.replace(\'a\', \'b\'). No system access.'))
          case 'condition':return '<label>'+uiText('Regra','Rule')+'<select data-field="op">'+
            Object.entries(conditions).map(([v,name])=>opt(v,name,c.op||'contains')).join('')+'</select></label>'+
            (reportOps.includes(c.op)?tip(uiText('Liga a saída de Comparar para escolher o percurso.','Connect the output of Compare to choose the path.')):
            input('contains',uiText('Valor','Value'),250,uiText('Texto ou número','Text or number'))+
            tip(uiText('«Sem negação direta» distingue «urgente» de «não é urgente» em português e inglês. Testa frases ambíguas. Para comparar números, usa só o número, sem unidades.','“Without direct negation” distinguishes “urgent” from “not urgent” in English and Portuguese. Test ambiguous phrasing. Compare numbers without units.')))
          case 'merge':return tip(uiText('Junta as entradas por ordem de ligação e separa-as por uma linha vazia. Liga pelo menos duas.','Combines inputs in connection order with a blank line between them. Connect at least two inputs.'))
          case 'output':return tip(uiText('Mostra o texto recebido no fim do circuito. Podes ter várias saídas.','Shows the text received at the end of the circuit. You can have multiple outputs.'))
        }
      }
      return input('name',n.type==='agent'?uiText('Nome do agente','Agent name'):uiText('Nome do bloco','Block name'),80)+body()
    }
    function inspector(){
      const n=node(selected)
      side.hidden=!report&&!n
      const head=(symbol,name)=>`<div class="ms-heading">${icon(symbol,18)}<strong>${esc(name)}</strong>${btn('expand','frame','',side.classList.contains('ms-wide')?uiText('Reduzir painel','Narrow panel'):uiText('Alargar painel','Widen panel'))}${btn('hide','x','',uiText('Fechar painel','Close panel'))}</div>`
      const retry=checkpoint&&!job?btn('retry','undo',uiText('Repetir a partir da falha','Retry from failure'),'','ms-outline'):''
      const simulated=result?.state==='preview'
      const marker=simulated?'<div class="ms-preview">'+uiText('Simulação · dados de exemplo','Simulation · sample data')+'</div>':''
      if(report){
        side.innerHTML=head('circuit',uiText('Execução','Run'))+`<div class="ms-scroll">
        ${marker}${result?.error?`<div class="ms-error">${esc(result.error)}</div>`:''}
        ${result?.deliveries?btn('openInbox','inbox',uiText('Abrir caixa','Open inbox'),'','ms-outline'):''}
        ${retry}${simulated||result?.state==='done'?desc(uiText('Resultado','Result'),result.text||uiText('Nenhum ramo produziu uma saída.','No branch produced a result.')) : ''}
        <div class="ms-small">${uiText('Passos','Steps')}</div>${graph.nodes.filter(b=>run[b.id]).map(b=>
          `<button data-focus-node="${esc(b.id)}">${icon(types[b.type][1],16)}<span>${esc(b.name)}</span><small>${run[b.id].check&&!simulated?uiText('Conferido','Checked'):labels[run[b.id].state]}</small></button>`).join('')}</div>`
      }else if(n){
        const r=run[n.id], [label,symbol]=types[n.type]
        side.innerHTML=head(symbol,label)+`<div class="ms-scroll">
          <fieldset ${locked()?'disabled':''}>${fields(n)}</fieldset>
          <div class="ms-actions">${btn('test','play',uiText('Testar até aqui','Test to here'),uiText('Executar este bloco e as suas entradas','Run this block and its inputs'),'ms-outline')}${btn('duplicateBlocks','copy','',uiText('Duplicar bloco','Duplicate block'))}${btn('remove','trash','',uiText('Remover bloco','Remove block'))}</div>
          ${!locked()&&!mesaData.sources.includes(n.type)?btn('single','play',uiText('Só este bloco','Only this block'),'','ms-outline'):''}
          ${checkpoint?.node===n.id?retry:''}
          <div id="ms-io">${marker}${r?`<div class="ms-state">${labels[r.state]}</div>${r.check?'<p>'+esc(r.check)+'</p>':''}${r.input?desc(uiText('Entrada','Input'),r.input):''}${r.text!==undefined?desc(uiText('Saída','Output'),r.text):''}`:''}</div>
          </div>`
        button('test').disabled=button('remove').disabled=side.querySelector('[data-m=duplicateBlocks]').disabled=locked()
      }else side.replaceChildren()
    }
    const updateInbox=()=>button('inbox').classList.toggle('has-alert',!!state.routines?.canvas?.some(r=>r.pid===projectId&&r.count))
    function paint(updateSide=true){
      if(!root.open)return
      const block=locked(), unsaved=dirty()
      title.disabled=block
      if(team.protectDraft(automatic&&job))confirm=null
      for(const b of sheet.querySelectorAll('[data-m=decorate],[data-m=undecorate]'))b.disabled=!!job
      find('#ms-edited').hidden=!unsaved
      for(const b of root.querySelectorAll('.ms-bar [data-m],.ms-palette button,#ms-empty button')){
        b.disabled=block
      }
      updateInbox()
      button('arrange').disabled=block||graph.nodes.length<2
      button('undo').disabled=block||!undo.length
      button('redo').disabled=block||!redo.length
      button('save').disabled=block||(!unsaved&&!!item.id)
      button('schedule').classList.toggle('ms-on',!!item.minutes)
      button('schedule').title=item.minutes?intervals[item.minutes]:uiText('Agendar e consultar o último resultado','Schedule and view the latest result')
      button('runOptions').disabled=block||(!graph.nodes.length&&!manualRuns.length)
      const runBtn=button('run')
      runBtn.disabled=pending||(!job&&!graph.nodes.length)
      runBtn.classList.toggle('ms-stop',!!job)
      runBtn.innerHTML=job?icon('stop',15)+uiText('Parar','Stop'):icon('play',16)+uiText('Executar','Run')
      const status=find('#ms-status')
      status.disabled=!result&&!job
      status.textContent=waiting?uiText('A aguardar confirmação','Awaiting confirmation'):automatic?uiText('Execução agendada','Scheduled run'):job?(result?.copilot?uiText('A analisar…','Reviewing…'):result?.plan?uiText('A desenhar…','Designing…'):uiText('A executar…','Running…')):
        result?labels[result.state]+uiText(' · Ver passos',' · View steps'):counts(graph)
      status.classList.toggle('ms-on',!!result)
      find('#ms-hint').hidden=!!(result||job||!graph.nodes.length||selection.length||item.id)
      find('#ms-empty').hidden=!!(graph.nodes.length||graph.notes?.length)
      if(updateSide)inspector()
      editor.refresh()
      drafts.update()
      canvas.present(side,report,graph,result?.state)
      canvas.render(graph,selected,run,selection)
    }
    function openSheet(heading,body,actions=''){
      sheet.classList.remove('ms-picker')
      sheet.removeAttribute('style')
      sheet.innerHTML=`<div class="ms-heading"><strong>${esc(heading)}</strong>${btn('dismiss','x','',uiText('Fechar','Close'))}</div><div class="ms-scroll">${body}</div>${actions?`<div class="ms-sheet-actions">${actions}</div>`:''}`
      if(!sheet.open)sheet.showModal()
    }
    function ask(heading,body,action,after,warning=false){
      confirm=after
      openSheet(heading,body,btn('dismiss','',uiText('Cancelar','Cancel'))+btn('accept','',action,action,warning?'ms-primary ms-stop':'ms-primary'))
      button('dismiss').focus()
    }
    function change(next,draft=false,issues=[]){
      const apply=async()=>{
        if(dirty()&&state.prefs.mesaAutosave)await drafts.clear()
        sheet.close()
        load(next,draft)
        if(issues.length)showIssues(issues)
      }
      if(!dirty())return apply()
      ask(uiText('Trocar de circuito?','Switch circuits?'),`<p>${uiText('As alterações que ainda não guardaste em «'+esc(title.value)+'» vão perder-se.', 'You will lose unsaved changes to “'+esc(title.value)+'”.')}</p>`,uiText('Descartar e abrir','Discard and open'),apply,true)
    }
    const archive=mesaLibrary({call,ref,openSheet,ask,btn,sheet,types,examples,sample,describe:describeHere,member:id=>team.get(id),
      insert:p=>editor.add('subcircuit',undefined,undefined,{},p),
      current:()=>({name:title.value,graph}),
      openDraft:(draft,history)=>change(history?{...item,...draft}:draft,true)
    })
    function library(){
      openSheet(uiText('Circuitos de ','Circuits in ')+project().name,(items.length?items.map((b,i)=>
        `<button class="ms-row" data-item="${i}">${icon('circuit',18)}<span>${esc(b.name)}<small>${blocks(b.graph.nodes.length)} · ${intervals[b.minutes]}</small></span>${b.id===item.id?icon('check'):''}</button>`).join(''):
        uiText('<p>Ainda não há circuitos guardados neste projeto.</p>','<p>No circuits saved in this project yet.</p>'))+
        archive.buttons()+'<div class="ms-transfer">'+btn('import','doc',uiText('Importar JSON','Import JSON'))+btn('export','download',uiText('Exportar JSON','Export JSON'))+'</div>',
        (item.id?btn('delete','trash',uiText('Apagar','Delete')):'')+btn('duplicate','copy',uiText('Duplicar','Duplicate'))+btn('new','plus',uiText('Novo','New'),'','ms-primary'))
    }
    async function importCircuit(){
      sheet.close()
      const file=await rpc('pickCircuit')
      if(!active()||!file)return
      const draft=await call('Import',{text:file.text})
      if(!active())return
      const {nodes}=draft.graph
      // Check local availability without reading file contents, starting a model or contacting a site.
      const {issues}=await call('Check',{graph:draft.graph})
      if(!active()||job)return
      const warnings=issues.length?'<div class="ms-error" role="status"><strong>'+
        uiText('A rever antes de executar','Review before running')+'</strong><ul>'+
        issues.map(i=>'<li>'+esc(i.message)+'</li>').join('')+'</ul></div>':''
      const sources=nodes.filter(n=>['file','image','site','agent','code','supervisor','approval','subcircuit','notify','library','memory','database','compare','document','wait'].includes(n.type)).map(n=>
        desc(types[n.type][0]+' · '+n.name,n.config.member?uiText('Escolhe um agente local','Choose a local team member'):n.type==='subcircuit'?n.config.name+' · '+counts(JSON.parse(n.config.design||'{"nodes":[],"edges":[]}')):Object.values(n.config).filter(Boolean).join('\n'))).join('')
      ask(uiText('Importar «'+draft.name+'»?','Import “'+draft.name+'”?'),`<p>${counts(draft.graph)}</p>
        <p>${uiText('Abre uma cópia por guardar, sem executar, agendar ou conceder acessos. Revê os blocos antes de a usar.','This opens an unsaved copy. No steps will run and no schedules or permissions will be added. Review the blocks before using the circuit.')}</p>${warnings}${sources}`,
        uiText('Abrir cópia','Open copy'),()=>change(draft,true,issues))
    }
    async function exportCircuit(){
      const data=await call('Export',{name:title.value,graph})
      if(!active())return
      const saved=await rpc('saveCircuit',{title:data.name,text:data.text})
      if(active()&&saved)notice(uiText('Circuito exportado em JSON.','Circuit exported as JSON.'))
    }
    function schedule(){
      const scheduled=!!item.minutes
      const detail=scheduled?`<p>${uiText('Próxima execução em ','Next run on ')}${esc(new Date(item.due).toLocaleString(uiLocale()))}.</p>`:''
      const paused=!scheduled&&item.suggestedMinutes?'<p><strong>'+uiText('Em pausa','Paused')+'</strong> · '+uiText('Mantivemos o intervalo anterior. A execução só recomeça depois de reveres e autorizares o horário.','Your previous interval is selected. Runs resume only after you review and approve the schedule.')+'</p>':''
      const last=item.lastAt?desc((item.lastStatus==='rejected'?labels.rejected+' · ':uiText('Última execução · ','Last run · '))+new Date(item.lastAt).toLocaleString(uiLocale()),item.last):''
      openSheet(uiText('Agendamento','Schedule'),`<p>${uiText('O Orchard tem de estar aberto e o cofre desbloqueado. A execução com a janela fechada segue a preferência das automatizações.','Keep Orchard running and the vault unlocked. To run circuits with the window closed, enable background operation in Automations.')}</p>
        ${paused}<label>${uiText('Repetir','Repeat')}<select id="ms-minutes">${Object.entries(intervals).map(([v,k])=>opt(v,k,item.minutes||item.suggestedMinutes||60)).join('')}</select></label>
        ${detail}${last}`,btn('dismiss','',uiText('Cancelar','Cancel'))+btn('applySchedule','clock',uiText('Rever horário','Review schedule'),'','ms-primary'))
    }
    async function save(){
      const name=title.value.trim()
      if(!name)return notice(uiText('Dá um nome ao circuito.','Name your circuit.'))
      await drafts.settle()
      const data=await call('Save',{...ref(),graph,name})
      if(!active())return
      item=data.item
      graph=clone(item.graph)
      title.value=item.name
      items=[item,...items.filter(x=>x.id!==item.id)]
      original=snap()
      if(state.prefs.mesaAutosave)await drafts.clear()
      notice(uiText('Circuito guardado em ','Circuit saved in ')+project().name+'.')
    }
    async function applySchedule(){
      const data={...ref(),minutes:Number(find('#ms-minutes').value),parallel}
      sheet.close()
      if(data.minutes&&!await checkBlocks({graph,automatic:true}))return
      const res=await call('Schedule',data)
      const update=b=>{
        item=b
        items=items.map(x=>x.id===item.id?item:x)
        notice(b.minutes?uiText('Agendamento ativo.','Schedule active.'):uiText('Agendamento em pausa.','Schedule paused.'))
      }
      if(res.token)ask(uiText('Autorizar agendamento?','Allow scheduled runs?'),`<pre>${esc(res.detail)}</pre>`,uiText('Autorizar','Allow'),async()=>{
        update((await call('Schedule',{...data,token:res.token})).item)
      })
      else update(res.item)
    }
    function plan(){
      openSheet(uiText('Criar com IA','Create with AI'),`<p>${uiText('Descreve as entradas, as tarefas e o resultado. O modelo local vai propor um novo circuito para reveres.','Describe the inputs, tasks and result. The local model will draft a circuit for you to review.')}</p>
        ${graph.nodes.length?btn('copilot','wand',uiText('Analisar este circuito com o copiloto','Review this circuit with Copilot'),'','ms-outline'):''}
        <label>${uiText('O que queres automatizar?','What would you like to automate?')}<textarea id="ms-request" maxlength="4000" rows="5" placeholder="${uiText('Lê o ficheiro notas.txt, pede à Rita para extrair prazos e mostra o resultado.','Read notes.txt, ask Rita to extract deadlines and show the result.')}"></textarea></label>
        <p>${uiText('O modelo recebe o pedido e os tipos de bloco da Mesa. A proposta só é executada quando o pedires.','The model receives your request and the available block types. The circuit runs only when you ask.')}</p>`,
        btn('dismiss','',uiText('Cancelar','Cancel'))+btn('generate','wand',uiText('Criar proposta','Create draft'),'','ms-primary'))
      find('#ms-request').value=request
      find('#ms-request').oninput=e=>{request=e.target.value}
      find('#ms-request').focus()
    }
    function preview(p){
      const {nodes,edges}=p.graph
      const body=nodes.map(b=>{
        const route=edges.filter(e=>e.from===b.id).map(e=>(e.port==='yes'?uiText('Sim → ','Yes → '):e.port==='no'?uiText('Não → ','No → '):'→ ')+nodes.find(n=>n.id===e.to).name)
        return `<div class="ms-row">${icon(types[b.type][1])}<span>${esc(b.name)} · ${esc(types[b.type][0])}<small>${esc(describe(b).subtitle)}</small><small>${esc(route.join(' · '))}</small></span></div>`
      }).join('')
      ask(uiText('Proposta · ','Draft · ')+p.name,body,uiText('Abrir na Mesa','Open on canvas'),()=>change(p,true))
    }
    function dropRetry(){
      if(checkpoint)call('Forget').catch(()=>{})
      checkpoint=null
    }
    // In-memory summaries only. Five manual runs, at most 1,000 characters per input/output.
    const manualRuns=[]
    function remember(e){
      const clip=s=>s?.length>1000?s.slice(0,999)+'…':s
      const trace=graph.nodes.filter(n=>run[n.id]).map(n=>{
        const entry=run[n.id]
        return {name:n.name,kind:types[n.type][0],state:entry.state,
                input:clip(entry.input),text:clip(entry.text),check:clip(entry.check)}
      })
      const mode=lastRun?.isolated?uiText('Só um bloco','One block'):lastRun?.target?uiText('Até ao bloco','To selected block'):
        lastRun?.stepwise?uiText('Passo a passo','Step by step'):lastRun?.retry?uiText('Repetição','Retry'):uiText('Execução','Run')
      manualRuns.unshift({name:title.value,mode,at:new Date().toLocaleString(uiLocale()),state:e.state,
                          error:clip(e.error),text:clip(e.text),trace})
      manualRuns.length=Math.min(5,manualRuns.length)
    }
    function runHistory(){
      const body='<p>'+uiText('As cinco últimas execuções manuais. Os excertos têm até 1 000 caracteres e desaparecem ao sair da Mesa.','Your five latest manual runs. Excerpts contain up to 1,000 characters and disappear when you leave the canvas.')+'</p>'+
        manualRuns.map((r,i)=>'<button data-m="trace" data-trace="'+i+'" class="ms-row">'+icon('clock',17)+
          '<span>'+esc(r.name)+'<small>'+esc(r.at)+' · '+r.mode+' · '+labels[r.state]+'</small></span>'+icon('chev',14)+'</button>').join('')
      openSheet(uiText('Execuções desta sessão','Runs this session'),body,
        btn('runOptions','back',uiText('Voltar','Back'))+(manualRuns.length?btn('clearRuns','trash',uiText('Limpar histórico','Clear history')):''))
    }
    function openTrace(index){
      const r=manualRuns[index]
      if(!r)return
      const body='<p>'+esc(r.at)+' · '+r.mode+' · '+labels[r.state]+'</p>'+
        (r.error?'<p class="ms-error">'+esc(r.error)+'</p>':'')+(r.text?desc(uiText('Resultado','Result'),r.text):'')+
        r.trace.map(t=>'<details class="ms-step"><summary>'+esc(t.name)+' · '+t.kind+' · '+labels[t.state]+'</summary>'+
          (t.check?'<p>'+esc(t.check)+'</p>':'')+(t.input?desc(uiText('Entrada','Input'),t.input):'')+
          (t.text!==undefined?desc(t.state==='error'?uiText('Erro','Error'):uiText('Saída','Output'),t.text):'')+'</details>').join('')
      openSheet(r.name,body,btn('runHistory','back',uiText('Voltar','Back')))
    }
    function runOptions(){
      if(!graph.nodes.length)return runHistory()
      const row=(key,symbol,label,tip)=>'<button data-m="'+key+'" class="ms-row">'+icon(symbol,19)+'<span>'+label+'<small>'+tip+'</small></span>'+icon('chev',14)+'</button>'
      openSheet(uiText('Testar o circuito','Test circuit'),
        row('copilot','wand',uiText('Copiloto','Copilot'),uiText('Analisa este desenho com o modelo local e revê sugestões.','Review this design with the local model and explore suggestions.'))+
        row('inspectPlan','search',uiText('Diagnóstico e previsão','Diagnostics & estimates'),uiText('Consulta dependências, recursos e problemas antes de executar.','See dependencies, costs and issues before running.'))+
        row('history','clock',uiText('Histórico de execuções','Run history'),uiText('Reproduz o percurso sem voltar a executar.','Replay the path without running the circuit again.'))+
        row('check','check',uiText('Verificar blocos','Check blocks'),uiText('Verifica ligações, campos, modelos e ficheiros sem abrir o conteúdo.','Check connections, fields, models and files without reading the contents.'))+
        row('samples','text',uiText('Simular com amostras','Simulate with samples'),uiText('Experimenta o percurso offline sem ler origens nem chamar modelos.','Preview the path offline without reading sources or calling models.'))+
        row('steps','play',uiText('Executar passo a passo','Run step by step'),uiText('Execução real. Confirmas cada bloco antes de avançar.','Live run. Confirm each block before moving on.'))+
        '<label class="ms-parallel"><input id="ms-parallel" type="checkbox" '+(parallel?'checked':'')+'>'+uiText('Ler origens independentes em paralelo · até três','Read independent sources in parallel · up to three')+'</label>'+
        '<label class="ms-parallel"><input id="ms-record" type="checkbox" '+(recordHistory?'checked':'')+'>'+uiText('Guardar percurso manual sem conteúdos · nesta sessão','Keep manual run paths without contents · this session')+'</label>'+
        row('runHistory','clock',uiText('Execuções desta sessão','Runs this session'),uiText('Consulta dados e motivos de interrupção até saíres da Mesa.','Review inputs, outputs and stop reasons until you close the canvas.'))+
        (checkpoint?row('retry','undo',uiText('Repetir a partir da falha','Retry from failure'),uiText('Reutiliza leituras e respostas anteriores durante 15 minutos.','Reuse earlier reads and responses for up to 15 minutes.')):''))
    }
    sheet.addEventListener('change',e=>{if(e.target.id==='ms-parallel')parallel=e.target.checked;if(e.target.id==='ms-record')recordHistory=e.target.checked})
    function samples(){
      const fields=graph.nodes.filter(n=>mesaData.sources.includes(n.type)||['library','agent'].includes(n.type)).map(n=>{
        const agent=n.type==='agent', hint=agent?uiText('Em branco, passa a entrada.','Leave blank to pass the input through.'):uiText('Texto de exemplo','Sample text')
        return '<label>'+esc(n.name)+' · '+(agent?uiText('Resposta simulada','Sample response'):types[n.type][0])+
          '<textarea rows="2" data-sample="'+esc(n.id)+'" maxlength="12000" placeholder="'+esc(hint)+'">'+esc(n.config.text??n.config.value??'')+'</textarea></label>'
      }).join('')
      openSheet(uiText('Simular com amostras','Simulate with samples'),
        '<p>'+uiText('Só para esta simulação. O circuito fica intacto. A simulação assume que as revisões passam e não concede permissões.','For this preview only. Your circuit stays unchanged. Reviews are assumed to pass and no access is granted.')+'</p>'+fields,
        btn('dismiss','',uiText('Cancelar','Cancel'))+btn('simulate','play',uiText('Simular','Simulate'),'','ms-primary'))
    }
    async function simulate(){
      const samples=Object.fromEntries([...sheet.querySelectorAll('[data-sample]')].map(e=>[e.dataset.sample,e.value]))
      let preview
      try{preview=await call('Simulate',{graph,samples})}
      catch(err){
        if(!active()||job)return
        const msg=sheet.querySelector('.ms-error')||document.createElement('p')
        msg.className='ms-error'
        msg.setAttribute('role','alert')
        msg.textContent=err.message
        const scroll=sheet.querySelector('.ms-scroll')
        scroll.prepend(msg);scroll.scrollTop=0
        return
      }
      if(!active()||job)return
      sheet.close()
      run=Object.create(null)
      for(const s of preview.trace)run[s.node]={...s,state:s.status}
      result={state:'preview',text:preview.text}
      report=true;selected=null;selection=[]
      paint();canvas.fitResults()
    }
    async function checkBlocks(data,explicit=false){
      const {issues}=await call('Check',data)
      if(!active()||job)return false
      if(!issues.length){
        if(explicit){
          run=Object.create(null)
          report=false;result=null
          notice(uiText('Verificação concluída. Não foram detetados problemas.','Checks complete. No issues detected.'))
        }
        return true
      }
      showIssues(issues)
      return false
    }
    function showIssues(issues){
      run=Object.create(null)
      for(const issue of issues)if(issue.node)run[issue.node]={state:'error',text:issue.message}
      result={state:'error',error:issues.map(i=>i.message).join('\n')}
      selected=null;selection=[];report=true
      paint();canvas.fitResults()
    }
    function singleStep(){
      const n=node(selected), merge=n.type==='merge'
      const input='<label>'+uiText('Entrada de teste','Test input')+'<textarea id="ms-single" maxlength="12000" rows="4">'+esc(run[selected]?.input||'')+'</textarea></label>'
      const other=merge?'<label>'+uiText('Segunda entrada','Second input')+'<textarea id="ms-second" maxlength="12000" rows="3"></textarea></label>':''
      ask(uiText('Só este bloco · ','Only this block · ')+n.name,
        '<p>'+uiText('O Orchard executa este bloco com o texto abaixo. Os blocos anteriores ficam de fora.','Orchard will run this block on the text below. Earlier blocks are skipped.')+'</p>'+input+other,
        uiText('Executar bloco','Run block'),()=>{
          const isolated={nodes:[n],edges:[]}
          for(const field of sheet.querySelectorAll('textarea')){
            let id='sample'+isolated.nodes.length
            while(node(id))id+='_'
            isolated.nodes.push({id,type:'text',config:{text:field.value}})
            isolated.edges.push({from:id,to:n.id,port:'out'})
          }
          return execute(n.id,{isolated})
        })
    }
    function requestStep(e){
      const n=node(e.node)
      if(!n)return call('Stop',{job})
      waiting=e
      run[e.node]={state:'waiting',input:e.input}
      selected=e.node;selection=[selected];report=false
      paint()
      const gate=(e.stepType||n.type)==='approval'
      const intro=e.signal||(gate?(e.question||n.config.question):e.nested||types[n.type][0]+' · '+describe(n).subtitle)
      const expiry=e.signal?uiText('Envia o sinal em '+e.seconds+' s para continuar.','Send the signal within '+e.seconds+' s to continue.'):
        uiText('Se não confirmares em 5 minutos, a execução para.','The run stops if you do not confirm within 5 minutes.')
      const info='<p>'+esc(intro)+'</p>'+(e.input?desc(uiText('Entrada','Input'),e.input):'')+'<p>'+expiry+'</p>'
      const heading=e.signal?uiText('Sinal manual','Manual signal'):gate?uiText('Aprovação','Approval'):uiText('Passo','Step')
      ask(heading===n.name?heading:heading+' · '+n.name,info,
        e.signal?uiText('Enviar sinal','Send signal'):gate?uiText('Aprovar e continuar','Approve and continue'):uiText('Executar passo','Run step'),async()=>{
          if(waiting!==e||e.job!==job)return
          waiting=null
          try{await call('Advance',{job,token:e.token})}
          catch(err){await call('Stop',{job:e.job});throw err}
        })
      const stop=sheet.querySelector('.ms-sheet-actions [data-m=dismiss]')
      stop.textContent=stop.title=uiText('Parar','Stop')
      stop.setAttribute('aria-label',stop.title)
    }
    async function execute(target='', {stepwise=false,retry='',isolated=null}={}){
      const data={graph:isolated||graph,target,stepwise,retry,parallel,recordHistory,circuit:item.id||''}
      if(!await checkBlocks(data))return
      const res=await call('Review',data)
      const start=async()=>{
        const reply=await call('Run',{...data,token:res.token})
        if(!active())return call('Stop',{job:reply.job})
        checkpoint=null
        lastRun={target,stepwise,retry,isolated:!!isolated}
        job=reply.job
        result={state:'running'}
        run=Object.create(null)
        const needed=new Set()
        function include(id){
          if(needed.has(id))return
          needed.add(id)
          for(const e of graph.edges)if(e.to===id)include(e.from)
        }
        if(isolated)needed.add(target)
        else if(target)include(target)
        for(const n of graph.nodes)if(!target||needed.has(n.id))run[n.id]={state:'waiting'}
        notice('')
      }
      if(res.token)return ask(uiText('Rever acessos','Review access'),`<pre>${esc(res.detail)}</pre>`,uiText('Autorizar uma vez','Allow once'),start)
      return start()
    }
    async function event(e){
      if(!active())return
      if(e.state==='scheduled'){
        if(e.pid!==projectId)return
        if(automatic){job='';automatic=false;paint()}
        const s=await call('List')
        if(!active())return
        items=s.items
        const fresh=items.find(b=>b.id===item.id)
        if(fresh&&(item.revision===fresh.revision||
          (item.name===fresh.name&&JSON.stringify(item.graph)===JSON.stringify(fresh.graph))))item=fresh
        notice(e.error||uiText('Agendamento atualizado. Consulta o relógio para ver o resultado.','Schedule updated. Select the clock to see the result.'))
        return paint()
      }
      if(e.state==='starting'&&e.pid===projectId){
        if(sheet.open&&!find('#ms-caption')){
          if(team.protectDraft(true))confirm=null
        }
        if(sheet.open&&!find('#ms-caption,.mt-running')){
          if(find('#ms-request'))request=find('#ms-request').value
          sheet.close()
          confirm=null
          notice(uiText('Iniciou-se uma execução agendada. Podes pará-la e voltar ao pedido.','A scheduled run has started. You can stop it and return to your request.'))
        }
        automatic=true;job=e.job;return paint()
      }
      if(!job||e.job!==job)return
      if(e.state==='waiting')return requestStep(e)
      if(e.state==='node'){
        run[e.node]={...run[e.node],state:e.nested?'running':e.status,check:e.check,dataType:e.dataType,port:e.port,nested:e.nested,...(e.input!==undefined?{input:e.input}:{}),...(e.text!==undefined?{text:e.text}:{})}
        return paint()
      }
      if(waiting){waiting=null;confirm=null;sheet.close()}
      job=''
      if(result?.copilot){
        result=null
        if(e.state!=='stopped')copilot.answer(e.plan,e.error)
      }else if(result?.plan){
        result=null
        if(e.plan){request='';preview(e.plan)}
        else if(e.state==='error')notice(e.error+uiText(' Volta a «Criar com IA» para ajustar o pedido.',' Return to Create with AI to adjust your request.'))
      }else{
        if(e.deliveries)notice(uiText('Entregas na Caixa · ','New inbox items · ')+e.deliveries)
        if(e.rejected)e={...e,state:'rejected'}
        result=e
        if(e.retry&&!lastRun?.isolated)checkpoint={job:e.job,node:e.node,target:lastRun?.target,stepwise:lastRun?.stepwise}
        // A faster source may have completed before an earlier branch failed.
        for(const id of e.finishedReads||[])if(run[id]?.state==='running')run[id].state='done'
        if((e.state==='error'||e.rejected)&&e.node)run[e.node]={...run[e.node],state:e.state,text:e.error}
        if(e.state!=='done')for(const s of Object.values(run))if(['running','waiting'].includes(s.state))s.state='stopped'
        remember(e)
        selected=null;selection=[]
        report=true
      }
      paint()
      canvas.fitResults()
    }

    function close(){
      drafts.destroy()
      call('Forget').catch(()=>{})
      if(job&&!automatic)call('Stop',{job}).catch(()=>{})
      clearTimeout(noticeTimer)
      manualRuns.length=0
      if(sheet.open)sheet.close()
      canvas.destroy()
      root.close()
      root.remove()
      session=null
    }
    function exit(){
      if(locked())return notice(uiText('Para a execução antes de sair da Mesa.','Stop the run before leaving the canvas.'))
      if(!dirty())return close()
      if(drafts.exit())return
      ask(uiText('Sair sem guardar?','Leave without saving?'),uiText('<p>Ao sair vais perder as alterações deste circuito.</p>','<p>You will lose unsaved changes to this circuit.</p>'),uiText('Descartar e sair','Discard and leave'),close,true)
    }
    async function performAction(key,el){
      if(pending)return
      if(key==='stopSchedule'){
        if(automatic&&job)await call('Stop',{job}).catch(err=>notice(err.message))
        return
      }
      if(job&&!(waiting&&key==='accept')&&!['dismiss','run','hide','report','fit','plus','minus','focus'].includes(key))return
      if(!locked()&&key==='insertTemplate')return archive.insert()
      if(!locked()&&key==='inspectFocus')return inspect.focus(el)
      if(!locked()&&Object.hasOwn(team.sync,key))return team.sync[key](el)
      if(!locked()&&Object.hasOwn(records.sync,key))return records.sync[key](el)
      if(!locked()&&Object.hasOwn(editor.commands,key))return editor.commands[key](el)
      switch(key){
        case 'teamLinks':return editTeamLinks()
        case 'back':return exit()
        case 'autosave':return drafts.togglePref()
        case 'fit':return canvas.fit()
        case 'arrange':return arrange()
        case 'plus':return canvas.zoom(1.2)
        case 'minus':return canvas.zoom(1/1.2)
        case 'undo':return restore(undo,redo)
        case 'redo':return restore(redo,undo)
        case 'add':return editor.add(el.dataset.block)
        case 'removeSelection':return editor.commands.remove()
        case 'hideSelection':return select(null)
        case 'expand':
          side.classList.toggle('ms-wide')
          el.title=side.classList.contains('ms-wide')?uiText('Reduzir painel','Narrow panel'):uiText('Alargar painel','Widen panel')
          el.setAttribute('aria-label',el.title)
          if(selected)canvas.reveal(selected)
          return
        case 'focus':return select(el.dataset.focusNode)
        case 'hide':return select(null)
        case 'report':
          if(!result||result.plan)return
          report=!report;selected=null;selection=[];paint();return
        case 'new':return change({name:uiText('Novo circuito','New circuit'),graph:{nodes:[],edges:[]}})
        case 'duplicate':return change({name:(uiText('Cópia de ','Copy of ')+title.value).slice(0,80),graph:clone(graph)},true)
        case 'library':return library()
        case 'export':return ask(uiText('Exportar «'+title.value+'»?','Export “'+title.value+'”?'),
          uiText('<p>O JSON contém o desenho atual em texto simples, mesmo com o cofre ativo. Confirma os textos, instruções, modelos, caminhos e endereços antes de partilhar.</p><p>As permissões, os agendamentos e os resultados ficam de fora.</p>','<p>The JSON file contains your current circuit in plain text, even when the vault is enabled. Review all text, instructions, models, paths and URLs before sharing.</p><p>Permissions, schedules and results are excluded.</p>'),
          uiText('Escolher destino','Choose destination'),exportCircuit)
        case 'item':return change(items[Number(el.dataset.item)])
        case 'examples':return openSheet(uiText('Começar com um exemplo','Start with an example'),examples.map(([name,detail,t],i)=>
          `<button data-example="${i}" class="ms-row">${icon(types[t[1]][1],19)}<span>${esc(name)}<small>${esc(detail)}</small></span>${icon('chev',14)}</button>`).join(''))
        case 'example':return change(sample(Number(el.dataset.example)))
        case 'copilot':return copilot.open()
        case 'copilotFocus':return copilot.focus(el)
        case 'copilotApply':return copilot.apply()
        case 'plan':return plan()
        case 'help':return openSheet(uiText('Como usar a Mesa','How to use the canvas'),
          `<p><b>${uiText('1. Monta.','1. Build.')}</b>${uiText(' Clica num bloco ou arrasta-o. Seleciona-o para mudar o nome e as opções.',' Click or drag a block to add it. Select it to change its name and settings.')}</p>
          <p><b>${uiText('2. Liga.','2. Connect.')}</b>${uiText(' Arrasta de uma saída até uma entrada ou clica nas duas portas. Usa + para inserir um bloco no cabo ou × para o desligar. Usa «Juntar» para combinar entradas.',' Drag from an output to an input or click both ports. Click + on a wire to insert a block or × to disconnect it. Use Merge to combine inputs.')}</p>
          <p><b>${uiText('3. Experimenta.','3. Test.')}</b>${uiText(' «Testar até aqui» executa o bloco selecionado e os anteriores. «Executar» percorre o circuito. Clica em cada passo para ver os dados.',' “Test to here” runs the selected block and its inputs. “Run” executes the entire circuit. Click a step to inspect its data.')}</p>
          <p>${uiText('Em «Testar», podes verificar campos, simular dados ou confirmar cada passo. Usa o bloco Aprovação para exigir uma decisão humana. O Supervisor verifica o texto com um modelo local.','Use Test to verify fields, simulate inputs or confirm each step. An Approval block requires a human decision. A Supervisor checks text using a local model.')}</p>
          <p><b>${uiText('Equipa','Team')}</b>${uiText(' permite criar agentes reutilizáveis. Arrasta um agente para o desenho ou escolhe vários por ordem para criar um circuito. Ao importar JSON, volta a escolher cada agente.',' lets you create reusable agents. Drag an agent onto the canvas or pick several in order to build a circuit. After importing JSON, choose each team member again.')}</p>
          <p><b>${uiText('4. Guarda.','4. Save.')}</b>${uiText(' Abre os teus circuitos no menu «Mesa de agentes». Para repetir um circuito, usa o relógio.',' Open your circuits from the Agent Canvas menu. Click the clock to schedule recurring runs.')}</p>
          <p>${uiText('Abre Cabos para ver os tipos de dados. A Caixa contém documentos e avisos. Em Dados podes consultar ou eliminar os valores que os circuitos guardaram neste projeto.','Open Wires to see data types. The Inbox contains documents and alerts. In Data you can inspect or remove values saved by circuits in this project.')}</p>
          <p>${uiText('Em Simples, escolhe a entrada e os passos seguintes. Em Avançado, larga um cabo no vazio para ver blocos compatíveis. Usa ⌘/Ctrl K para procurar.','In Simple, choose an input and the next steps. In Advanced, drop a wire on empty space to see compatible blocks. Use ⌘/Ctrl K to search.')}</p>
          <p>${uiText('Com Shift, clica ou arrasta para selecionar vários blocos. Usa ⌘/Ctrl C, V, D ou G para copiar, colar, duplicar ou agrupar. Alt desliga o alinhamento durante o arrasto.','Shift-click or Shift-drag to select several blocks. Use ⌘/Ctrl C, V, D or G to copy, paste, duplicate or group. Hold Alt while dragging to bypass snapping.')}</p>
          <p>${uiText('Arrasta o fundo para navegar. Usa a roda para ampliar e 0 para enquadrar. Com o bloco focado, usa as setas para mover e Enter para editar.','Drag the background to pan. Use the wheel to zoom and 0 to fit the circuit. Focus a block and press the arrow keys to move it or Enter to edit.')}</p>`)
        case 'runOptions':return runOptions()
        case 'runHistory':return runHistory()
        case 'trace':return openTrace(Number(el.dataset.trace))
        case 'clearRuns':
          manualRuns.length=0;dropRetry();result=null;run=Object.create(null);report=false
          sheet.close();sheet.replaceChildren();paint();return
        case 'samples':return samples()
        case 'single':return singleStep()
        case 'dismiss':
          sheet.close();confirm=null
          if(waiting){waiting=null;return call('Stop',{job})}
          return
        case 'delete':return ask(uiText('Apagar circuito?','Delete circuit?'),`<p>${uiText('O circuito «'+esc(item.name)+'», as versões anteriores e o agendamento serão removidos deste projeto.', 'This will remove “'+esc(item.name)+'”, its previous versions and its schedule from this project.')}</p>`,uiText('Apagar','Delete'),async()=>{
          await drafts.settle()
          await call('Delete',ref())
          items=items.filter(x=>x.id!==item.id)
          load(items[0]||sample(0))
          if(state.prefs.mesaAutosave)await drafts.deleted()
        },true)
        case 'schedule':
          if(!item.id||dirty())return notice(uiText('Guarda o circuito antes de o agendar.','Save the circuit before scheduling it.'))
          return schedule()
        case 'save':if(item.minutes&&dirty()&&mesaExecutionKey(graph)!==mesaExecutionKey(item.graph))return ask(uiText('Guardar e pausar?','Save and pause?'),`<p>${uiText('Guardar esta alteração vai pausar o agendamento e limpar o último resultado. Volta a autorizá-lo no relógio.','Saving this change will pause the schedule and clear the latest result. Use the clock to authorize it again.')}</p>`,uiText('Guardar e pausar','Save and pause'),save)
      }
      pending=true
      paint()
      try{
        if(Object.hasOwn(team.async,key))return await team.async[key](el)
        if(Object.hasOwn(records.async,key))return await records.async[key](el)
        if(Object.hasOwn(drafts.commands,key))return await drafts.commands[key]()
        switch(key){
          case 'linkApply':return await applyTeamLinks()
          case 'simple':case 'advanced':
            await prefs({mesaGuided:key==='simple'})
            editor.resetBranch()
            return
          case 'check':sheet.close();return await checkBlocks({graph},true)
          case 'simulate':return await simulate()
          case 'steps':sheet.close();return await execute('',{stepwise:true})
          case 'retry':
            if(checkpoint){
              sheet.close()
              return await execute(checkpoint.target,{retry:checkpoint.job,stepwise:checkpoint.stepwise})
            }
            return
          case 'copilotAsk':return await copilot.ask()
          case 'copilotChange':return await copilot.preview(el)
          case 'history':return await playback.open()
          case 'inspectPlan':return await inspect.open()
          case 'browseLibrary':case 'chooseDesign':case 'renameTemplate':case 'duplicateTemplate':case 'openExample':
          case 'clearVersions':case 'templates':case 'versions':case 'useTemplate':case 'removeTemplate':
          case 'createTemplate':case 'saveTemplate':case 'restoreDraft':
            return await archive.act(key,el)
          case 'import':return await importCircuit()
          case 'accept':{
            const next=confirm
            confirm=null;sheet.close()
            return await next?.()
          }
          case 'generate':{
            const description=find('#ms-request').value.trim()
            if(!description){find('#ms-request').focus();return}
            sheet.close()
            dropRetry()
            request=description
            notice('')
            const data=await call('Plan',{description,graph})
            if(!active())return call('Stop',{job:data.job})
            job=data.job
            run=Object.create(null)
            result={state:'running',plan:true}
            return
          }
          case 'save':return await save()
          case 'applySchedule':return await applySchedule()
          case 'test':return await execute(selected)
          case 'run':
            if(job)return await call('Stop',{job})
            return await execute()
        }
      }finally{pending=false;paint()}
    }
    const act=(key,el)=>performAction(key,el).catch(err=>{
      if(!active())return
      if(sheet.open)sheet.close()
      notice(err.message)
    })
    root.addEventListener('click',e=>{
      const b=e.target.closest('button')
      if(!b||b.disabled||(!e.isTrusted&&!window.webkit?.messageHandlers?.test))return
      const d=b.dataset
      const key=d.m||(d.block?'add':d.example?'example':d.item?'item':d.focusNode?'focus':'')
      if(key)act(key,b)
    })
    root.addEventListener('dragstart',e=>{
      const b=e.target.closest('[data-block]')
      if(b&&!locked()){
        e.dataTransfer.effectAllowed='copy'
        e.dataTransfer.setData('application/x-orchard-block',b.dataset.block)
      }
    })
    root.addEventListener('beforeinput',e=>{
      if(e.target===title&&!locked())before('title',true)
    })
    let lastTitle=''
    title.addEventListener('focus',()=>{lastTitle=title.value})
    root.addEventListener('input',e=>{
      if(locked())return
      const key=e.target.dataset.field, n=node(selected)
      if(e.target===title){
        if(editKey!=='title'){
          const current=title.value
          title.value=lastTitle;before('title',true);title.value=current
        }
      }else if(key&&n){
        before(selected+':'+key,key==='name')
        if(key==='name')n.name=e.target.value
        else n.config[key]=e.target.value
        if(key!=='name')find('#ms-io')?.replaceChildren()
        if(n.type==='condition'&&key==='op'&&reportOps.includes(n.config.op))n.config.contains=''
        if(['op','mode'].includes(key)&&(Object.hasOwn(mesaData.types,n.type)||n.type==='condition')){
          paint()
          side.querySelector('[data-field="'+key+'"]')?.focus()
          return
        }
      }else return
      paint(false)
    })
    root.addEventListener('focusout',()=>{editKey=''})
    root.addEventListener('keydown',e=>{
      if(sheet.open)return
      const editing=e.target.matches('input,textarea,select')
      if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='s'){
        e.preventDefault()
        if(!button('save').disabled)act('save')
      }else if(!editing&&(e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='z'){
        e.preventDefault();act(e.shiftKey?'redo':'undo')
      }else if(!editing&&(e.metaKey||e.ctrlKey)&&Object.hasOwn(editor.shortcuts,e.key.toLowerCase())){
        e.preventDefault();act(editor.shortcuts[e.key.toLowerCase()])
      }else if(!editing&&selection.length&&['Delete','Backspace'].includes(e.key)){
        e.preventDefault();act('remove')
      }else if(!editing&&e.key==='0')canvas.fit()
      else if(e.key==='Escape'){
        e.preventDefault()
        if(selection.length||report)select(null)
        else exit()
      }
    })
    sheet.addEventListener('cancel',e=>{e.preventDefault();act('dismiss')})
    root.addEventListener('cancel',e=>{if(e.target===root){e.preventDefault();exit()}})
    async function start(target){
      root.showModal()
      paint()
      try{
        const [saved,status]=await Promise.all([call('List'),call('Status'),team.refresh()])
        if(!active())return
        items=saved.items
        job=status.job;automatic=!!job
        const inbox=target?.intent==='inbox'
        const choice=target&&!inbox?items.find(row=>row.id===target.id&&row.revision===target.revision):items[0]
        if(target&&((!inbox&&!choice)||target.pid!==projectId))throw Error(uiText('O circuito mudou. Volta a abri-lo.','This circuit changed. Open it again.'))
        load(choice||sample(0))
        find('.mc-board').focus()
        await drafts.check(!target&&!job).catch(noticeError)
        pending=false
        paint()
        if(!active())return
        if(!locked()&&inbox)await act('inbox')
        if(!locked()&&target?.intent==='schedule')schedule()
        if(!locked()&&target?.intent==='run')await act('run')
      }catch(e){if(active()){close();showToast(e.message)}}
    }
    return {start,close,event,notice,updateInbox}
  }
  return {
    active:()=>!!session,
    open(target){
      if(session)return
      if(busy||sending||mic)return showToast(uiText('Termina primeiro a tarefa em curso.','Finish the current task first.'))
      session=create()
      return session.start(target)
    },
    close:()=>session?.close(),
    updateInbox:()=>session?.updateInbox(),
    event:e=>session?.event(e).catch(err=>session?.notice(err.message))
  }
})()
