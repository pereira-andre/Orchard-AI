'use strict'

// Automatizações. Só a revisão da regra permite obter um token para a ativar.
const routineKinds={
  site:['globe','Vigiar um site','Segue um preço, uma expressão ou o texto de uma página.'],
  reminder:['clock','Criar lembrete','Recebe um aviso uma vez ou com a frequência que escolheres.'],
  file:['doc','Vigiar um ficheiro','Acompanha alterações num ficheiro de texto ou código do projeto.'],
  digest:['book','Resumir atividade','Recebe um resumo diário ou semanal das automatizações de um projeto.']
}
const routineExamples=[
  'Lembra-me de rever as despesas amanhã às 09:00',
  'Vigia https://exemplo.pt/produto todos os dias às 10:00 e avisa-me se o preço baixar dos 300 €',
  'Vigia o ficheiro «Notas/agenda.md» a cada 30 minutos',
  'Resumo semanal à sexta-feira às 18:00'
]
const routineDays=['domingo','segunda-feira','terça-feira','quarta-feira','quinta-feira','sexta-feira','sábado']
const routineEUR=cents=>(cents/100).toLocaleString('pt-PT',{style:'currency',currency:'EUR'})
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
  badge.title=unread?(unread===1?'1 aviso por ler':unread+' avisos por ler'):(active===1?'1 automatização ativa':active+' automatizações ativas')
  badge.setAttribute('aria-label',badge.title)
}
function routineEvent(e){
  if(e.summary&&state)routineBadge(state.routines=e.summary)
  if(e.alert&&!modal.open)showToast('Automatizações · Há um novo aviso para consultar.')
  if(modal.open)$('#routinePanel')?.refresh()
}
function routineAction(a,id,el){
  if(a==='routines')return openRoutines()
  return el.closest('#routinePanel')?.dispatchRoutine(a,id)
}

