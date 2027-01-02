'use strict'

// Automatizações. Só a revisão da regra permite obter um token para a ativar.
const routineKinds={
  site:['globe',uiText('Vigiar um site','Monitor a website'),uiText('Segue um preço, uma expressão ou o texto de uma página.','Track a price, phrase or the text of a page.')],
  reminder:['clock',uiText('Criar lembrete','Create a reminder'),uiText('Recebe um aviso uma vez ou com a frequência que escolheres.','Get a one-time alert or set a repeating schedule.')],
  file:['doc',uiText('Vigiar um ficheiro','Monitor a file'),uiText('Acompanha alterações num ficheiro de texto ou código do projeto.','Track changes to a text or code file in the project.')],
  digest:['book',uiText('Resumir atividade','Summarize activity'),uiText('Recebe um resumo diário ou semanal das automatizações de um projeto.','Get a daily or weekly summary of project automations.')]
}
const routineExamples=[
  uiText('Lembra-me de rever as despesas amanhã às 09:00','Remind me to review expenses tomorrow at 09:00'),
  uiText('Vigia https://exemplo.pt/produto todos os dias às 10:00 e avisa-me se o preço baixar dos 300 €','Monitor https://example.com/product daily at 10:00 and alert me if the price drops below €300'),
  uiText('Vigia o ficheiro «Notas/agenda.md» a cada 30 minutos','Monitor the file “Notes/agenda.md” every 30 minutes'),
  uiText('Resumo semanal à sexta-feira às 18:00','Weekly summary on Friday at 18:00')
]
const routineDays=[uiText('domingo','Sunday'),uiText('segunda-feira','Monday'),uiText('terça-feira','Tuesday'),uiText('quarta-feira','Wednesday'),uiText('quinta-feira','Thursday'),uiText('sexta-feira','Friday'),uiText('sábado','Saturday')]
const routineEUR=cents=>(cents/100).toLocaleString(uiLocale(),{style:'currency',currency:'EUR'})
const routinePad=n=>String(n).padStart(2,'0')
const routineClock=d=>routinePad(d.getHours())+':'+routinePad(d.getMinutes())
const routineDate=ms=>new Date(ms).toLocaleString(uiLocale(),{day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'})
function routineFrequency(r){
  const d=new Date(r.at)
  if(r.schedule==='weekly')return uiText('Semanal · ','Weekly · ')+routineDays[d.getDay()]+uiText(' às ',' at ')+routineClock(d)
  if(r.schedule==='daily')return uiText('Todos os dias às ','Daily at ')+routineClock(d)
  if(r.schedule==='once')return uiText('Uma vez · ','Once · ')+routineDate(r.at)
  if(r.minutes===60)return uiText('De hora a hora','Every hour')
  return uiText('A cada ','Every ')+(r.minutes%60===0?r.minutes/60+' h':r.minutes+' min')
}
function routineBadge(summary){
  const badge=$('#routineBadge')
  if(!badge)return
  const {active=0,unread=0}=summary||{}
  badge.hidden=!unread&&!active
  badge.classList.toggle('hasAlerts',!!unread)
  badge.textContent=unread||active||''
  badge.title=unread?(unread===1?uiText('1 aviso por ler','1 unread alert'):unread+uiText(' avisos por ler',' unread alerts')):(active===1?uiText('1 automatização ativa','1 active automation'):active+uiText(' automatizações ativas',' active automations'))
  badge.setAttribute('aria-label',badge.title)
}
function routineEvent(e){
  if(e.summary&&state){
    routineBadge(state.routines=e.summary)
    mesa.updateInbox()
  }
  if(e.alert&&!modal.open)showToast(uiText('Automatizações · Há um novo aviso para consultar.','Automations · You have a new alert.'))
  if(modal.open)$('#routinePanel')?.refresh()
}
function routineAction(a,id,el){
  if(a==='routines')return openRoutines()
  if(a==='routineCenter')return controlCenter.open()
  if(a==='routineInbox')return perform(async()=>{
    if(busy||sending||mic)throw Error(uiText('Termina primeiro a tarefa em curso.','Finish the current task first.'))
    if(pid!==id)await openChat(null,id)
    if(pid!==id)return
    if(modal.open)modal.close()
    await mesa.open({pid,intent:'inbox'})
  })
  return el.closest('#routinePanel')?.dispatchRoutine(a,id)
}

function openRoutines(initial='list'){
  dialog(uiText('Automatizações','Automations'),uiText('<div id="routinePanel"><div class="progress">A carregar automatizações…</div></div>','<div id="routinePanel"><div class="progress">Loading automations…</div></div>'),'routines',true)
  const panel=$('#routinePanel')
  const active=()=>panel.isConnected&&modal.open
  let view='list', rows=[], summary={}, selected='', waiting=false, dirty=false, preview=null, confirmation='', filter='all'
  let description='',fromDescription=false
  const find=id=>rows.find(r=>r.rid===id)
  const projectName=r=>project(r.pid)?.name||uiText('Projeto','Project')
  const option=(value,text)=>`<option value="${esc(value)}">${esc(text)}</option>`
  const button=(a,title,id='',cls='secondary',i='')=>`<button data-a="routine${a}" data-id="${esc(id)}" class="${cls}">${i?icon(i,16):''}${title}</button>`
  const back=()=>button('Back',uiText('Voltar','Back'))
  const mark=r=>`<span class="routineMark">${icon(routineKinds[r.kind][0],18)}</span>`
  const unread=n=>n?`<span class="routineUnread">${n===1?uiText('1 aviso','1 alert'):n+uiText(' avisos',' alerts')}</span>`:''
  const completed=r=>!r.enabled&&!r.next&&r.schedule==='once'
  const status=r=>r.running?uiText('Em curso','Running'):completed(r)?(r.status==='error'?uiText('Falhou','Failed'):uiText('Concluída','Completed')):!r.enabled?uiText('Em pausa','Paused'):r.status==='error'?uiText('Erro','Error'):uiText('Ativa','Active')
  const pause=r=>completed(r)?'':r.enabled?button('Pause',uiText('Pausar','Pause'),r.rid):button('Resume',uiText('Retomar','Resume'),r.rid)
  const guide=()=>'<div class="consentNote">'+icon('safety',17)+uiText('Mantém o computador acordado, o Orchard em execução e o cofre desbloqueado. Estas verificações e lembretes não usam o modelo nem executam comandos.</div>','Keep your computer awake, Orchard running and the vault unlocked. These checks and reminders do not use the model or run commands.</div>')
  function preferencesLink(){
    const bg=state.prefs.routineBackground, alerts=state.prefs.routineNotifications
    const boxes=(state.routines?.canvas||[]).map(entry=>`<button class="routineSettings" data-a="routineInbox" data-id="${esc(entry.pid)}">${icon('inbox',18)}
      <span>${uiText('Caixa da Mesa','Canvas inbox')} · ${esc(project(entry.pid)?.name||'')}</span>${unread(entry.count)}${icon('arrow',15)}</button>`).join('')
    return boxes+`<button class="routineSettings routineCenter" data-a="routineCenter">${icon('circuit',18)}
      <span>${uiText('Centro de controlo','Control Center')}</span><small>${uiText('Agentes, acessos e recursos','Agents, permissions and resources')}</small>${icon('arrow',15)}</button>
      <button class="routineSettings" data-a="routineSettings">${icon('settings',17)}
      <span>${uiText('Segundo plano e notificações','Background and notifications')}</span><small>${bg&&alerts?uiText('Ambos ativos','Both on'):bg?uiText('Segundo plano ativo','Background enabled'):alerts?uiText('Notificações ativas','Notifications enabled'):uiText('Desativados','Both off')}</small>${icon('arrow',15)}</button>`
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
    show('templates',rows.length?uiText('Nova automatização','New automation'):uiText('Automatizações','Automations'),`
      <button data-a="routineDescribe" class="routineDescribe">${icon('wand',21)}
        <span><strong>${uiText('Descrever tarefa','Describe a task')}</strong><small>${uiText('Escreve o que queres fazer e revê a proposta antes de autorizar.','Describe what you want to do and review the draft before granting permission.')}</small></span>${icon('arrow',17)}
      </button>
      <div class="routineTemplates">${choices}</div>${preferencesLink()}
      ${rows.length||summary.other?'<div class="bar">'+back()+'</div>':''}`)
  }
  function describe(){
    show('describe',uiText('Descrever tarefa','Describe a task'),`
      <p>${uiText('Indica a tarefa e o horário. A proposta é preparada neste computador. Podes editá-la antes de autorizar.','Enter the task and schedule. Orchard prepares the draft on this computer. You can edit it before granting permission.')}</p>
      <label for="routineDescription">${uiText('Pedido para ','Request for ')}${esc(project().name)}</label>
      <textarea autofocus id="routineDescription" rows="3" maxlength="600" placeholder="${esc(routineExamples[0])}">${esc(description)}</textarea>
      <div class="routineExamples"><small>${uiText('Experimenta um exemplo','Try an example')}</small>
        ${routineExamples.map((text,i)=>button('Example',esc(text),String(i),'routineExample','arrow')).join('')}
      </div>
      <div class="bar">${back()}${button('Draft',uiText('Preparar proposta','Create draft'),'','primary','wand')}</div>`)
  }
  function settings(){
    const toggle=(key,title,detail)=>`<div class="memoryHeader routineSwitch">
        <div><strong id="${key}Title">${title}</strong><small id="${key}Detail">${detail}</small></div>
        <button role="switch" aria-labelledby="${key}Title" aria-describedby="${key}Detail"
          data-a="${key}" aria-checked="${!!state.prefs[key]}"></button>
      </div>`
    const exit=state.platform==='desktop'?uiText('Volta a abrir pelo ícone do Orchard ou inicia a app de novo. Para parar, escolhe Sair no menu do ícone.','Click the Orchard icon or open the app again. To stop it, choose Quit from the icon menu.'):
      uiText('Para voltar à janela, clica no ícone do Orchard na Dock. Para sair, usa ⌘Q.','Click the Orchard icon in the Dock to return to the window. Press ⌘Q to quit.')
    show('settings',uiText('Segundo plano e notificações','Background and notifications'),`
      <p>${uiText('Estas opções aplicam-se a todos os projetos assim que as alterares.','These changes apply immediately to all projects.')}</p>
      ${toggle('routineBackground',uiText('Continuar ao fechar a janela','Keep running when the window closes'),
        uiText('O Orchard continua em execução e as automatizações autorizadas mantêm os horários e acessos. ','Orchard will keep running. Authorized automations retain their schedules and permissions. ')+exit)}
      ${toggle('routineNotifications',uiText('Notificações do sistema','System notifications'),
        uiText('O sistema mostra apenas um aviso genérico. Abre o Orchard para consultar a atividade.','Notifications show a generic alert. Open Orchard to view the activity.'))}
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
        status.textContent=uiText('A verificar a autorização do sistema…','Checking system permission…')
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
    if(!rows.length&&!summary.other&&!summary.canvas?.length)return templates()
    const {active,unread:count}=summary
    const tabs=[['all',uiText('Todas','All'),summary.total],['active',uiText('Ativas','Active'),active],['unread',uiText('Por ler','Unread'),count]]
    const entries=rows.filter(r=>filter==='active'?r.enabled:filter==='unread'?r.unread:true)
    const shown=entries.map(r=>{
      const next=r.enabled&&r.next&&!r.running?uiText('Próxima · ','Next · ')+routineDate(r.next):routineFrequency(r)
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
    const other=summary.other
    const extra=other&&filter!=='unread'?`<div class="routineOptions">
      <strong>${uiText('Outras tarefas','Other tasks')}</strong>
      <small>${uiText('Circuitos agendados','Scheduled circuits')} · ${other.circuits}
      · ${uiText('Regras ativas','Active rules')} · ${other.flows}
      · ${uiText('Em execução','Running')} · ${other.running}</small>
      <small>${uiText('Pausar todas interrompe os agentes e pausa os horários de todos os projetos.','Pause all stops agents and pauses schedules in all projects.')}</small></div>`:''
    show('list',uiText('Automatizações','Automations'),`
      <div class="routineTools">
        <div class="libraryFilters">${tabs.map(([v,label,n])=>`<button data-a="routineFilter" data-id="${v}" aria-pressed="${v===filter}">${label} ${n}</button>`).join('')}</div>
        <div class="fill"></div>${button('New',uiText('Nova automatização','New automation'),'','primary','plus')}
      </div>
      <div id="routineScroll">${(shown+extra)||(summary.canvas?.length&&filter!=='active'?'':uiText('<p class="placeholder">Sem automatizações neste filtro.</p>','<p class="placeholder">No automations match this filter.</p>'))}</div>
      ${preferencesLink()}
      ${active||count||other?.running?`<div class="bar">${count?button('ReadAll',uiText('Marcar avisos como lidos','Mark alerts as read')):''}<div class="fill"></div>${active||other?.running?button('PauseAll',uiText('Pausar todas','Pause all')):''}</div>`:''}`)
  }
  function info(r,permission=''){
    const folder=project(r.pid)?.folder
    const target=folder?folder+(/[\\/]$/.test(folder)?'':folder.includes('\\')?'\\':'/')+r.path:r.path
    const fields=[
      [uiText('Projeto','Project'),projectName(r)],[uiText('Automatização','Automation'),r.name],
      r.kind==='site'?[uiText('Página','Page'),r.url]:r.kind==='file'?[uiText('Ficheiro','File'),target]:
        r.kind==='digest'?[uiText('Resumo','Summary'),uiText('Atividade das automatizações deste projeto','Automation activity for this project')]:[uiText('Lembrete','Reminder'),r.note||r.name],
      r.kind==='site'?[uiText('Aviso','Alert'),r.priceBelow?uiText('Preço abaixo de ','Price below ')+routineEUR(r.priceBelow)+(r.term?uiText(' após «'+r.term+'»',' after “'+r.term+'”'):''):
        r.term?uiText('Aparece ou desaparece «'+r.term+'»','“'+r.term+'” appears or disappears'):uiText('Alteração no texto da página','Page text changes')]:null,
      r.keepDiff?[uiText('Excertos','Excerpts'),uiText('Guardar e comparar o texto neste computador','Save and compare text on this computer')]:null,
      r.followMinutes?[uiText('Lembrete','Reminder'),uiText('Voltar a avisar após ','Remind me again after ')+r.followMinutes+' min']:null,
      [uiText('Horário','Schedule'),routineFrequency(r)]
    ]
    // A autorização do serviço já inclui o endereço ou o caminho por extenso.
    const visible=fields.filter(f=>f&&(![uiText('Página','Page'),uiText('Ficheiro','File')].includes(f[0])||!permission.split('\n').includes(f[1])))
    return `<dl class="routineInfo">${visible.map(([k,v])=>`<dt>${k}</dt><dd class="value">${esc(v)}</dd>`).join('')}</dl>`
  }
  function difference(h){
    if(!h.diff)return ''
    const {before,after,truncated}=h.diff
    return `<details class="routineDiff" data-at="${esc(h.at)}">
      <summary>${uiText('Ver alterações','View changes')}</summary>
      <div class="routineBefore"><strong>${uiText('Antes','Before')}</strong><div class="value">${esc(before)}</div></div>
      <div class="routineAfter"><strong>${uiText('Depois','After')}</strong><div class="value">${esc(after)}</div></div>
      ${truncated?uiText('<small>Apenas parte do texto ficou guardada.</small>','<small>Only part of the text was saved.</small>'):''}
    </details>`
  }
  function detail(r){
    if(!r)return list()
    selected=r.rid
    const history=r.history.map(h=>{
      const price=Number.isSafeInteger(h.price)?routineEUR(h.price):''
      const text=price?h.message.replace(/^(?:[\d\s.,]+€|€[\d\s.,]+) · /,''):h.message
      return `<div class="routineLog"><small>${esc(routineDate(h.at))}</small>
        <div class="routineRecord">${price?`<strong class="routinePrice">${esc(price)}</strong>`:''}
        <div class="value${h.status==='error'?' red':''}">${esc(text)}</div>${difference(h)}</div></div>`
    }).join('')
    show('detail',uiText('Atividade da automatização','Automation activity'),`
      <div class="routineTools">${back()}<div class="fill"></div>${pause(r)}
        ${!r.running&&(r.enabled||completed(r))?button('Run',uiText('Executar agora','Run now'),r.rid,'primary'):''}
      </div>
      ${info(r)}
      <div class="routineTools"><strong>${status(r)}</strong>
        ${r.last&&!r.running?uiText('<small>Última · ','<small>Last · ')+esc(routineDate(r.last))+'</small>':''}
        ${r.enabled&&r.next&&!r.running?uiText('<small>Próxima execução · ','<small>Next run · ')+esc(routineDate(r.next))+'</small>':''}
      </div>
      ${r.message&&r.message!==r.history[0]?.message?`<small class="value">${esc(r.message)}</small>`:''}
      ${r.followAt?`<small>${uiText('Lembrete agendado · ','Reminder scheduled · ')}${esc(routineDate(r.followAt))}</small>`:''}
      <div class="routineTools"><strong>${uiText('Histórico recente','Recent history')}</strong><div class="fill"></div>
        ${r.unread?button('Read',uiText('Marcar como lido','Mark as read'),r.rid):''}
      </div>
      <div id="routineScroll">${history||uiText('<p class="placeholder">A aguardar a primeira execução.</p>','<p class="placeholder">Waiting for the first run.</p>')}</div>
      <div class="bar">${button('Delete',uiText('Revogar e apagar','Revoke and delete'),r.rid,'routineLink red','trash')}<div class="fill"></div>${button('Edit',uiText('Editar','Edit'),r.rid,'secondary','new')}</div>`)
  }
  function editor(r){
    const kind=r.kind, scope=r.pid||pid
    const scheduled=r.at&&(r.schedule!=='once'||r.at>Date.now())
    const d=new Date(scheduled?r.at:Date.now()+3600000)
    const date=d.getFullYear()+'-'+routinePad(d.getMonth()+1)+'-'+routinePad(d.getDate())
    const file=kind==='file', site=kind==='site', digest=kind==='digest'
    const projects=state.projects.filter(p=>!file||p.folder)
    if(!projects.length||((r.rid||fromDescription)&&!projects.some(p=>p.id===scope))){
      show('folder',uiText('Vigiar um ficheiro','Monitor a file'),uiText('<p>Primeiro, associa uma pasta a um projeto nas definições desse projeto. Depois volta aqui para escolher o ficheiro.</p><div class="bar">','<p>First, link a folder in the project settings. Then come back here to choose the file.</p><div class="bar">')+back()+'</div>')
      return
    }
    const fields=site?`
      <label for="routineUrl">${uiText('Página pública · HTTPS','Public page · HTTPS')}</label>
      <input id="routineUrl" type="url" spellcheck="false" autocomplete="off" maxlength="2048" placeholder="${uiText('https://exemplo.pt/novidades','https://example.com/news')}" value="${esc(r.url)}">
      <small>${uiText('Usa o endereço final da página. Evita ligações privadas ou com códigos de acesso.','Use the final page URL. Avoid private links or URLs with access codes.')}</small>
      <div class="routineColumns">
        <div><label for="routineTerm">${uiText('Expressão · opcional','Phrase · optional')}</label>
          <input id="routineTerm" maxlength="100" placeholder="${uiText('Ex. Inscrições abertas','e.g. Registration open')}" value="${esc(r.term)}"></div>
        <div><label for="routinePrice">${uiText('Preço abaixo de (€) · opcional','Price below (€) · optional')}</label>
          <input id="routinePrice" inputmode="decimal" maxlength="12" placeholder="${uiText('Ex. 299,99','e.g. 299.99')}"
            value="${r.priceBelow?(r.priceBelow/100).toFixed(2).replace('.',uiEnglish()?'.':','):''}"></div>
      </div>
      <small id="routineCondition" aria-live="polite"></small>`:file?`
      <label for="routinePath">${uiText('Ficheiro de texto ou código','Text or code file')}</label>
      <input id="routinePath" spellcheck="false" maxlength="512" placeholder="${uiText('Ex. Notas/ideias.md','e.g. Notes/ideas.md')}" value="${esc(r.path)}">
      <small>${uiText('Indica o caminho a partir de ','Enter the path relative to ')}<span id="routineFolder"></span>${uiText('. O ficheiro é consultado apenas para detetar alterações.','. Orchard checks the file only for changes.')}</small>`:digest?`
      <small>${uiText('Inclui a atividade das automatizações deste projeto desde a ativação ou o último resumo.','Includes automation activity for this project since activation or the previous summary.')}</small>`:`
      <label for="routineNote">${uiText('Mensagem · opcional','Message · optional')}</label>
      <textarea id="routineNote" rows="3" maxlength="320" placeholder="${uiText('O que queres recordar?','What do you want to remember?')}">${esc(r.note)}</textarea>`
    show('editor',r.rid?uiText('Editar automatização','Edit automation'):routineKinds[kind][1],`
      <div class="routineFields" data-kind="${kind}" data-rid="${esc(r.rid)}">
        <div class="routineColumns">
          <div><label for="routineName">${uiText('Nome','Name')}</label><input autofocus id="routineName" maxlength="64" placeholder="${site?uiText('Ex. Novidades do festival','e.g. Festival updates'):file?uiText('Ex. Alterações nas notas','e.g. Changes to notes'):digest?uiText('Ex. Resumo da semana','e.g. Weekly summary'):uiText('Ex. Rever as despesas','e.g. Review expenses')}" value="${esc(r.name)}"></div>
          <div><label for="routineProject">${uiText('Projeto','Project')}</label><select id="routineProject" ${r.rid?'disabled':''}>${projects.map(p=>option(p.id,p.name)).join('')}</select></div>
        </div>${fields}
        <div class="routineColumns">
          <div><label for="routineSchedule">${uiText('Frequência','Frequency')}</label><select id="routineSchedule">
            ${digest?'':uiText('<option value="interval">Intervalo regular</option><option value="once">Uma vez</option>','<option value="interval">Regular interval</option><option value="once">Once</option>')}
            <option value="daily">${uiText('Todos os dias','Daily')}</option><option value="weekly">${uiText('Todas as semanas','Weekly')}</option>
          </select></div>
          <div data-when="interval"><label for="routineMinutes">${uiText('Intervalo em minutos','Interval in minutes')}</label>
            <input id="routineMinutes" type="number" step="1" min="15" max="10080" value="${Number(r.minutes)||60}"></div>
          <div data-when="once"><label for="routineDate">${uiText('Data','Date')}</label><input type="date" id="routineDate" value="${date}"></div>
          <div data-when="weekly"><label for="routineDay">${uiText('Dia','Day')}</label><select id="routineDay">
            ${[1,2,3,4,5,6,0].map(n=>option(n,routineDays[n])).join('')}</select></div>
          <div data-when="once daily weekly"><label for="routineTime">${uiText('Hora local','Local time')}</label>
            <input type="time" id="routineTime" value="${routineClock(d)}"></div>
        </div>
        <small id="routineTiming"></small>
        ${site||file?`<details class="routineOptions" ${r.keepDiff||r.followMinutes?'open':''}>
          <summary>${uiText('Comparar texto e voltar a avisar','Compare text and send a reminder')}</summary>
          <label><input id="routineKeepDiff" type="checkbox" ${r.keepDiff?'checked':''}>
            <span>${uiText('Guardar excertos para ver alterações','Save excerpts to view changes')}<small>${uiText('Pode incluir texto privado. Os excertos ficam no histórico local da automatização.','Excerpts may contain private text. They stay in the local automation history.')}</small></span></label>
          <div id="routineFollow">
            <label for="routineFollowMinutes">${uiText('Voltar a avisar após','Remind me again after')}</label>
            <input id="routineFollowMinutes" type="number" step="1" min="15" max="10080" placeholder="${uiText('Nunca','Never')}" value="${Number(r.followMinutes)||''}">
            <span>${uiText('minutos','minutes')}</span>
            <small>${uiText('De 15 a 10 080 minutos. Só fica um lembrete agendado de cada vez. Deixa em branco para desativar.','From 15 to 10,080 minutes. Only one reminder can be pending at a time. Leave blank to disable.')}</small>
          </div>
        </details>`:''}
      </div>
      <div class="bar">${back()}${button('Preview',uiText('Rever autorização','Review permissions'),'','primary','safety')}</div>`)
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
          uiText('A automatização avisa se o preço inicial for inferior ao limite ou se descer abaixo dele. A página deve ter um preço em euros inequívoco','You will get an alert if the initial price is below the limit or if the price drops below it. The page must show one clear price in euros')+
            (term.value.trim()?uiText(' até 80 caracteres após a expressão.',' within 80 characters after the phrase.'):uiText('. Se houver vários, indica uma expressão antes do preço.','. If there are multiple prices, enter a phrase preceding the price.')):
          term.value.trim()?uiText('A automatização avisa quando a expressão aparece ou desaparece.','You will get an alert when the phrase appears or disappears.'):
            uiText('Sem filtros, a automatização avisa quando o texto da página muda. A leitura é feita sem JavaScript.','Without filters, you will get an alert when the page text changes. Orchard reads the page without JavaScript.')
      }
      price.oninput()
    }
    $('#routineDay').value=String(d.getDay())
    schedule.value=r.schedule||(kind==='reminder'?'once':digest?'daily':'interval')
    schedule.oninput=()=>{
      $$('[data-when]').forEach(el=>el.hidden=!el.dataset.when.includes(schedule.value))
      if(site||file)$('#routineFollow').hidden=schedule.value==='once'
      $('#routineTiming').textContent=schedule.value==='interval'?uiText('De 15 a 10 080 minutos. A primeira execução é imediata.','From 15 to 10,080 minutes. The first run starts immediately.'):uiText('O Orchard usa a data e a hora locais deste Mac.','Orchard uses the local date and time on this computer.')
    }
    schedule.oninput()
  }
  function readForm(){
    const val=name=>$('#routine'+name).value.trim()
    const {kind,rid}=panel.querySelector('.routineFields').dataset
    const item={pid:val('Project'),kind,name:val('Name'),schedule:val('Schedule')}
    if(!item.name)throw Error(uiText('Dá um nome à automatização.','Name the automation.'))
    if(rid)item.rid=rid
    if(kind==='site'){
      const price=val('Price')
      if(price){
        if(!/^\d{1,9}(?:[.,]\d{1,2})?$/.test(price))throw Error(uiText('Indica o preço em euros, por exemplo 299,99.','Enter the price in euros, such as 299.99.'))
        const [euros,cents='']=price.split(/[.,]/)
        item.priceBelow=Number(euros)*100+Number(cents.padEnd(2,'0'))
        if(!item.priceBelow)throw Error(uiText('Escolhe um preço acima de zero.','Choose a price above zero.'))
      }
      Object.assign(item,{url:val('Url'),term:val('Term')})
    }
    else if(kind==='file')item.path=val('Path')
    else if(kind==='reminder')item.note=val('Note')
    if(kind==='site'||kind==='file'){
      item.keepDiff=$('#routineKeepDiff').checked
      if(item.schedule!=='once'){
        const input=$('#routineFollowMinutes')
        if(!input.validity.valid)throw Error(uiText('Indica um intervalo de 15 a 10 080 minutos para o lembrete.','Choose a reminder interval between 15 and 10,080 minutes.'))
        item.followMinutes=Number(val('FollowMinutes'))
      }
    }
    if(item.schedule==='interval')item.minutes=Number(val('Minutes'))
    else{
      const time=val('Time')
      const d=new Date()
      if(!time)throw Error(uiText('Escolhe a hora.','Choose a time.'))
      if(item.schedule==='once'){
        if(!val('Date'))throw Error(uiText('Escolhe a data.','Choose a date.'))
        const [year,month,day]=val('Date').split('-').map(Number)
        d.setFullYear(year,month-1,day)
      }
      const weekly=item.schedule==='weekly'
      if(weekly)d.setDate(d.getDate()+(Number(val('Day'))+7-d.getDay())%7)
      const [hour,minute]=time.split(':').map(Number)
      d.setHours(hour,minute,0,0)
      if(item.schedule!=='once'&&d.getTime()<=Date.now())d.setDate(d.getDate()+(weekly?7:1))
      if(!Number.isFinite(d.getTime())||routineClock(d)!==time||d.getTime()<=Date.now())throw Error(uiText('Escolhe uma data e hora futuras válidas.','Choose a valid date and time in the future.'))
      item.at=d.getTime()
    }
    return item
  }
  function reviewRule(data){
    preview=data
    const r=data.item
    show('review',uiText('Autorizar esta automatização?','Allow this automation?'),`
      ${info(r,data.permission)}
      <div class="routinePermission"><strong>${esc(data.when)}</strong><div class="value">${esc(data.permission)}</div></div>
      ${(r.kind==='file'||r.kind==='site'&&!r.term&&!r.priceBelow)?uiText('<small>A primeira leitura estabelece uma referência. ','<small>The first check establishes a baseline. ')+(r.schedule==='once'?uiText('Para comparar, volta a executar a automatização manualmente.','Run the automation again manually to compare results.'):uiText('Recebes um aviso se o conteúdo mudar depois disso.','You will get an alert if the content changes after that.'))+'</small>':''}
      ${r.rid?uiText('<small>Ao guardar, a automatização volta a ficar ativa. O histórico e a referência anteriores serão apagados.</small>','<small>Saving will reactivate this automation and delete its previous history and baseline.</small>'):''}
      ${guide()}
      <div class="bar">${back()}${button('Approve',uiText('Autorizar e ativar','Allow and enable'),'','primary','check')}</div>`)
  }
  function confirm(r,operation){
    const [title,note,label]={
      Run:[uiText('Executar agora?','Run now?'),r.schedule==='once'&&r.enabled?uiText('Esta execução substitui a que estava agendada.','This run replaces the scheduled run.'):uiText('A automatização fará uma execução adicional agora.','The automation will run one extra time now.'),uiText('Executar agora','Run now')],
      Resume:[uiText('Retomar a automatização?','Resume automation?'),uiText('A autorização volta a estar ativa para esta tarefa.','This task will regain its permissions.'),uiText('Retomar','Resume')],
      Delete:[uiText('Revogar e apagar?','Revoke and delete?'),uiText('A automatização deixa de executar esta tarefa. O histórico de verificações e os avisos serão apagados.','The automation will stop running this task. Its history and alerts will be deleted.'),uiText('Revogar e apagar','Revoke and delete')]
    }[operation]
    confirmation={operation,rid:r.rid,from:view}
    show('confirm',title,`<p>${note}</p>${info(r)}
      ${operation!=='Delete'&&r.kind==='site'?uiText('<small>O Orchard vai aceder à página indicada pela Internet.</small>','<small>Orchard will access this page over the Internet.</small>'):''}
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
      if(start.rid&&find(start.rid))return detail(find(start.rid))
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
        if(!description)throw Error(uiText('Descreve a tarefa e indica quando a queres executar.','Describe the task and when you want it to run.'))
        return rpc('routineDraft',{pid,text:description}).then(item=>{
          if(!active()||view!=='describe')return
          if(!Object.hasOwn(routineKinds,item.kind)||item.rid||item.pid!==pid)throw Error(uiText('Revê a tarefa e o projeto.','Review the task and project.'))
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
