'use strict'

// Profiles live in the vault. The drawing keeps a reference and an optional block-specific task.
function mesaTeam({root,call,openSheet,ask,btn,sheet,notice,active,projectId,current,before,paint,change,add,types}){
  const t=uiText
  const home=root.querySelector('#ms-team')
  const labels={
    team:t('Equipa','Team'),new:t('Novo agente','New agent'),back:t('Voltar','Back'),
    edit:t('Editar perfil','Edit profile'),add:t('Adicionar à Mesa','Add to canvas'),
    bind:t('Escolher agente','Choose agent'),remove:t('Apagar perfil','Delete profile'),
    memory:t('Memória','Memory'),library:t('Biblioteca','Library'),vision:t('Visão','Vision'),
    build:t('Criar circuito','Build circuit'),review:t('Rever e guardar','Review and save'),
    empty:t('Cria um agente ou começa com uma sugestão.','Create an agent or start with a preset.')
  }
  const presets=[
    ['Marta',t('Pesquisa','Research'),t('Reúne os factos da entrada. Indica as fontes disponíveis, separa hipóteses e identifica o que falta confirmar.','Gather facts from the input. Cite available sources, distinguish assumptions and identify what still needs checking.')],
    ['Duarte',t('Análise financeira','Financial analysis'),t('Compara os valores, confirma as moedas, as unidades e os cálculos e explica as diferenças. Mostra as limitações dos dados.','Compare figures, check currencies, units and calculations, and explain differences. Note any limitations in the data.')],
    ['Inês',t('Revisão documental','Document review'),t('Revê o documento e identifica incoerências ou informação em falta. Propõe correções citando os excertos relevantes.','Review the document for inconsistencies and missing information. Suggest corrections and quote the relevant passages.')],
    ['Ricardo',t('Programação','Programming'),t('Analisa o código fornecido. Sugere uma alteração pequena e indica os testes que a comprovam. Distingue hipóteses de resultados observados.','Analyze the supplied code. Suggest a small change and describe how to test it. Separate assumptions from observed results.')],
    ['Sofia',t('Supervisão','Quality review'),t('Verifica se as conclusões têm fundamento na informação fornecida. Assinala afirmações sem apoio e contradições.','Check whether the conclusions follow from the information provided. Flag unsupported claims and contradictions.')],
    ['Leonardo',t('Coordenação','Team coordination'),t('Organiza os resultados da equipa. Indica as decisões, as dúvidas e os próximos passos. Preserva as fontes.','Organize the team’s findings into decisions, open questions and next steps. Keep the sources.')]
  ]
  let members=[], projects=[], showAll=false, picking=false, editing=null, draft=null
  const ready=()=>active()&&root.open
  const allowed=p=>p.projects.includes(projectId)
  const here=()=>members.filter(allowed)
  const get=id=>members.find(p=>p.id===id&&allowed(p))
  const profile=el=>members.find(p=>p.id===el.dataset.profile)
  const checkReady=()=>ready()&&sheet.open
  const find=s=>sheet.querySelector(s)
  const back=key=>btn(key,'back',labels.back)
  const available=p=>!p.model||state.models.includes(p.model)
  const model=p=>p.model?modelLabel(p.model)+(available(p)?'':t(' · indisponível',' · unavailable')):
    t('Atual','Current')+(state.models.length?' · '+modelLabel(state.prefs.model):'')
  // References are display-only. The block name and portable JSON stay unchanged.
  const refs=new Map()
  function indexNames(){
    refs.clear()
    const groups=new Map()
    for(const p of members){
      const key=p.name.normalize().toLocaleLowerCase(uiLocale())
      if(!groups.has(key))groups.set(key,[])
      groups.get(key).push(p)
    }
    for(const group of groups.values()){
      if(group.length<2)continue
      for(const p of group){
        let size=4
        while(size<p.id.length&&group.some(o=>o!==p&&o.id.startsWith(p.id.slice(0,size))))size++
        refs.set(p.id,p.id.slice(0,size).toUpperCase())
      }
    }
  }
  const display=p=>refs.has(p.id)?p.name+' · '+refs.get(p.id):p.name
  const choice=p=>display(p)+' · '+p.job+(refs.has(p.id)?' · '+model(p):'')
  const avatar=(name,ref='')=>{
    const initial=Array.from(name)[0]
    const color=['amber','gray','green','purple','blue','red','teal'][Array.from(ref||name).reduce((n,ch)=>(4*n+ch.codePointAt(0))%7,0)]
    return '<span class="mt-avatar mt-'+color+'" aria-hidden="true">'+esc(initial?.toLocaleUpperCase(uiLocale())||'?')+'</span>'
  }
  function block(p){
    return {type:'agent',name:p.name,config:{member:p.id,model:'',role:''}}
  }
  function shortcuts(){
    home.innerHTML='<button data-m="team" title="'+esc(t('Gerir agentes da equipa','Manage team agents'))+'">'+
      icon('team',17)+'<span>'+labels.team+'</span>'+icon('chev',14)+'</button>'+
      '<div class="mt-faces">'+here().map(p=>{
        const title=esc(choice(p)+' · '+t('Clica ou arrasta para adicionar','Click or drag to add'))
        return '<button data-m="teamAdd" data-drag-label="'+esc(display(p))+'" data-block="member-'+esc(p.id)+'" data-member="'+esc(p.id)+'" draggable="'+
          (state.platform==='desktop')+'" aria-label="'+title+'" title="'+title+'">'+avatar(p.name,refs.get(p.id))+
          (refs.has(p.id)?'<small>'+esc(refs.get(p.id))+'</small>':'')+'</button>'
      }).join('')+'</div>'
  }
  async function refresh(all=false){
    const data=await call('TeamList',all?{all:true}:{})
    if(!ready())return
    members=data.items
    projects=data.projects
    showAll=all
    indexNames()
    shortcuts()
  }
  function action(key,p,label,symbol,visible=false){
    return '<button type="button" data-m="'+key+'" data-profile="'+esc(p.id)+'" title="'+esc(label)+'" aria-label="'+
      esc(label+' · '+display(p))+'">'+icon(symbol,16)+(visible?'<span>'+esc(label)+'</span>':'')+'</button>'
  }
  function card(p,showMemory=false){
    const tags=[showMemory&&p.memory&&['brain',labels.memory],p.library&&['book',labels.library],p.vision&&['image',labels.vision]]
      .filter(Boolean).map(([symbol,label])=>'<span title="'+label+'" aria-label="'+label+'">'+icon(symbol,14)+'</span>').join('')
    return avatar(p.name,refs.get(p.id))+'<span class="mt-who"><strong>'+esc(display(p))+'</strong><span>'+esc(p.job)+'</span><small>'+
      esc(model(p))+'</small></span><span class="mt-tags">'+tags+'</span>'
  }
  function roster(){
    editing=draft=null
    const list=showAll?members:here()
    if(!list.length&&!showAll&&!picking)return newAgent()
    const activeProject=projects.find(p=>p.id===projectId)?.name||''
    const heading=picking?labels.bind:showAll?t('Todos os agentes','All agents'):labels.team+' · '+activeProject
    const switcher=picking?'':btn(showAll?'team':'teamAll',showAll?'folder':'team',
      showAll?t('Este projeto','This project'):t('Todos os projetos','All projects'))
    const text=picking?t('O agente passa a definir as instruções e o modelo deste bloco. Podes indicar uma tarefa adicional neste circuito.',
      'The agent supplies the instructions and model for this block. You can add a task for this circuit.'):
      showAll?t('Edita um perfil para escolher os projetos onde o podes usar. A memória é separada por projeto.',
        'Edit a profile to choose where you can use it. Memory stays separate for each project.'):
        t('Clica em + para adicionar um agente ou arrasta a inicial da barra lateral. Os perfis acompanham os teus circuitos.',
          'Click + to add an agent or drag an initial from the sidebar. Each linked block uses the latest profile.')
    openSheet(heading,'<section class="mt-sheet"><p>'+text+'</p>'+
      (list.length>5?'<label class="mt-search"><input type="search" maxlength="160" placeholder="'+
        t('Procurar nome ou função','Find by name or role')+'" aria-label="'+t('Procurar agentes','Find agents')+'"></label>':'')+
      '<div class="mt-list">'+list.map(p=>'<div class="mt-row" data-id="'+esc(p.id)+'">'+
        '<button class="mt-person" data-m="'+(picking?'teamBind':'teamEdit')+'" data-profile="'+esc(p.id)+'" title="'+
        esc(picking?labels.bind:labels.edit)+'">'+card(p,picking||!allowed(p))+'</button>'+
        (picking?action('teamBind',p,labels.bind,'chev'):
          (p.memory&&allowed(p)?action('teamRecall',p,labels.memory,'brain'):'')+
          (allowed(p)?action('teamAdd',p,labels.add,'plus'):action('teamEdit',p,labels.edit,'pen')))+'</div>').join('')+
        '</div><p class="mt-no-match" hidden>'+t('Nenhum agente encontrado.','No agents found.')+'</p>'+
        (list.length?'':'<p>'+labels.empty+'</p>')+'</section>',
      switcher+(!picking&&!showAll&&list.length?btn('teamLineup','circuit',labels.build,'','ms-outline'):'')+
      btn('teamNew','plus',labels.new,'','ms-primary'))
    const search=find('.mt-search input')
    if(search)search.addEventListener('input',()=>{
      const q=search.value.trim().toLocaleLowerCase(uiLocale())
      const rows=sheet.querySelectorAll('.mt-list .mt-row')
      for(const row of rows)row.hidden=!row.textContent.toLocaleLowerCase(uiLocale()).includes(q)
      find('.mt-no-match').hidden=!!find('.mt-row:not([hidden])')
    })
  }
  async function openRoster(all=false,choose=false){
    await refresh(all)
    if(!ready())return
    picking=choose
    roster()
  }
  function newAgent(){
    const choices=presets.map(([name,job],i)=>'<button data-m="teamPreset" data-index="'+i+'">'+avatar(name)+
      '<span><strong>'+esc(name)+'</strong><small>'+esc(job)+'</small></span></button>').join('')
    openSheet(labels.new,'<section class="mt-sheet"><p>'+t('Escolhe uma sugestão e personaliza-a. Só tu decides o que cada agente pode usar.',
      'Start with a preset and make it your own. Choose what each agent can use.')+'</p><div class="mt-grid">'+choices+'</div></section>',
      (showAll||here().length||picking?back('teamRoster'):btn('teamAll','team',t('Todos os projetos','All projects')))+
      btn('teamBlank','plus',t('Começar do zero','Start from scratch'),'','ms-primary'))
  }
  function option(value,label,selected){
    return '<option value="'+esc(value)+'" '+(value===selected?'selected':'')+'>'+esc(label)+'</option>'
  }
  function toggle(key,label,note,value,project=''){
    return '<label class="mt-toggle"><input data-mt="'+key+'" type="checkbox" '+(value?'checked ':'')+
      (project?'value="'+esc(project)+'"':'')+'><span>'+esc(label)+(note?'<small>'+esc(note)+'</small>':'')+'</span></label>'
  }
  function field(key,label,value,size,rows=0){
    return '<label>'+esc(label)+(rows?'<textarea rows="'+rows+'" data-mt="'+key+'" maxlength="'+size+'">'+esc(value)+'</textarea>':
      '<input data-mt="'+key+'" maxlength="'+size+'" value="'+esc(value)+'">')+'</label>'
  }
  function edit(p){
    editing=p.id?p:null
    draft=p
    const ids=state.models.slice()
    if(p.model&&!ids.includes(p.model))ids.push(p.model)
    const limit=(key,label,max)=>'<label>'+label+'<input data-mt="'+key+'" type="number" min="1" max="'+max+
      '" step="1" value="'+p[key]+'"></label>'
    const projectRows=projects.map(row=>toggle('project',row.name,row.id===projectId?t('Projeto atual','Current project'):'',
      p.projects.includes(row.id),row.id)).join('')
    const dataLoss=editing&&p.memory?t('Desativar a memória ou retirar um projeto elimina as respetivas memórias guardadas.',
      'Turning off memory or removing a project clears its saved memory.'):''
    openSheet(editing&&refs.has(p.id)?labels.edit+' · '+refs.get(p.id):editing?labels.edit:labels.new,'<section class="mt-sheet mt-form">'+
      '<div class="mt-grid">'+field('name',t('Nome','Name'),p.name,80)+field('job',t('Função','Role'),p.job,160)+'</div>'+
      field('instructions',t('Instruções','Instructions'),p.instructions,2000,3)+
      '<label>'+t('Modelo local','Local model')+'<select data-mt="model">'+option('',model({model:''}),p.model)+
      ids.map(id=>option(id,model({model:id}),p.model)).join('')+'</select></label>'+
      '<div class="mt-options">'+
      toggle('memory',labels.memory,t('Guarda até 2 000 caracteres do último resultado por projeto.','Keep up to 2,000 characters of the last result per project.'),p.memory)+
      toggle('library',labels.library,t('Usa a entrada para procurar fontes na biblioteca do projeto.','Use the input to search the project library for sources.'),p.library)+
      toggle('vision',labels.vision,t('Permite receber imagens. Requer um modelo com visão.','Allow image input. Requires a vision model.'),p.vision)+'</div>'+
      '<details '+(!p.projects.length?'open':'')+'><summary>'+t('Projetos e limites','Projects and limits')+'</summary>'+
      '<div class="mt-projects">'+projectRows+'</div><div class="mt-grid">'+
      limit('maxInput',t('Caracteres de entrada','Input characters'),12000)+limit('maxCalls',t('Chamadas por execução','Calls per run'),32)+'</div></details>'+
      (dataLoss?'<small>'+dataLoss+'</small>':'')+
      '<p class="ms-error" role="alert" hidden></p></section>',
      (editing?action('teamDelete',p,labels.remove,'trash'):'')+back(editing?'teamRoster':'teamNew')+
      btn('teamSave','check',labels.review,'','ms-primary'))
    if(!p.name)find('[data-mt=name]').focus()
  }
  function preset(i){
    const [name,job,instructions]=presets[i]||['','','']
    edit({name,job,instructions,model:'',projects:[projectId],memory:false,library:false,vision:false,maxInput:12000,maxCalls:4})
  }
  function invalid(text,el){
    const error=find('.mt-sheet .ms-error')
    error.hidden=false
    error.textContent=text
    const group=el?.closest('details')
    if(group)group.open=true
    el?.focus()
    error.scrollIntoView({block:'nearest'})
  }
  async function save(){
    const value=key=>find('[data-mt='+key+']')
    if(!draft||!find('.mt-form'))return
    const p=editing?{id:editing.id,revision:editing.revision}:{}
    for(const k of ['name','job','instructions','model']){
      p[k]=value(k).value.trim()
      if(k!=='model'&&!p[k])return invalid(t('Indica o nome, a função e as instruções.','Add a name, role and instructions.'),value(k))
    }
    for(const k of ['memory','library','vision'])p[k]=value(k).checked
    p.projects=[...sheet.querySelectorAll('[data-mt=project]:checked')].map(el=>el.value)
    if(!p.projects.length)return invalid(t('Escolhe pelo menos um projeto.','Choose at least one project.'),value('project'))
    for(const k of ['maxInput','maxCalls']){
      const el=value(k)
      p[k]=el.valueAsNumber
      if(!Number.isInteger(p[k])||p[k]<1||p[k]>Number(el.max))
        return invalid(t('Escolhe um número inteiro entre 1 e ','Choose a whole number between 1 and ')+el.max+'.',el)
    }
    const form=find('.mt-form')
    let review
    try{review=await call('TeamSave',{profile:p})}
    catch(err){if(checkReady()&&form.isConnected)invalid(err.message);return}
    if(!checkReady()||!form.isConnected)return
    draft=p
    const returnToPicker=picking&&allowed(p)
    ask(t('Rever perfil','Review profile')+(refs.has(p.id)?' · '+refs.get(p.id):''),'<pre>'+esc(review.detail)+'</pre>'+back('teamRevise'),
      t('Guardar perfil','Save profile'),async()=>{
        try{await call('TeamSave',{profile:p,token:review.token})}
        catch(err){
          // A run can invalidate a review or start just as it is accepted.
          if(ready()){edit(p);invalid(err.message)}
          return
        }
        await openRoster(!allowed(p)||showAll,returnToPicker)
      })
  }
  function ref(p){return {member:p.id,revision:p.revision}}
  async function memory(el){
    const p=profile(el)
    if(!p||!allowed(p))return
    const r=await call('TeamRecall',ref(p))
    if(!ready())return
    openSheet(labels.memory+' · '+display(p),'<div class="ms-small">'+esc(project().name)+'</div>'+
      (r.text?'<pre>'+esc(r.text)+'</pre>':'<p>'+t('Ainda sem memória neste projeto.','No saved memory in this project yet.')+'</p>'),
      back('teamRoster')+(r.text?action('teamForget',p,t('Apagar memória','Clear memory'),'trash',true):''))
  }
  async function remove(el,op){
    const p=profile(el)
    if(!p)return
    const review=await call(op,ref(p))
    if(!checkReady())return
    const returnToPicker=picking
    ask((op==='TeamDelete'?labels.remove:t('Apagar memória','Clear memory'))+(refs.has(p.id)?' · '+refs.get(p.id):''),'<pre>'+esc(review.detail)+'</pre>',
      t('Apagar','Delete'),async()=>{
        await call(op,{...ref(p),token:review.token})
        await openRoster(showAll,returnToPicker)
      },true)
  }
  function fields(n,input){
    const id=n.config.member
    if(!id)return btn('teamChoose','team',labels.bind,'','ms-outline')
    const p=get(id)
    return '<div class="mt-bound">'+(p?'<div class="mt-summary">'+card(p)+'</div>'+
      '<small>'+esc(p.maxInput+t(' caracteres · ',' characters · ')+p.maxCalls+t(' chamadas por execução',' calls per run'))+'</small>'+
      action('teamEdit',p,labels.edit,'pen',true):
      '<p class="ms-error">'+t('Perfil indisponível neste projeto. Escolhe outro agente ou remove a ligação.',
        'Profile unavailable in this project. Choose another agent or unlink the profile.')+'</p>')+
      btn('teamChoose','team',t('Trocar','Replace'))+btn('teamUnbind','x',t('Desligar','Unlink'))+'</div>'+
      input('role',t('Tarefa adicional neste bloco','Additional task for this block'),2000,t('Opcional','Optional'),3)+
      (n.type==='supervisor'?'<p>'+t('O supervisor pode recusar a entrada e parar a execução.','The supervisor can reject the input and stop the run.')+'</p>':'')
  }
  function bind(p){
    const n=current()
    if(!n||!['agent','supervisor'].includes(n.type))return
    const defaults=types[n.type]
    const role=n.config.role===defaults[3].role?'':n.config.role
    before()
    n.name=p?p.name:defaults[0]
    n.config=p?{member:p.id,model:'',role}:{...defaults[3],role:role||defaults[3].role}
    if(sheet.open)sheet.close()
    paint()
  }
  function place(p){
    if(!p||!allowed(p))return
    if(sheet.open)sheet.close()
    add(p)
  }

  // The order of selection determines the handoffs. No profile data is copied into the graph.
  let line=[]
  function lineup(){
    line=[]
    openSheet(labels.build,'<section class="mt-sheet"><p>'+t('Escolhe os agentes pela ordem de execução. Cada agente recebe a resposta anterior.',
      'Choose agents in order. Each agent receives the previous answer.')+'</p>'+
      '<div class="mt-grid mt-pick">'+here().map(p=>'<button data-m="teamStep" data-profile="'+esc(p.id)+
        '" aria-pressed="false">'+avatar(p.name,refs.get(p.id))+'<span><strong>'+esc(display(p))+'</strong><small>'+esc(p.job)+
        '</small>'+(refs.has(p.id)?'<small>'+esc(model(p))+'</small>':'')+'</span><b></b></button>').join('')+'</div><div class="mt-route" aria-live="polite"></div>'+
      field('title',t('Nome do circuito','Circuit name'),t('Trabalho em equipa','Team handoff'),80)+
      field('brief',t('Entrada inicial','Initial input'),'',12000,3)+
      toggle('supervisor',t('Último agente como supervisor','Last agent as supervisor'),
        t('Aprova a entrada ou para a execução.','Accepts the input or stops the run.'),false)+
      '<p class="ms-error" role="alert" hidden></p></section>',
      back('teamRoster')+btn('teamBuild','circuit',t('Abrir na Mesa','Open on canvas'),'','ms-primary'))
    updateLine()
  }
  function updateLine(){
    for(const el of sheet.querySelectorAll('[data-m=teamStep]')){
      const index=line.findIndex(p=>p.id===el.dataset.profile)
      el.setAttribute('aria-pressed',String(index!==-1))
      el.querySelector('b').textContent=index<0?'':index+1
      el.disabled=index<0&&line.length>=30
    }
    find('[data-m=teamBuild]').disabled=!line.length
    const names=[t('Texto','Text'),...line.map(display),t('Resultado','Result')]
    find('.mt-route').textContent=names.join(' → ')
  }
  function build(){
    if(!line.length)return
    const title=find('[data-mt=title]'),brief=find('[data-mt=brief]')
    if(!title.value.trim())return invalid(t('Indica o nome do circuito.','Name your circuit.'),title)
    if(!brief.value.trim())return invalid(t('Escreve a primeira entrada.','Enter the initial input.'),brief)
    const steps=line.map(block)
    if(find('[data-mt=supervisor]').checked)steps[steps.length-1].type='supervisor'
    const nodes=[{type:'text',name:t('Pedido','Brief'),config:{text:brief.value}},...steps,
      {type:'output',name:t('Resultado','Result'),config:{}}].map((n,i)=>({...n,id:'step'+i,x:282*i,y:0}))
    const edges=nodes.slice(1).map((n,i)=>({from:nodes[i].id,to:n.id,port:'out'}))
    return change({name:title.value.trim(),graph:{nodes,edges}},true)
  }
  sheet.addEventListener('close',()=>{if(!sheet.open){editing=draft=null;line=[];picking=false}})
  function protectDraft(running){
    if(!sheet.open)return
    const banner=find('.mt-running')
    if(!running){
      if(banner){
        banner.remove()
        for(const b of sheet.querySelectorAll('button[data-mt-paused]')){
          b.disabled=false
          delete b.dataset.mtPaused
        }
      }
      return
    }
    // Never reuse a pending profile authorization after an automatic run.
    const revise=draft&&find('[data-m=teamRevise]')
    if(revise)edit(draft)
    if(!banner&&(find('.mt-sheet,[data-link-index],#ms-template-name,#ms-question')||line.length&&find('[data-m=accept]'))){
      for(const b of sheet.querySelectorAll('button:enabled:not([data-m=dismiss])')){
        b.dataset.mtPaused=''
        b.disabled=true
      }
      find('.ms-heading').insertAdjacentHTML('afterend',
        '<div class="mt-running"><span role="status">'+
        t('Execução agendada em curso. Podes continuar a escrever e guardar no fim.',
          'A scheduled run is in progress. Keep editing and save when it finishes.')+
        '</span>'+btn('stopSchedule','stop',t('Parar','Stop'))+'</div>')
    }
    return !!revise
  }
  return {here,refresh,get,block,fields,display,choice,protectDraft,sync:{
    teamRoster:roster,teamNew:newAgent,teamBlank:()=>preset(-1),teamPreset:el=>preset(Number(el.dataset.index)),
    teamEdit:el=>{const p=profile(el);if(p)edit(p)},teamRevise:()=>{if(draft)edit(draft)},
    teamBind:el=>{const p=profile(el);if(p&&allowed(p))bind(p)},teamUnbind:()=>bind(null),
    teamAdd:el=>place(el.dataset.member?get(el.dataset.member):profile(el)),
    teamLineup:lineup,teamBuild:build,teamStep:el=>{
      const p=profile(el)
      if(!p||!allowed(p))return
      if(line.includes(p))line=line.filter(row=>row!==p)
      else if(line.length<30)line.push(p)
      updateLine()
    }
  },async:{
    team:()=>openRoster(),teamAll:()=>openRoster(true),teamChoose:()=>openRoster(false,true),teamSave:save,
    teamRecall:memory,teamDelete:el=>remove(el,'TeamDelete'),teamForget:el=>remove(el,'TeamForget')
  }}
}
