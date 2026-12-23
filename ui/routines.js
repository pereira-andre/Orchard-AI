'use strict'

// Agentes agendados. Só a revisão da regra permite obter um token para a ativar.
const routineKinds={
  site:['globe','Vigiar um site','Recebe um aviso quando o texto de uma página mudar ou uma expressão aparecer ou desaparecer.'],
  reminder:['clock','Criar lembrete','Escolhe uma mensagem para receberes neste Mac, uma vez ou com repetição.'],
  file:['doc','Vigiar um ficheiro','Acompanha alterações num ficheiro de texto ou código de um projeto.']
}
const routineDays=['domingo','segunda-feira','terça-feira','quarta-feira','quinta-feira','sexta-feira','sábado']
const routinePad=n=>String(n).padStart(2,'0')
const routineClock=d=>routinePad(d.getHours())+':'+routinePad(d.getMinutes())
const routineDate=ms=>new Date(ms).toLocaleString('pt-PT',{day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'})
function routineFrequency(r){
  const d=new Date(r.at)
  if(r.schedule==='weekly')return 'Semanal · '+routineDays[d.getDay()]+' às '+routineClock(d)
  if(r.schedule==='daily')return 'Todos os dias às '+routineClock(d)
  if(r.schedule==='once')return 'Uma vez · '+routineDate(r.at)
  if(r.minutes===60)return 'De hora a hora'
  return 'A cada '+(r.minutes%60===0?r.minutes/60+' h':r.minutes+' min')
}
function routineBadge(summary){
  const badge=$('#routineBadge')
  if(!badge)return
  const {active=0,unread=0}=summary||{}
  badge.hidden=!unread&&!active
  badge.classList.toggle('hasAlerts',!!unread)
  badge.textContent=unread||active||''
  badge.title=unread?(unread===1?'1 aviso por ler':unread+' avisos por ler'):(active===1?'1 agente ativo':active+' agentes ativos')
  badge.setAttribute('aria-label',badge.title)
}
function routineEvent(e){
  if(e.summary&&state)routineBadge(state.routines=e.summary)
  if(e.alert&&!modal.open)showToast('Agentes · Há um novo aviso para consultar.')
  if(modal.open)$('#routinePanel')?.refresh()
}
function routineAction(a,id,el){
  if(a==='routines')return openRoutines()
  return el.closest('#routinePanel')?.dispatchRoutine(a,id)
}

function openRoutines(){
  dialog('Agentes','<div id="routinePanel"><div class="progress">A carregar agentes…</div></div>','routines',true)
  const panel=$('#routinePanel')
  const active=()=>panel.isConnected&&modal.open
  let view='list', rows=[], summary={}, selected='', waiting=false, dirty=false, preview=null, confirmation='', filter='all'
  const find=id=>rows.find(r=>r.rid===id)
  const projectName=r=>project(r.pid)?.name||'Projeto'
  const option=(value,text)=>`<option value="${esc(value)}">${esc(text)}</option>`
  const button=(a,title,id='',cls='secondary',i='')=>`<button data-a="routine${a}" data-id="${esc(id)}" class="${cls}">${i?icon(i,16):''}${title}</button>`
  const back=()=>button('Back','Voltar')
  const mark=r=>`<span class="routineMark">${icon(routineKinds[r.kind][0],18)}</span>`
  const unread=n=>n?`<span class="routineUnread">${n===1?'1 aviso':n+' avisos'}</span>`:''
  const completed=r=>!r.enabled&&!r.next&&r.schedule==='once'
  const status=r=>r.running?'Em curso':completed(r)?(r.status==='error'?'Falhou':'Concluído'):!r.enabled?'Em pausa':r.status==='error'?'Erro':'Ativo'
  const pause=r=>completed(r)?'':r.enabled?button('Pause','Pausar',r.rid):button('Resume','Retomar',r.rid)
  const guide='<div class="consentNote">'+icon('safety',17)+'Os agentes só funcionam com o Mac acordado e o Orchard aberto e desbloqueado. Não usam o modelo nem executam comandos.</div>'
  function show(next,title,html){
    const same=view===next,oldScroll=$('#routineScroll')?.scrollTop||0
    const focused=panel.contains(document.activeElement)?document.activeElement.dataset:{}
    view=next
    modal.querySelector('h2').textContent=title
    panel.innerHTML=html
    if(!same)modal.scrollTop=0
    if(same&&$('#routineScroll'))$('#routineScroll').scrollTop=oldScroll
    const keep=same&&focused.a&&[...panel.querySelectorAll('button')].find(b=>b.dataset.a===focused.a&&b.dataset.id===focused.id)
    const field=keep||panel.querySelector('[autofocus]')
    field?.focus({preventScroll:true})
  }
  function templates(){
    const choices=Object.entries(routineKinds).map(([kind,[i,title,detail]])=>
      `<button class="routineTemplate" data-a="routineCreate" data-id="${kind}">
        <span class="routineMark">${icon(i,19)}</span><span><strong>${title}</strong><small>${detail}</small></span>${icon('arrow',17)}
      </button>`).join('')
    show('templates',rows.length?'Novo agente':'Agentes',`
      <p>Escolhe uma tarefa e o horário. Antes de começar, vais poder rever o acesso pedido.</p>
      <div class="routineTemplates">${choices}</div>${guide}
      ${rows.length?'<div class="bar">'+back()+'</div>':''}`)
  }
  function list(){
    selected=''
    if(!rows.length)return templates()
    const {active,unread:count}=summary
    const tabs=[['all','Todos',rows.length],['active','Ativos',active],['unread','Por ler',count]]
    const entries=rows.filter(r=>filter==='active'?r.enabled:filter==='unread'?r.unread:true)
    const shown=entries.map(r=>{
      const next=r.enabled&&r.next&&!r.running?'Próxima · '+routineDate(r.next):routineFrequency(r)
      return `<div class="routineRow">
        <button data-a="routineDetail" data-id="${esc(r.rid)}">${mark(r)}
          <span class="routineIntro">
            <span class="line"><strong class="ell">${esc(r.name)}</strong>${unread(r.unread)}</span>
            <small class="ell">${esc(projectName(r))} · ${esc(next)}</small>
            ${r.message?`<small class="ell${r.status==='error'?' red':''}">${esc(r.message)}</small>`:''}
          </span>
          <span class="routineState" data-active="${r.enabled}">${r.running?'<i class="spinner"></i>':''}${status(r)}</span>
        </button>
        ${pause(r)}
      </div>`
    }).join('')
    show('list','Agentes',`
      <div class="routineTools">
        <div class="libraryFilters">${tabs.map(([v,label,n])=>`<button data-a="routineFilter" data-id="${v}" aria-pressed="${v===filter}">${label} ${n}</button>`).join('')}</div>
        <div class="fill"></div>${button('New','Novo agente','','primary','plus')}
      </div>
      <div id="routineScroll">${shown||'<p class="placeholder">Sem agentes neste filtro.</p>'}</div>
      ${guide}
      ${active||count?`<div class="bar">${count?button('ReadAll','Marcar avisos como lidos'):''}<div class="fill"></div>${active?button('PauseAll','Pausar todos'):''}</div>`:''}`)
  }
  function info(r,permission=''){
    const folder=project(r.pid)?.folder
    const fields=[
      ['Projeto',projectName(r)],['Agente',r.name],
      r.kind==='site'?['Página',r.url]:r.kind==='file'?['Ficheiro',folder?folder+'/'+r.path:r.path]:['Lembrete',r.note||r.name],
      r.kind==='site'?['Aviso',r.term?'Aparece ou desaparece «'+r.term+'»':'Alteração no texto da página']:null,
      ['Horário',routineFrequency(r)]
    ]
    // A autorização do serviço já inclui o endereço ou o caminho por extenso.
    const visible=fields.filter(f=>f&&(!['Página','Ficheiro'].includes(f[0])||!permission.split('\n').includes(f[1])))
    return `<dl class="routineInfo">${visible.map(([k,v])=>`<dt>${k}</dt><dd class="value">${esc(v)}</dd>`).join('')}</dl>`
  }
  function detail(r){
    if(!r)return list()
    selected=r.rid
    const history=r.history.map(h=>`<div class="routineLog"><small>${esc(routineDate(h.at))}</small>
      <div class="value${h.status==='error'?' red':''}">${esc(h.message)}</div></div>`).join('')
    show('detail','Atividade do agente',`
      <div class="routineTools">${back()}<div class="fill"></div>${pause(r)}
        ${!r.running&&(r.enabled||completed(r))?button('Run','Executar agora',r.rid,'primary'):''}
      </div>
      ${info(r)}
      <div class="routineTools"><strong>${status(r)}</strong>
        ${r.last&&!r.running?'<small>Última · '+esc(routineDate(r.last))+'</small>':''}
        ${r.enabled&&r.next&&!r.running?'<small>Próxima execução · '+esc(routineDate(r.next))+'</small>':''}
      </div>
      ${r.message&&r.message!==r.history[0]?.message?`<small class="value">${esc(r.message)}</small>`:''}
      <div class="routineTools"><strong>Histórico recente</strong><div class="fill"></div>
        ${r.unread?button('Read','Marcar como lido',r.rid):''}
      </div>
      <div id="routineScroll">${history||'<p class="placeholder">A aguardar a primeira execução.</p>'}</div>
      <div class="bar">${button('Delete','Revogar e apagar',r.rid,'routineLink red','trash')}<div class="fill"></div>${button('Edit','Editar',r.rid,'secondary','new')}</div>`)
  }
  function editor(r){
    const kind=r.kind, scope=r.pid||pid
    const scheduled=r.at&&(r.schedule!=='once'||r.at>Date.now())
    const d=new Date(scheduled?r.at:Date.now()+3600000)
    const date=d.getFullYear()+'-'+routinePad(d.getMonth()+1)+'-'+routinePad(d.getDate())
    const file=kind==='file', site=kind==='site'
    const projects=state.projects.filter(p=>!file||p.folder)
    if(!projects.length||(r.rid&&!projects.some(p=>p.id===scope))){
      show('folder','Vigiar um ficheiro','<p>Primeiro, associa uma pasta a um projeto nas definições desse projeto. Depois volta aqui para escolher o ficheiro.</p><div class="bar">'+back()+'</div>')
      return
    }
    const fields=site?`
      <label for="routineUrl">Página pública · HTTPS</label>
      <input id="routineUrl" type="url" spellcheck="false" autocomplete="off" maxlength="2048" placeholder="https://exemplo.pt/novidades" value="${esc(r.url)}">
      <small>Usa o endereço final da página. Evita ligações privadas ou com códigos de acesso.</small>
      <label for="routineTerm">Expressão a procurar · opcional</label>
      <input id="routineTerm" maxlength="100" placeholder="Ex. Inscrições abertas" value="${esc(r.term)}">
      <small>Deixa em branco para detetar qualquer alteração no texto. O Orchard lê a página sem executar JavaScript.</small>`:file?`
      <label for="routinePath">Ficheiro de texto ou código</label>
      <input id="routinePath" spellcheck="false" maxlength="512" placeholder="Ex. Notas/ideias.md" value="${esc(r.path)}">
      <small>Indica o caminho a partir de <span id="routineFolder"></span>. O ficheiro é consultado apenas para detetar alterações.</small>`:`
      <label for="routineNote">Mensagem · opcional</label>
      <textarea id="routineNote" rows="3" maxlength="320" placeholder="O que queres recordar?">${esc(r.note)}</textarea>`
    show('editor',r.rid?'Editar agente':routineKinds[kind][1],`
      <div class="routineFields" data-kind="${kind}" data-rid="${esc(r.rid)}">
        <div class="routineColumns">
          <div><label for="routineName">Nome</label><input autofocus id="routineName" maxlength="64" placeholder="${site?'Ex. Novidades do festival':file?'Ex. Alterações nas notas':'Ex. Rever as despesas'}" value="${esc(r.name)}"></div>
          <div><label for="routineProject">Projeto</label><select id="routineProject" ${r.rid?'disabled':''}>${projects.map(p=>option(p.id,p.name)).join('')}</select></div>
        </div>${fields}
        <div class="routineColumns">
          <div><label for="routineSchedule">Frequência</label><select id="routineSchedule">
            <option value="interval">Intervalo regular</option><option value="once">Uma vez</option>
            <option value="daily">Todos os dias</option><option value="weekly">Todas as semanas</option>
          </select></div>
          <div data-when="interval"><label for="routineMinutes">Intervalo em minutos</label>
            <input id="routineMinutes" type="number" step="1" min="15" max="10080" value="${Number(r.minutes)||60}"></div>
          <div data-when="once"><label for="routineDate">Data</label><input type="date" id="routineDate" value="${date}"></div>
          <div data-when="weekly"><label for="routineDay">Dia</label><select id="routineDay">
            ${[1,2,3,4,5,6,0].map(n=>option(n,routineDays[n])).join('')}</select></div>
          <div data-when="once daily weekly"><label for="routineTime">Hora local</label>
            <input type="time" id="routineTime" value="${routineClock(d)}"></div>
        </div>
        <small id="routineTiming"></small>
      </div>
      <div class="bar">${back()}${button('Preview','Rever autorização','','primary','safety')}</div>`)
    const schedule=$('#routineSchedule'), picker=$('#routineProject')
    if(projects.some(p=>p.id===scope))picker.value=scope
    if(file){
      picker.oninput=()=>$('#routineFolder').textContent=project(picker.value).folder
      picker.oninput()
    }
    $('#routineDay').value=String(d.getDay())
    schedule.value=r.schedule||(kind==='reminder'?'once':'interval')
    schedule.oninput=()=>{
      $$('[data-when]').forEach(el=>el.hidden=!el.dataset.when.includes(schedule.value))
      $('#routineTiming').textContent=schedule.value==='interval'?'De 15 a 10 080 minutos. A primeira execução é imediata.':'O Orchard usa a data e a hora locais deste Mac.'
    }
    schedule.oninput()
  }
  function readForm(){
    const val=name=>$('#routine'+name).value.trim()
    const {kind,rid}=panel.querySelector('.routineFields').dataset
    const item={pid:val('Project'),kind,name:val('Name'),schedule:val('Schedule')}
    if(!item.name)throw Error('Dá um nome ao agente.')
    if(rid)item.rid=rid
    if(kind==='site')Object.assign(item,{url:val('Url'),term:val('Term')})
    else if(kind==='file')item.path=val('Path')
    else item.note=val('Note')
    if(item.schedule==='interval')item.minutes=Number(val('Minutes'))
    else{
      const time=val('Time')
      const d=new Date()
      if(!time)throw Error('Escolhe a hora.')
      if(item.schedule==='once'){
        if(!val('Date'))throw Error('Escolhe a data.')
        const [year,month,day]=val('Date').split('-').map(Number)
        d.setFullYear(year,month-1,day)
      }
      const weekly=item.schedule==='weekly'
      if(weekly)d.setDate(d.getDate()+(Number(val('Day'))+7-d.getDay())%7)
      const [hour,minute]=time.split(':').map(Number)
      d.setHours(hour,minute,0,0)
      if(item.schedule!=='once'&&d.getTime()<=Date.now())d.setDate(d.getDate()+(weekly?7:1))
      if(!Number.isFinite(d.getTime())||routineClock(d)!==time||d.getTime()<=Date.now())throw Error('Escolhe uma data e hora futuras válidas.')
      item.at=d.getTime()
    }
    return item
  }
  function reviewRule(data){
    preview=data
    const r=data.item
    show('review','Autorizar este agente?',`
      ${info(r,data.permission)}
      <div class="routinePermission"><strong>${esc(data.when)}</strong><div class="value">${esc(data.permission)}</div></div>
      ${(r.kind==='file'||r.kind==='site'&&!r.term)?'<small>A primeira leitura estabelece uma referência. '+(r.schedule==='once'?'Para comparar, volta a executar o agente manualmente.':'Recebes um aviso se o conteúdo mudar depois disso.')+'</small>':''}
      ${r.rid?'<small>Ao guardar, o agente volta a ficar ativo. O histórico e a referência anteriores serão apagados.</small>':''}
      ${guide}
      <div class="bar">${back()}${button('Approve','Autorizar e ativar','','primary','check')}</div>`)
  }
  function confirm(r,operation){
    const [title,note,label]={
      Run:['Executar agora?',r.schedule==='once'&&r.enabled?'Esta execução substitui a que estava agendada.':'O agente fará uma execução adicional agora.','Executar agora'],
      Resume:['Retomar o agente?','A autorização volta a estar ativa para esta tarefa.','Retomar'],
      Delete:['Revogar e apagar?','O agente deixa de executar esta tarefa. O histórico de verificações e os avisos serão apagados.','Revogar e apagar']
    }[operation]
    confirmation={operation,rid:r.rid,from:view}
    show('confirm',title,`<p>${note}</p>${info(r)}
      ${operation!=='Delete'&&r.kind==='site'?'<small>O Orchard vai aceder à página indicada pela Internet.</small>':''}
      <div class="bar">${back()}${button('Confirm',label,'',operation==='Delete'?'danger':'primary')}</div>`)
  }
  function discard(){
    const old=preview
    preview=null
    if(old)rpc('routineDiscard',{token:old.token}).catch(()=>{})
  }
  modal.addEventListener('close',discard,{once:true})
  function update(data){
    if(!active())return
    dirty=false
    rows=data.items
    routineBadge(state.routines=summary=data.summary)
    if(selected)detail(find(selected))
    else list()
  }
  function handle(a,id){
    const r=find(id)
    switch(a){
      case 'List':return rpc('routineList').then(update)
      case 'Filter':filter=id;return list()
      case 'New':return templates()
      case 'Create':return editor({kind:id})
      case 'Edit':return editor(r)
      case 'Detail':return detail(r)
      case 'Back':
        if(view==='review'){
          const {item}=preview
          discard()
          return editor(item)
        }
        if((view==='confirm'&&confirmation.from==='detail')||(['editor','folder'].includes(view)&&selected))return detail(find(selected))
        if(view==='editor'||view==='folder')return templates()
        return list()
      case 'Preview':{
        return rpc('routinePreview',{item:readForm()}).then(data=>{
          if(!active())return rpc('routineDiscard',{token:data.token})
          reviewRule(data)
        })
      }
      case 'Approve':{
        if(!preview||view!=='review')return
        return rpc('routineApprove',{token:preview.token}).then(data=>{
          preview=null
          filter='all'
          update(data)
        })
      }
      case 'Delete':case 'Run':case 'Resume':return confirm(r,a)
      case 'Confirm':
        if(!confirmation||view!=='confirm')return
        return rpc('routine'+confirmation.operation,{rid:confirmation.rid}).then(update)
      case 'Read':case 'Pause':return rpc('routine'+a,{rid:id}).then(update)
      case 'PauseAll':case 'ReadAll':return rpc('routine'+a).then(update)
    }
  }
  // Uma conclusão em segundo plano não pode substituir um formulário ou uma autorização.
  panel.dispatchRoutine=async(a,id)=>{
    if(waiting||!active())return
    waiting=true
    $('#err').textContent=''
    try{
      const response=handle(a.slice(7),id)
      if(response)await response
    }
    finally{
      waiting=false
      if(dirty&&active()&&['list','detail'].includes(view)){
        dirty=false
        panel.refresh()
      }
    }
  }
  panel.refresh=()=>{
    if(!active())return
    if(waiting||!['list','detail'].includes(view)){dirty=true;return}
    perform(()=>panel.dispatchRoutine('routineList'))
  }
  return panel.dispatchRoutine('routineList')
}