function openRoutines(initial='list'){
  dialog('Automatizações','<div id="routinePanel"><div class="progress">A carregar automatizações…</div></div>','routines',true)
  const panel=$('#routinePanel')
  const active=()=>panel.isConnected&&modal.open
  let view='list', rows=[], summary={}, selected='', waiting=false, dirty=false, preview=null, confirmation='', filter='all'
  let description='',fromDescription=false
  const find=id=>rows.find(r=>r.rid===id)
  const projectName=r=>project(r.pid)?.name||'Projeto'
  const option=(value,text)=>`<option value="${esc(value)}">${esc(text)}</option>`
  const button=(a,title,id='',cls='secondary',i='')=>`<button data-a="routine${a}" data-id="${esc(id)}" class="${cls}">${i?icon(i,16):''}${title}</button>`
  const back=()=>button('Back','Voltar')
  const mark=r=>`<span class="routineMark">${icon(routineKinds[r.kind][0],18)}</span>`
  const unread=n=>n?`<span class="routineUnread">${n===1?'1 aviso':n+' avisos'}</span>`:''
  const completed=r=>!r.enabled&&!r.next&&r.schedule==='once'
  const status=r=>r.running?'Em curso':completed(r)?(r.status==='error'?'Falhou':'Concluída'):!r.enabled?'Em pausa':r.status==='error'?'Erro':'Ativa'
  const pause=r=>completed(r)?'':r.enabled?button('Pause','Pausar',r.rid):button('Resume','Retomar',r.rid)
  const guide=()=>'<div class="consentNote">'+icon('safety',17)+'O computador tem de estar acordado e o Orchard em execução, com o cofre desbloqueado. As automatizações não usam o modelo nem executam comandos.</div>'
  function preferencesLink(){
    const bg=state.prefs.routineBackground, alerts=state.prefs.routineNotifications
    return `<button class="routineSettings" data-a="routineSettings">${icon('settings',17)}
      <span>Segundo plano e notificações</span><small>${bg&&alerts?'Ambos ativos':bg?'Segundo plano ativo':alerts?'Notificações ativas':'Desativados'}</small>${icon('arrow',15)}</button>`
  }
  function show(next,title,html){
    const same=view===next,oldScroll=$('#routineScroll')?.scrollTop||0
    const expanded=same?$$('#routineScroll details[open]').map(el=>el.dataset.at):[]
    const focused=panel.contains(document.activeElement)?document.activeElement.dataset:{}
    view=next
    modal.querySelector('h2').textContent=title
    panel.innerHTML=html
    if(!same)modal.scrollTop=0
    if(same&&$('#routineScroll')){
      for(const field of $$('#routineScroll details'))field.open=expanded.includes(field.dataset.at)
      $('#routineScroll').scrollTop=oldScroll
    }
    const keep=same&&focused.a&&[...panel.querySelectorAll('button')].find(b=>b.dataset.a===focused.a&&b.dataset.id===focused.id)
    const field=keep||panel.querySelector('[autofocus]')
    field?.focus({preventScroll:true})
  }
  function templates(){
    description=''
    fromDescription=false
    const choices=Object.entries(routineKinds).map(([kind,[i,title,detail]])=>
      `<button class="routineTemplate" data-a="routineCreate" data-id="${kind}">
        <span class="routineMark">${icon(i,19)}</span><span><strong>${title}</strong><small>${detail}</small></span>
      </button>`).join('')
    show('templates',rows.length?'Nova automatização':'Automatizações',`
      <button data-a="routineDescribe" class="routineDescribe">${icon('wand',21)}
        <span><strong>Descrever tarefa</strong><small>Escreve o que queres fazer e revê a proposta antes de autorizar.</small></span>${icon('arrow',17)}
      </button>
      <div class="routineTemplates">${choices}</div>${preferencesLink()}
      ${rows.length?'<div class="bar">'+back()+'</div>':''}`)
  }
  function describe(){
    show('describe','Descrever tarefa',`
      <p>Indica a tarefa e o horário. A proposta é preparada neste computador. Podes editá-la antes de autorizar.</p>
      <label for="routineDescription">Pedido para ${esc(project().name)}</label>
      <textarea autofocus id="routineDescription" rows="3" maxlength="600" placeholder="${esc(routineExamples[0])}">${esc(description)}</textarea>
      <div class="routineExamples"><small>Experimenta um exemplo</small>
        ${routineExamples.map((text,i)=>button('Example',esc(text),String(i),'routineExample','arrow')).join('')}
      </div>
      <div class="bar">${back()}${button('Draft','Preparar proposta','','primary','wand')}</div>`)
  }
  function settings(){
    const toggle=(key,title,detail)=>`<div class="memoryHeader routineSwitch">
        <div><strong id="${key}Title">${title}</strong><small id="${key}Detail">${detail}</small></div>
        <button role="switch" aria-labelledby="${key}Title" aria-describedby="${key}Detail"
          data-a="${key}" aria-checked="${!!state.prefs[key]}"></button>
      </div>`
    const exit=state.platform==='desktop'?'Volta a abrir pelo ícone do Orchard ou inicia a app de novo. Para parar, escolhe Sair no menu do ícone.':
      'Para voltar à janela, clica no ícone do Orchard na Dock. Para sair, usa ⌘Q.'
    show('settings','Segundo plano e notificações',`
      <p>Estas opções aplicam-se a todos os projetos assim que as alterares.</p>
      ${toggle('routineBackground','Continuar ao fechar a janela',
        'O Orchard continua em execução e as automatizações autorizadas mantêm os horários e acessos. '+exit)}
      ${toggle('routineNotifications','Notificações do sistema',
        'O sistema mostra apenas um aviso genérico. Abre o Orchard para consultar a atividade.')}
      <small id="routinePermissionStatus" role="status"></small>
      ${guide()}
      <div class="bar">${back()}</div>`)
  }
  async function togglePreference(key){
    if(view!=='settings')return
    const target=panel.querySelector('[data-a="'+key+'"]'), status=$('#routinePermissionStatus')
    const value=!state.prefs[key]
    target.disabled=true
    status.textContent=''
    try{
      if(key==='routineNotifications'&&value){
        status.textContent='A verificar a autorização do sistema…'
        const reply=await rpc('notificationPermission')
        if(!active()||view!=='settings')return
        status.textContent=reply.message||''
        if(reply.allowed!==true)return
      }
      await prefs({[key]:value})
      if(active())target.setAttribute('aria-checked',String(!!state.prefs[key]))
    }catch(error){
      status.textContent=error.message
    }finally{target.disabled=false}
  }
  function list(){
    selected=''
    if(!rows.length)return templates()
    const {active,unread:count}=summary
    const tabs=[['all','Todas',rows.length],['active','Ativas',active],['unread','Por ler',count]]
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
    show('list','Automatizações',`
      <div class="routineTools">
        <div class="libraryFilters">${tabs.map(([v,label,n])=>`<button data-a="routineFilter" data-id="${v}" aria-pressed="${v===filter}">${label} ${n}</button>`).join('')}</div>
        <div class="fill"></div>${button('New','Nova automatização','','primary','plus')}
      </div>
      <div id="routineScroll">${shown||'<p class="placeholder">Sem automatizações neste filtro.</p>'}</div>
      ${preferencesLink()}
      ${active||count?`<div class="bar">${count?button('ReadAll','Marcar avisos como lidos'):''}<div class="fill"></div>${active?button('PauseAll','Pausar todas'):''}</div>`:''}`)
  }
  function info(r,permission=''){
    const folder=project(r.pid)?.folder
    const target=folder?folder+(/[\\/]$/.test(folder)?'':folder.includes('\\')?'\\':'/')+r.path:r.path
    const fields=[
      ['Projeto',projectName(r)],['Automatização',r.name],
      r.kind==='site'?['Página',r.url]:r.kind==='file'?['Ficheiro',target]:
        r.kind==='digest'?['Resumo','Atividade das automatizações deste projeto']:['Lembrete',r.note||r.name],
      r.kind==='site'?['Aviso',r.priceBelow?'Preço abaixo de '+routineEUR(r.priceBelow)+(r.term?' após «'+r.term+'»':''):
        r.term?'Aparece ou desaparece «'+r.term+'»':'Alteração no texto da página']:null,
      r.keepDiff?['Excertos','Guardar e comparar o texto neste computador']:null,
      r.followMinutes?['Lembrete','Voltar a avisar após '+r.followMinutes+' min']:null,
      ['Horário',routineFrequency(r)]
    ]
    // A autorização do serviço já inclui o endereço ou o caminho por extenso.
    const visible=fields.filter(f=>f&&(!['Página','Ficheiro'].includes(f[0])||!permission.split('\n').includes(f[1])))
    return `<dl class="routineInfo">${visible.map(([k,v])=>`<dt>${k}</dt><dd class="value">${esc(v)}</dd>`).join('')}</dl>`
  }
  function difference(h){
    if(!h.diff)return ''
    const {before,after,truncated}=h.diff
    return `<details class="routineDiff" data-at="${esc(h.at)}">
      <summary>Ver alterações</summary>
      <div class="routineBefore"><strong>Antes</strong><div class="value">${esc(before)}</div></div>
      <div class="routineAfter"><strong>Depois</strong><div class="value">${esc(after)}</div></div>
      ${truncated?'<small>Apenas parte do texto ficou guardada.</small>':''}
    </details>`
  }
  function detail(r){
    if(!r)return list()
    selected=r.rid
    const history=r.history.map(h=>{
      const price=Number.isSafeInteger(h.price)?routineEUR(h.price):''
      const text=price?h.message.replace(/^[\d\s.,]+€ · /,''):h.message
      return `<div class="routineLog"><small>${esc(routineDate(h.at))}</small>
        <div class="routineRecord">${price?`<strong class="routinePrice">${esc(price)}</strong>`:''}
        <div class="value${h.status==='error'?' red':''}">${esc(text)}</div>${difference(h)}</div></div>`
    }).join('')
    show('detail','Atividade da automatização',`
      <div class="routineTools">${back()}<div class="fill"></div>${pause(r)}
        ${!r.running&&(r.enabled||completed(r))?button('Run','Executar agora',r.rid,'primary'):''}
      </div>
      ${info(r)}
      <div class="routineTools"><strong>${status(r)}</strong>
        ${r.last&&!r.running?'<small>Última · '+esc(routineDate(r.last))+'</small>':''}
        ${r.enabled&&r.next&&!r.running?'<small>Próxima execução · '+esc(routineDate(r.next))+'</small>':''}
      </div>
      ${r.message&&r.message!==r.history[0]?.message?`<small class="value">${esc(r.message)}</small>`:''}
      ${r.followAt?`<small>Lembrete agendado · ${esc(routineDate(r.followAt))}</small>`:''}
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
    const file=kind==='file', site=kind==='site', digest=kind==='digest'
    const projects=state.projects.filter(p=>!file||p.folder)
    if(!projects.length||((r.rid||fromDescription)&&!projects.some(p=>p.id===scope))){
      show('folder','Vigiar um ficheiro','<p>Primeiro, associa uma pasta a um projeto nas definições desse projeto. Depois volta aqui para escolher o ficheiro.</p><div class="bar">'+back()+'</div>')
      return
    }
    const fields=site?`
      <label for="routineUrl">Página pública · HTTPS</label>
      <input id="routineUrl" type="url" spellcheck="false" autocomplete="off" maxlength="2048" placeholder="https://exemplo.pt/novidades" value="${esc(r.url)}">
      <small>Usa o endereço final da página. Evita ligações privadas ou com códigos de acesso.</small>
      <div class="routineColumns">
        <div><label for="routineTerm">Expressão · opcional</label>
          <input id="routineTerm" maxlength="100" placeholder="Ex. Inscrições abertas" value="${esc(r.term)}"></div>
        <div><label for="routinePrice">Preço abaixo de (€) · opcional</label>
          <input id="routinePrice" inputmode="decimal" maxlength="12" placeholder="Ex. 299,99"
            value="${r.priceBelow?(r.priceBelow/100).toFixed(2).replace('.',','):''}"></div>
      </div>
      <small id="routineCondition" aria-live="polite"></small>`:file?`
      <label for="routinePath">Ficheiro de texto ou código</label>
      <input id="routinePath" spellcheck="false" maxlength="512" placeholder="Ex. Notas/ideias.md" value="${esc(r.path)}">
      <small>Indica o caminho a partir de <span id="routineFolder"></span>. O ficheiro é consultado apenas para detetar alterações.</small>`:digest?`
      <small>Inclui a atividade das automatizações deste projeto desde a ativação ou o último resumo.</small>`:`
      <label for="routineNote">Mensagem · opcional</label>
      <textarea id="routineNote" rows="3" maxlength="320" placeholder="O que queres recordar?">${esc(r.note)}</textarea>`
    show('editor',r.rid?'Editar automatização':routineKinds[kind][1],`
      <div class="routineFields" data-kind="${kind}" data-rid="${esc(r.rid)}">
        <div class="routineColumns">
          <div><label for="routineName">Nome</label><input autofocus id="routineName" maxlength="64" placeholder="${site?'Ex. Novidades do festival':file?'Ex. Alterações nas notas':digest?'Ex. Resumo da semana':'Ex. Rever as despesas'}" value="${esc(r.name)}"></div>
          <div><label for="routineProject">Projeto</label><select id="routineProject" ${r.rid?'disabled':''}>${projects.map(p=>option(p.id,p.name)).join('')}</select></div>
        </div>${fields}
        <div class="routineColumns">
          <div><label for="routineSchedule">Frequência</label><select id="routineSchedule">
            ${digest?'':'<option value="interval">Intervalo regular</option><option value="once">Uma vez</option>'}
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
        ${site||file?`<details class="routineOptions" ${r.keepDiff||r.followMinutes?'open':''}>
          <summary>Comparar texto e voltar a avisar</summary>
          <label><input id="routineKeepDiff" type="checkbox" ${r.keepDiff?'checked':''}>
            <span>Guardar excertos para ver alterações<small>Pode incluir texto privado. Os excertos ficam no histórico local da automatização.</small></span></label>
          <div id="routineFollow">
            <label for="routineFollowMinutes">Voltar a avisar após</label>
            <input id="routineFollowMinutes" type="number" step="1" min="15" max="10080" placeholder="Nunca" value="${Number(r.followMinutes)||''}">
            <span>minutos</span>
            <small>De 15 a 10 080 minutos. Só fica um lembrete agendado de cada vez. Deixa em branco para desativar.</small>
          </div>
        </details>`:''}
      </div>
      <div class="bar">${back()}${button('Preview','Rever autorização','','primary','safety')}</div>`)
    const schedule=$('#routineSchedule'), picker=$('#routineProject')
    if(projects.some(p=>p.id===scope))picker.value=scope
    if(file){
      picker.oninput=()=>$('#routineFolder').textContent=project(picker.value).folder
      picker.oninput()
    }
    if(site){
      const price=$('#routinePrice'),term=$('#routineTerm')
      price.oninput=term.oninput=()=>{
        $('#routineCondition').textContent=price.value.trim()?
          'A automatização avisa se o preço inicial for inferior ao limite ou se descer abaixo dele. A página deve ter um preço em euros inequívoco'+
            (term.value.trim()?' até 80 caracteres após a expressão.':'. Se houver vários, indica uma expressão antes do preço.'):
          term.value.trim()?'A automatização avisa quando a expressão aparece ou desaparece.':
            'Sem filtros, a automatização avisa quando o texto da página muda. A leitura é feita sem JavaScript.'
      }
      price.oninput()
    }
    $('#routineDay').value=String(d.getDay())
    schedule.value=r.schedule||(kind==='reminder'?'once':digest?'daily':'interval')
    schedule.oninput=()=>{
      $$('[data-when]').forEach(el=>el.hidden=!el.dataset.when.includes(schedule.value))
      if(site||file)$('#routineFollow').hidden=schedule.value==='once'
      $('#routineTiming').textContent=schedule.value==='interval'?'De 15 a 10 080 minutos. A primeira execução é imediata.':'O Orchard usa a data e a hora locais deste Mac.'
    }
    schedule.oninput()
  }
  function readForm(){
    const val=name=>$('#routine'+name).value.trim()
    const {kind,rid}=panel.querySelector('.routineFields').dataset
    const item={pid:val('Project'),kind,name:val('Name'),schedule:val('Schedule')}
    if(!item.name)throw Error('Dá um nome à automatização.')
    if(rid)item.rid=rid
    if(kind==='site'){
      const price=val('Price')
      if(price){
        if(!/^\d{1,9}(?:[.,]\d{1,2})?$/.test(price))throw Error('Indica o preço em euros, por exemplo 299,99.')
        const [euros,cents='']=price.split(/[.,]/)
        item.priceBelow=Number(euros)*100+Number(cents.padEnd(2,'0'))
        if(!item.priceBelow)throw Error('Escolhe um preço acima de zero.')
      }
      Object.assign(item,{url:val('Url'),term:val('Term')})
    }
    else if(kind==='file')item.path=val('Path')
    else if(kind==='reminder')item.note=val('Note')
    if(kind==='site'||kind==='file'){
      item.keepDiff=$('#routineKeepDiff').checked
      if(item.schedule!=='once'){
        const input=$('#routineFollowMinutes')
        if(!input.validity.valid)throw Error('Indica um intervalo de 15 a 10 080 minutos para o lembrete.')
        item.followMinutes=Number(val('FollowMinutes'))
      }
    }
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
    show('review','Autorizar esta automatização?',`
      ${info(r,data.permission)}
      <div class="routinePermission"><strong>${esc(data.when)}</strong><div class="value">${esc(data.permission)}</div></div>
      ${(r.kind==='file'||r.kind==='site'&&!r.term&&!r.priceBelow)?'<small>A primeira leitura estabelece uma referência. '+(r.schedule==='once'?'Para comparar, volta a executar a automatização manualmente.':'Recebes um aviso se o conteúdo mudar depois disso.')+'</small>':''}
      ${r.rid?'<small>Ao guardar, a automatização volta a ficar ativa. O histórico e a referência anteriores serão apagados.</small>':''}
      ${guide()}
      <div class="bar">${back()}${button('Approve','Autorizar e ativar','','primary','check')}</div>`)
  }
  function confirm(r,operation){
    const [title,note,label]={
      Run:['Executar agora?',r.schedule==='once'&&r.enabled?'Esta execução substitui a que estava agendada.':'A automatização fará uma execução adicional agora.','Executar agora'],
      Resume:['Retomar a automatização?','A autorização volta a estar ativa para esta tarefa.','Retomar'],
      Delete:['Revogar e apagar?','A automatização deixa de executar esta tarefa. O histórico de verificações e os avisos serão apagados.','Revogar e apagar']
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
    if(initial){
      const start=initial
      initial=''
      if(start==='settings')return settings()
      if(start==='unread'&&summary.unread)filter='unread'
    }
    if(selected)detail(find(selected))
    else list()
  }
  function handle(a,id){
    const r=find(id)
    switch(a){
      case 'List':return rpc('routineList').then(update)
      case 'Filter':filter=id;return list()
      case 'New':return templates()
      case 'Settings':return settings()
      case 'Background':case 'Notifications':return togglePreference('routine'+a)
      case 'Describe':return describe()
      case 'Example':{
        const field=$('#routineDescription')
        field.value=routineExamples[Number(id)]
        field.focus()
        return
      }
      case 'Draft':{
        description=$('#routineDescription').value.trim()
        if(!description)throw Error('Descreve a tarefa e indica quando a queres executar.')
        return rpc('routineDraft',{pid,text:description}).then(item=>{
          if(!active()||view!=='describe')return
          if(!Object.hasOwn(routineKinds,item.kind)||item.rid||item.pid!==pid)throw Error('Revê a tarefa e o projeto.')
          fromDescription=true
          editor(item)
        })
      }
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
        if((view==='editor'||view==='folder')&&fromDescription)return describe()
        if(view==='describe')return templates()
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
