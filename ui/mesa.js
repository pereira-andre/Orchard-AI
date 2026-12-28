'use strict'

// A Mesa partilha o projeto e os modelos com a conversa, nunca o histórico.
const mesa=(()=>{
  let session=null
  const types={
    text:['Texto','text','#c48a36',{text:''}],
    project:['Projeto','folder','#c48a36',{}],
    file:['Ficheiro','doc','#c48a36',{path:''}],
    site:['Site','globe','#c48a36',{url:''}],
    agent:['Agente','brain','#9374cd',{role:'Resume os pontos principais em três frases.',model:''}],
    fn:['Função','function','#558abe',{op:'trim'}],
    code:['Código','code','#558abe',{expr:'text.strip().upper()'}],
    condition:['Condição','branch','#558abe',{contains:''}],
    merge:['Juntar','n8n','#558abe',{}],
    output:['Resultado','check','#3f996a',{}]
  }
  const ops={trim:'Aparar espaços',upper:'Maiúsculas',lower:'Minúsculas',sort:'Ordenar linhas',unique:'Remover linhas repetidas',count:'Contar palavras',lines:'Contar linhas',first:'Primeira linha'}
  const intervals={0:'Sem agendamento',60:'De hora a hora',360:'A cada 6 horas',1440:'A cada 24 horas'}
  const examples=[
    ['Notas da reunião','A Clara transforma apontamentos em tarefas.',['text','agent','output']],
    ['Triagem de pedidos','Separa os pedidos urgentes dos restantes.',['text','condition','output','output']],
    ['Vigiar uma página','Lê uma página pública e destaca os pontos importantes.',['site','agent','output']],
    ['Organizar texto','Elimina repetições, ordena e formata uma lista.',['text','fn','fn','code','output']],
    ['Revisão por dois agentes','A Inês identifica a pessoa e o Luís procura o prazo.',['text','agent','agent','merge','output']]
  ]
  function sample(i){
    const labels=[
      ['Apontamentos','Clara','Próximos passos'],
      ['Pedido recebido','É urgente?','Prioridade alta','Fila normal'],
      ['Página pública','Duarte','Boletim'],
      ['Lista de compras','Sem repetições','Ordem alfabética','Formatar','Lista final'],
      ['Pedido','Inês','Luís','Combinar','Conclusão']
    ][i]
    const options=[
      [{text:'A Marta envia o orçamento até sexta. O Tiago confirma a sala amanhã. A Ana apresenta a proposta na terça-feira.'},{role:'Extrai as tarefas. Indica o responsável e o prazo de cada uma. Escreve «por definir» se faltar algum dado. Responde em lista e não inventes dados.'}],
      [{text:'Urgente! Confirmar entrega antes das 16h.'},{contains:'urgente'}],
      [{url:'https://example.com/'},{role:'Identifica o assunto e resume as novidades visíveis nesta página. Se não houver novidades, diz isso.'}],
      [{text:'peras\nmaçãs\nperas\nbananas'},{op:'unique'},{op:'sort'},{expr:'text.title()'}],
      [{text:'A Rita envia o novo orçamento na sexta-feira.'},{role:'Identifica a pessoa responsável pelo orçamento. Responde só com o nome.'},
       {role:'Indica apenas o dia da semana previsto para enviar o orçamento.'}]
    ][i]
    const nodes=examples[i][2].map((type,n)=>({id:'b'+n,type,name:labels[n],config:{...types[type][3],...options[n]},
      x:(i===4?[0,1,1,2,3][n]:i===1?Math.min(2,n):n)*282,
      y:i===4?[0,-72,72,0,0][n]:i===1&&n>=2?(n===2?-86:86):0}))
    const links=i===4?[[0,1],[0,2],[1,3],[2,3],[3,4]]:
      i===1?[[0,1],[1,2,'yes'],[1,3,'no']]:nodes.slice(1).map((_,n)=>[n,n+1])
    const edges=links.map(([from,to,port='out'])=>({from:'b'+from,to:'b'+to,port}))
    return {name:examples[i][0],graph:{nodes,edges}}
  }
  const labels={done:'Concluído',skipped:'Ramo ignorado',error:'Erro',waiting:'Em espera',running:'A executar…',stopped:'Interrompido'}
  const clone=data=>JSON.parse(JSON.stringify(data))
  const btn=(act,symbol,label,title=label,cls='')=>`<button type="button" class="${cls}" data-m="${act}" aria-label="${esc(title||label)}" title="${esc(title||label)}">${symbol?icon(symbol,17):''}${label?`<span>${esc(label)}</span>`:''}</button>`
  const opt=(value,name,selected)=>`<option value="${esc(value)}" ${value===String(selected)?'selected':''}>${esc(name)}</option>`
  const desc=(type,body)=>`<div class="ms-small">${esc(type)}</div><pre>${esc(body||'Sem conteúdo')}</pre>`
  function describe(node){
    const [label,symbol,color]=types[node.type], c=node.config
    const subtitle={
      text:c.text||'Escreve a entrada',file:c.path||'Escolhe o caminho',site:c.url||'Página HTTPS',
      project:project().name,agent:c.role||'Define a função',fn:ops[c.op],code:c.expr,
      condition:c.contains?'Contém «'+c.contains+'»':'Sim ou não',merge:'Por ordem de ligação',output:'Mostrar na Mesa'
    }[node.type]
    return {label,color,icon:icon(symbol,17),subtitle}
  }
  function palette(){
    return [['Entradas',['text','project','file','site']],['Processamento',['agent','fn','code','condition','merge']],['Saída',['output']]]
      .map(([group,list])=>`<div class="ms-group"><div class="ms-small">${group}</div>${list.map(k=>{
        const [name,symbol,color]=types[k]
        return `<button type="button" data-block="${k}" draggable="true" style="--mc-color:${color}" title="Clica ou arrasta para adicionar"><i>${icon(symbol,16)}</i>${name}${icon('plus',14)}</button>`
      }).join('')}</div>`).join('')
  }
  function markup(){
    return `<div class="ms-bar ${state.platform==='desktop'?'ms-pc':''}">
      ${btn('back','back','','Voltar à conversa')}
      <button data-m="library" id="ms-library" title="Os meus circuitos">${icon('circuit',21)}<span>Mesa de agentes<small>${esc(project().name)}</small></span>${icon('down',14)}</button>
      <span class="ms-divider"></span><input id="ms-title" aria-label="Nome do circuito" title="Mudar o nome do circuito" maxlength="80">
      <span id="ms-edited" hidden title="Alterações por guardar"></span>
      <div class="ms-spacer dragbar"></div>
      ${btn('schedule','clock','','Agendar e consultar o último resultado')}
      ${btn('save','save','Guardar','Guardar circuito','ms-label')}
      ${btn('plan','wand','Criar com IA','Desenhar um circuito com o modelo local','ms-outline')}
      <button id="ms-run" data-m="run" class="ms-primary"></button>
    </div>
    <div class="ms-main">
      <div class="ms-palette">
        <div class="ms-tools">${btn('new','plus','Novo circuito','','ms-outline')}</div>
        <div class="ms-blocks">${palette()}</div>
        <div class="ms-examples">${btn('examples','book','Exemplos')}${btn('help','bulb','Como usar')}</div>
      </div>
      <div class="ms-area">
        <div id="ms-host"></div>
        <div id="ms-empty" hidden><div>${icon('circuit',33)}</div><strong>O que vamos montar?</strong>
          <p>Arrasta um bloco para aqui ou escolhe um exemplo.</p>
          ${btn('examples','book','Ver exemplos','','ms-outline')} ${btn('plan','wand','Criar com IA','','ms-outline')}</div>
        <div id="ms-hint">Liga uma saída a uma entrada com dois cliques ou arrasta o cabo.</div>
        <div class="ms-controls">
          <div class="ms-dock">${btn('undo','undo','','Desfazer')}${btn('redo','undo','','Refazer')}<span class="ms-divider"></span>
          ${btn('minus','','−','Reduzir')}<button id="ms-scale" data-m="fit" title="Ajustar à janela">100%</button>${btn('plus','plus','','Ampliar')}${btn('fit','frame','','Ajustar à janela')}${btn('arrange','circuit','','Organizar blocos')}</div>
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
    root.setAttribute('aria-label','Mesa de agentes')
    root.innerHTML=markup()
    document.body.append(root)
    const find=sel=>root.querySelector(sel), button=key=>find('[data-m="'+key+'"]')
    const side=find('#ms-side'), title=find('#ms-title'), sheet=find('#ms-sheet'), projectId=pid
    let items=[], item={}, graph={nodes:[],edges:[]}, selected=null, report=false
    let job='', pending=true, automatic=false, noticeTimer, original='', request=''
    let undo=[], redo=[], editKey='', run=Object.create(null), result=null, confirm=null
    const locked=()=>pending||!!job
    const active=()=>root.open
    const snap=()=>JSON.stringify({name:title.value,graph})
    const dirty=()=>original!==snap()
    const node=id=>graph.nodes.find(n=>n.id===id)
    const call=(op,data={})=>rpc('mesa'+op,{pid:projectId,...data})
    const ref=()=>({circuit:item.id||'',revision:item.revision||''})
    const canvas=mesaCanvas(find('#ms-host'),{
      describe,locked,select,connect,error:notice,drop:add,
      zoomed:v=>{find('#ms-scale').textContent=Math.round(100*v)+'%'},
      move:(id,x,y)=>{if(!locked()&&node(id)){before();Object.assign(node(id),{x,y});paint()}},
      removeEdge:index=>{if(!locked()){before();graph.edges.splice(index,1);paint()}},
      edit:id=>{select(id);find('[data-field="name"]')?.select()}
    })
    function notice(msg){
      const area=find('#ms-notice')
      area.textContent=msg
      area.hidden=!msg
      clearTimeout(noticeTimer)
      if(msg)noticeTimer=setTimeout(()=>{area.hidden=true},5500)
    }
    function before(key=''){
      if(!key||editKey!==key){
        undo.push(snap())
        if(undo.length>60)undo.shift()
        redo=[]
      }
      editKey=key
      run=Object.create(null)
      result=null
      report=false
    }
    function restore(from,to){
      if(!from.length||locked())return
      to.push(snap())
      const prev=JSON.parse(from.pop())
      title.value=prev.name
      graph=prev.graph
      editKey=''
      run=Object.create(null)
      result=null
      report=false
      if(!node(selected))selected=null
      paint()
    }
    function load(next,draft=false){
      item=next
      graph=clone(item.graph)
      title.value=item.name
      original=draft?'':snap()
      selected=null;report=false;editKey=''
      undo=[];redo=[];result=null;run=Object.create(null)
      notice('')
      paint()
      canvas.fit()
    }
    function select(id){
      selected=id
      report=false
      editKey=''
      const was=side.hidden
      paint()
      if(was!==side.hidden)canvas.fit()
    }
    function add(type,x,y){
      if(locked()||!Object.hasOwn(types,type))return
      if(graph.nodes.length>=32)return notice('O circuito já tem 32 blocos.')
      if(x===undefined){
        const p=canvas.center()
        const prev=node(selected)||graph.nodes.at(-1)
        const source=['text','file','site','project'].includes(type)
        x=!prev?p.x:source?Math.min(...graph.nodes.map(n=>n.x)):prev.x+(prev.type==='output'?0:282)
        y=!prev?p.y:prev.y
        while(graph.nodes.some(n=>Math.abs(n.x-x)<228&&Math.abs(n.y-y)<116))y+=136
      }
      const [name,,,cfg]=types[type],id='m'+crypto.getRandomValues(new Uint32Array(2)).join('')
      before()
      graph.nodes.push({id,type,name,config:{...cfg},x,y})
      select(id);canvas.fit()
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
      before()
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
      if(graph.edges.length>=64)return notice('O circuito já tem 64 ligações.')
      if(graph.edges.some(e=>e.from===from&&e.port===port&&e.to===to))return notice('Essa ligação já existe.')
      if(node(to).type!=='merge'&&graph.edges.some(e=>e.to===to))return notice('A entrada já está ligada. Usa «Juntar» para combinar dados.')
      const visited=new Set()
      function reaches(id){
        if(visited.has(id))return false
        visited.add(id)
        return id===from||graph.edges.some(e=>e.from===id&&reaches(e.to))
      }
      if(reaches(to))return notice('Esta ligação criaria um ciclo. Escolhe outra entrada.')
      before()
      graph.edges.push({from,to,port})
      paint()
    }
    function remove(){
      if(locked()||!selected)return
      before()
      graph.nodes=graph.nodes.filter(n=>n.id!==selected)
      graph.edges=graph.edges.filter(e=>e.from!==selected&&e.to!==selected)
      select(null)
    }

    function fields(n){
      const c=n.config
      const input=(key,label,max,placeholder='',rows=0)=>`<label>${label}${rows?
        `<textarea rows="${rows}" data-field="${key}" maxlength="${max}" placeholder="${esc(placeholder)}">${esc(c[key])}</textarea>`:
        `<input data-field="${key}" maxlength="${max}" placeholder="${esc(placeholder)}" value="${esc(key==='name'?n.name:c[key])}">`}</label>`
      const tip=s=>`<p>${esc(s)}</p>`
      const body=()=>{
        switch(n.type){
          case 'text':return input('text','Texto de entrada',12000,'Escreve ou cola um texto…',7)
          case 'project':return tip('Passa o nome e as instruções de «'+project().name+'». Os ficheiros e as conversas ficam de fora.')
          case 'file':return input('path','Caminho no projeto',1024,'notas/reuniao.txt')+tip(project().folder?
            'Pasta autorizada · '+project().folder+' · Lê um excerto de texto.':'Associa uma pasta ao projeto antes de ler ficheiros.')
          case 'site':return input('url','Página pública',2048,'https://…')+tip('Lê texto de uma página HTTPS pública. Só contacta o site depois de autorizares.')
          case 'agent':{
            const ids=state.models.slice()
            if(c.model&&!ids.includes(c.model))ids.push(c.model)
            return input('role','Função do agente',2000,'O que deve fazer com a entrada?',5)+
              `<label>Modelo local<select data-field="model">${opt('',state.models.length?'Atual · '+modelLabel(state.prefs.model):'Sem modelo instalado',c.model)}${ids.map(m=>opt(m,modelLabel(m)+(state.models.includes(m)?'':' · indisponível'),c.model)).join('')}</select></label>`+
              tip('Só recebe a função e a entrada deste bloco, até 12 000 caracteres.')
          }
          case 'fn':return `<label>Operação<select data-field="op">${Object.entries(ops).map(([v,name])=>opt(v,name,c.op)).join('')}</select></label>`
          case 'code':return input('expr','Expressão de texto',2000,'text.strip().upper()',4)+tip("Usa text com strip, upper, lower, title ou replace. Exemplo: text.replace('a', 'b'). Sem acesso ao sistema.")
          case 'condition':return input('contains','A entrada contém',250,'Palavra ou frase')+tip('Se encontrar o texto, segue por Sim. Caso contrário, por Não. Ignora maiúsculas e minúsculas.')
          case 'merge':return tip('Junta as entradas por ordem de ligação e separa-as por uma linha vazia. Liga pelo menos duas.')
          case 'output':return tip('Mostra o texto recebido no fim do circuito. Podes ter várias saídas.')
        }
      }
      return input('name',n.type==='agent'?'Nome do agente':'Nome do bloco',80)+body()
    }
    function inspector(){
      const n=node(selected)
      side.hidden=!report&&!n
      const head=(symbol,name)=>`<div class="ms-heading">${icon(symbol,18)}<strong>${esc(name)}</strong>${btn('hide','x','','Fechar painel')}</div>`
      if(report){
        side.innerHTML=head('circuit','Execução')+`<div class="ms-scroll">
        ${result?.error?`<div class="ms-error">${esc(result.error)}</div>`:''}
        ${result?.state==='done'?desc('Resultado',result.text||'Nenhum ramo produziu uma saída.') : ''}
        <div class="ms-small">Passos</div>${graph.nodes.filter(b=>run[b.id]).map(b=>
          `<button data-focus-node="${esc(b.id)}">${icon(types[b.type][1],16)}<span>${esc(b.name)}</span><small>${labels[run[b.id].state]}</small></button>`).join('')}</div>`
      }else if(n){
        const r=run[n.id], [label,symbol]=types[n.type]
        side.innerHTML=head(symbol,label)+`<div class="ms-scroll">
          <fieldset ${locked()?'disabled':''}>${fields(n)}</fieldset>
          <div class="ms-actions">${btn('test','play','Testar até aqui','Executar este bloco e as suas entradas','ms-outline')}${btn('remove','trash','','Remover bloco')}</div>
          <div id="ms-io">${r?`<div class="ms-state">${labels[r.state]}</div>${r.input?desc('Entrada',r.input):''}${r.text!==undefined?desc('Saída',r.text):''}`:''}</div>
          </div>`
        button('test').disabled=button('remove').disabled=locked()
      }else side.replaceChildren()
    }
    function paint(updateSide=true){
      if(!root.open)return
      const block=locked(), unsaved=dirty()
      title.disabled=block
      find('#ms-edited').hidden=!unsaved
      for(const b of root.querySelectorAll('.ms-bar [data-m],.ms-palette button,#ms-empty button')){
        b.disabled=block
      }
      button('arrange').disabled=block||graph.nodes.length<2
      button('undo').disabled=block||!undo.length
      button('redo').disabled=block||!redo.length
      button('save').disabled=block||(!unsaved&&!!item.id)
      button('schedule').classList.toggle('ms-on',!!item.minutes)
      button('schedule').title=item.minutes?intervals[item.minutes]:'Agendar e consultar o último resultado'
      const runBtn=button('run')
      runBtn.disabled=pending||(!job&&!graph.nodes.length)
      runBtn.classList.toggle('ms-stop',!!job)
      runBtn.innerHTML=job?icon('stop',15)+'Parar':icon('play',16)+'Executar'
      const status=find('#ms-status')
      status.disabled=!result&&!job
      status.textContent=automatic?'Execução agendada':job?(result?.plan?'A desenhar…':'A executar…'):
        result?labels[result.state]+' · Ver passos':graph.nodes.length+' blocos  ·  '+graph.edges.length+' ligações'
      status.classList.toggle('ms-on',!!result)
      find('#ms-hint').hidden=!!(result||job||!graph.nodes.length||selected||item.id)
      find('#ms-empty').hidden=!!graph.nodes.length
      if(updateSide)inspector()
      canvas.render(graph,selected,run)
    }
    function openSheet(heading,body,actions=''){
      sheet.innerHTML=`<div class="ms-heading"><strong>${esc(heading)}</strong>${btn('dismiss','x','','Fechar')}</div><div class="ms-scroll">${body}</div>${actions?`<div class="ms-sheet-actions">${actions}</div>`:''}`
      if(!sheet.open)sheet.showModal()
    }
    function ask(heading,body,action,after,warning=false){
      confirm=after
      openSheet(heading,body,btn('dismiss','','Cancelar')+btn('accept','',action,action,warning?'ms-primary ms-stop':'ms-primary'))
      button('dismiss').focus()
    }
    function change(next,draft=false){
      const apply=()=>{sheet.close();load(next,draft)}
      if(!dirty())return apply()
      ask('Trocar de circuito?',`<p>As alterações que ainda não guardaste em «${esc(title.value)}» vão perder-se.</p>`,'Descartar e abrir',apply,true)
    }
    function library(){
      openSheet('Circuitos de '+project().name,(items.length?items.map((b,i)=>
        `<button class="ms-row" data-item="${i}">${icon('circuit',18)}<span>${esc(b.name)}<small>${b.graph.nodes.length} blocos · ${intervals[b.minutes]}</small></span>${b.id===item.id?icon('check'):''}</button>`).join(''):
        '<p>Ainda não há circuitos guardados neste projeto.</p>')+
        '<div class="ms-transfer">'+btn('import','doc','Importar JSON')+btn('export','download','Exportar JSON')+'</div>',
        (item.id?btn('delete','trash','Apagar'):'')+btn('duplicate','copy','Duplicar')+btn('new','plus','Novo','','ms-primary'))
    }
    async function importCircuit(){
      sheet.close()
      const file=await rpc('pickCircuit')
      if(!active()||!file)return
      const draft=await call('Import',{text:file.text})
      if(!active())return
      const {nodes,edges}=draft.graph
      const sources=nodes.filter(n=>['file','site','agent','code'].includes(n.type)).map(n=>
        desc(types[n.type][0]+' · '+n.name,Object.values(n.config).filter(Boolean).join('\n'))).join('')
      ask('Importar «'+draft.name+'»?',`<p>${nodes.length} blocos · ${edges.length} ligações</p>
        <p>Abre uma cópia por guardar, sem executar, agendar ou conceder acessos. Revê os blocos antes de a usar.</p>${sources}`,
        'Abrir cópia',()=>change(draft,true))
    }
    async function exportCircuit(){
      const data=await call('Export',{name:title.value,graph})
      if(!active())return
      const saved=await rpc('saveCircuit',{title:data.name,text:data.text})
      if(active()&&saved)notice('Circuito exportado em JSON.')
    }
    function schedule(){
      const scheduled=!!item.minutes
      const detail=scheduled?`<p>Próxima execução em ${esc(new Date(item.due).toLocaleString('pt-PT'))}.</p>`:''
      const last=item.lastAt?desc('Última execução · '+new Date(item.lastAt).toLocaleString('pt-PT'),item.last):''
      openSheet('Agendamento',`<p>O Orchard tem de estar aberto e o cofre desbloqueado. A execução com a janela fechada segue a preferência das automatizações.</p>
        <label>Repetir<select id="ms-minutes">${Object.entries(intervals).map(([v,k])=>opt(v,k,item.minutes||60)).join('')}</select></label>
        ${detail}${last}`,btn('dismiss','','Cancelar')+btn('applySchedule','clock','Rever horário','','ms-primary'))
    }
    async function save(){
      const name=title.value.trim()
      if(!name)return notice('Dá um nome ao circuito.')
      const data=await call('Save',{...ref(),graph,name})
      if(!active())return
      item=data.item
      graph=clone(item.graph)
      title.value=item.name
      items=[item,...items.filter(x=>x.id!==item.id)]
      original=snap()
      notice('Circuito guardado em '+project().name+'.')
    }
    async function applySchedule(){
      const data={...ref(),minutes:Number(find('#ms-minutes').value)}
      sheet.close()
      const res=await call('Schedule',data)
      const update=b=>{
        item=b
        items=items.map(x=>x.id===item.id?item:x)
        notice(b.minutes?'Agendamento ativo.':'Agendamento em pausa.')
      }
      if(res.token)ask('Autorizar agendamento?',`<pre>${esc(res.detail)}</pre>`,'Autorizar',async()=>{
        update((await call('Schedule',{...data,token:res.token})).item)
      })
      else update(res.item)
    }
    function plan(){
      openSheet('Criar com IA',`<p>Descreve as entradas, as tarefas e o resultado. O modelo local vai propor um novo circuito para reveres.</p>
        <label>O que queres automatizar?<textarea id="ms-request" maxlength="4000" rows="5" placeholder="Lê o ficheiro notas.txt, pede à Rita para extrair prazos e mostra o resultado."></textarea></label>
        <p>O modelo recebe o pedido e os tipos de bloco da Mesa. A proposta só é executada quando o pedires.</p>`,
        btn('dismiss','','Cancelar')+btn('generate','wand','Criar proposta','','ms-primary'))
      find('#ms-request').value=request
      find('#ms-request').focus()
    }
    function preview(p){
      const {nodes,edges}=p.graph
      const body=nodes.map(b=>{
        const route=edges.filter(e=>e.from===b.id).map(e=>(e.port==='yes'?'Sim → ':e.port==='no'?'Não → ':'→ ')+nodes.find(n=>n.id===e.to).name)
        return `<div class="ms-row">${icon(types[b.type][1])}<span>${esc(b.name)} · ${esc(types[b.type][0])}<small>${esc(describe(b).subtitle)}</small><small>${esc(route.join(' · '))}</small></span></div>`
      }).join('')
      ask('Proposta · '+p.name,body,'Abrir na Mesa',()=>change(p))
    }
    async function execute(target=''){
      const data={graph,target}
      const res=await call('Review',data)
      const start=async()=>{
        const reply=await call('Run',{...data,token:res.token})
        if(!active())return call('Stop',{job:reply.job})
        job=reply.job
        result={state:'running'}
        run=Object.create(null)
        const needed=new Set()
        function include(id){
          if(needed.has(id))return
          needed.add(id)
          for(const e of graph.edges)if(e.to===id)include(e.from)
        }
        if(target)include(target)
        for(const n of graph.nodes)if(!target||needed.has(n.id))run[n.id]={state:'waiting'}
        notice('')
      }
      if(res.token)return ask('Rever acessos',`<pre>${esc(res.detail)}</pre>`,'Autorizar uma vez',start)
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
        item=items.find(b=>b.id===item.id)||item
        notice(e.error||'Agendamento atualizado. Consulta o relógio para ver o resultado.')
        return paint()
      }
      if(e.state==='starting'&&e.pid===projectId){
        if(sheet.open){
          if(find('#ms-request'))request=find('#ms-request').value
          sheet.close()
          confirm=null
          notice('Iniciou-se uma execução agendada. Podes pará-la e voltar ao pedido.')
        }
        automatic=true;job=e.job;return paint()
      }
      if(!job||e.job!==job)return
      if(e.state==='node'){
        run[e.node]={...run[e.node],state:e.status,...(e.input!==undefined?{input:e.input}:{}),...(e.text!==undefined?{text:e.text}:{})}
        return paint()
      }
      job=''
      if(result?.plan){
        result=null
        if(e.plan){request='';preview(e.plan)}
        else if(e.state==='error')notice(e.error+' Volta a «Criar com IA» para ajustar o pedido.')
      }else{
        result=e
        if(e.state==='error'&&e.node)run[e.node]={...run[e.node],state:'error',text:e.error}
        if(e.state==='stopped')for(const s of Object.values(run))if(['running','waiting'].includes(s.state))s.state='stopped'
        selected=null
        report=true
      }
      paint()
      canvas.fit()
    }

    function close(){
      if(job&&!automatic)call('Stop',{job}).catch(()=>{})
      clearTimeout(noticeTimer)
      if(sheet.open)sheet.close()
      canvas.destroy()
      root.close()
      root.remove()
      session=null
    }
    function exit(){
      if(locked())return notice('Para a execução antes de sair da Mesa.')
      if(!dirty())return close()
      ask('Sair sem guardar?','<p>Ao sair vais perder as alterações deste circuito.</p>','Descartar e sair',close,true)
    }
    async function performAction(key,el){
      if(pending)return
      if(job&&!['dismiss','run','hide','report','fit','plus','minus','focus'].includes(key))return
      switch(key){
        case 'back':return exit()
        case 'fit':return canvas.fit()
        case 'arrange':return arrange()
        case 'plus':return canvas.zoom(1.2)
        case 'minus':return canvas.zoom(1/1.2)
        case 'undo':return restore(undo,redo)
        case 'redo':return restore(redo,undo)
        case 'add':return add(el.dataset.block)
        case 'focus':return select(el.dataset.focusNode)
        case 'remove':return remove()
        case 'hide':return select(null)
        case 'report':
          if(!result||result.plan)return
          report=!report;selected=null;paint();canvas.fit();return
        case 'new':return change({name:'Novo circuito',graph:{nodes:[],edges:[]}})
        case 'duplicate':return change({name:('Cópia de '+title.value).slice(0,80),graph:clone(graph)})
        case 'library':return library()
        case 'export':return ask('Exportar «'+title.value+'»?',
          '<p>O JSON contém o desenho atual em texto simples, mesmo com o cofre ativo. Confirma os textos, instruções, modelos, caminhos e endereços antes de partilhar.</p><p>As permissões, os agendamentos e os resultados ficam de fora.</p>',
          'Escolher destino',exportCircuit)
        case 'item':return change(items[Number(el.dataset.item)])
        case 'examples':return openSheet('Começar com um exemplo',examples.map(([name,detail,t],i)=>
          `<button data-example="${i}" class="ms-row">${icon(types[t[1]][1],19)}<span>${esc(name)}<small>${esc(detail)}</small></span>${icon('chev',14)}</button>`).join(''))
        case 'example':return change(sample(Number(el.dataset.example)))
        case 'plan':return plan()
        case 'help':return openSheet('Como usar a Mesa',
          `<p><b>1. Monta.</b> Clica num bloco ou arrasta-o. Seleciona-o para mudar o nome e as opções.</p>
          <p><b>2. Liga.</b> Arrasta de uma saída até uma entrada ou clica nas duas portas. Clica na seta do cabo para o desligar. Usa «Juntar» para combinar entradas.</p>
          <p><b>3. Experimenta.</b> «Testar até aqui» executa o bloco selecionado e os anteriores. «Executar» percorre o circuito. Clica em cada passo para ver os dados.</p>
          <p><b>4. Guarda.</b> Abre os teus circuitos no menu «Mesa de agentes». Para repetir um circuito, usa o relógio.</p>
          <p>Arrasta o fundo para navegar. Usa a roda para ampliar e 0 para enquadrar. Com o bloco focado, usa as setas para mover e Enter para editar.</p>`)
        case 'dismiss':sheet.close();confirm=null;return
        case 'delete':return ask('Apagar circuito?',`<p>O circuito «${esc(item.name)}» e o seu agendamento serão removidos deste projeto.</p>`,'Apagar',async()=>{
          await call('Delete',ref())
          items=items.filter(x=>x.id!==item.id)
          load(items[0]||sample(0))
        },true)
        case 'schedule':
          if(!item.id||dirty())return notice('Guarda o circuito antes de o agendar.')
          return schedule()
        case 'save':if(item.minutes&&dirty())return ask('Guardar e pausar?',`<p>Guardar esta alteração vai pausar o agendamento e limpar o último resultado. Volta a autorizá-lo no relógio.</p>`,'Guardar e pausar',save)
      }
      pending=true
      paint()
      try{
        switch(key){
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
      if(e.target===title&&!locked())before('title')
    })
    let lastTitle=''
    title.addEventListener('focus',()=>{lastTitle=title.value})
    root.addEventListener('input',e=>{
      if(locked())return
      const key=e.target.dataset.field, n=node(selected)
      if(e.target===title){
        if(editKey!=='title'){
          const current=title.value
          title.value=lastTitle;before('title');title.value=current
        }
      }else if(key&&n){
        before(selected+':'+key)
        if(key==='name')n.name=e.target.value
        else n.config[key]=e.target.value
        find('#ms-io')?.replaceChildren()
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
      }else if(!editing&&selected&&['Delete','Backspace'].includes(e.key)){
        e.preventDefault();act('remove')
      }else if(!editing&&e.key==='0')canvas.fit()
      else if(e.key==='Escape'){
        e.preventDefault()
        if(selected||report)select(null)
        else exit()
      }
    })
    root.addEventListener('cancel',e=>{if(e.target===root){e.preventDefault();exit()}})
    async function start(){
      root.showModal()
      paint()
      try{
        const [saved,status]=await Promise.all([call('List'),call('Status')])
        if(!active())return
        items=saved.items
        job=status.job;automatic=!!job;pending=false
        load(items[0]||sample(0))
        find('.mc-board').focus()
      }catch(e){if(active()){close();showToast(e.message)}}
    }
    return {start,close,event,notice}
  }
  return {
    active:()=>!!session,
    open(){
      if(session)return
      if(busy||sending||mic)return showToast('Termina primeiro a tarefa em curso.')
      session=create()
      return session.start()
    },
    close:()=>session?.close(),
    event:e=>session?.event(e).catch(err=>session?.notice(err.message))
  }
})()
