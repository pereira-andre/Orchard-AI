'use strict'

// Local overview. Reuse the Agent Canvas and task editors for changes to a grant.
const controlCenter=(()=>{
  const t=uiText
  const views=[
    ['tasks','clock',t('Tarefas','Tasks')],['activity','book',t('Histórico','History')],
    ['permissions','safety',t('Permissões','Permissions')],['resources','cpu',t('Recursos','Resources')]
  ]
  const labels={
    routine:t('Automatização','Automation'),flow:t('Regra do projeto','Project rule'),circuit:t('Circuito','Circuit'),
    canvas:t('Mesa de agentes','Agent Canvas'),agent:t('Agente','Agent')
  }
  const glyph=row=>row.kind==='routine'?routineKinds[row.subtype][0]:row.kind==='flow'?'branch':row.kind==='agent'?'brain':'circuit'
  const projectName=row=>project(row.pid)?.name||t('Projeto','Project')
  const action=(op,title,value='',className='secondary',symbol='')=>
    `<button class="${className}" data-cc="${op}" data-value="${esc(value)}">${symbol?icon(symbol,16):''}${esc(title)}</button>`
  const feedback=key=>({
    error:t('Erro','Error'),ok:t('Concluída','Completed'),stopped:t('Interrompida','Stopped'),
    rejected:t('Revisão recusada','Review rejected'),changed:t('Alteração','Change'),alert:t('Aviso','Alert')
  })[key]||t('Concluída','Completed')
  const badge=row=>row.running?t('Em curso','Running'):row.enabled?t('Ativa','Active'):
    row.paused||row.canResume?t('Em pausa','Paused'):row.kind==='circuit'?t('Sem horário','Unscheduled'):t('Terminada','Finished')
  const lastIssue=row=>row.failed?t('A última execução falhou','Last run failed'):row.rejected?feedback('rejected'):''
  const keyOf=row=>({key:row.key,pid:row.pid,version:row.version})
  const heading=row=>`<div class="cc-head">
    <span class="routineMark">${icon(glyph(row),18)}</span><div><strong>${esc(row.name)}</strong>
    <small>${esc(projectName(row))} · ${labels[row.kind]}</small></div></div>`
  const note=text=>`<p class="cc-note">${esc(text)}</p>`
  const stopTitle=t('Cancelar execução','Cancel run')
  const reviewTitle=t('Rever autorização','Review permission')
  const scheduleTitle=t('Agendar','Schedule')
  function open(){
    dialog(t('Centro de controlo','Control Center'),`<section id="routineControl">
      <div id="ccNav"></div><div id="ccBody">${t('A atualizar…','Refreshing…')}</div>
      <div id="ccFooter"></div><div id="ccNotice" role="status"></div>
    </section>`,'control',true)
    const panel=$('#routineControl'), nav=$('#ccNav'), body=$('#ccBody'), footer=$('#ccFooter'), notice=$('#ccNotice')
    const active=()=>panel.isConnected&&modal.open
    let view='tasks', filter='all', scope='', data=null, detail=null, review=null, timer, sequence=0, waiting=false
    const rows=()=>data.rows.filter(row=>!scope||row.pid===scope)
    const find=key=>data.rows.find(row=>row.key===key)
    const back=()=>action('back',t('Voltar','Back'),'','cc-link','back')
    const date=at=>at>data.now?routineDate(at):t('Em fila','Queued')
    const before=()=>body.querySelector('.cc-scroll')
    function task(row){
      const parts=[projectName(row),labels[row.kind]]
      if(row.step)parts.push(row.step)
      else if(row.due)parts.push(t('Próxima · ','Next · ')+date(row.due))
      else if(row.last)parts.push(routineDate(row.last))
      const issue=lastIssue(row)
      return `<div class="cc-row">
        <button data-cc="details" data-value="${esc(row.key)}">
          <span class="routineMark">${icon(glyph(row),17)}</span>
          <span class="cc-name"><strong class="ell">${esc(row.name)}</strong><small class="ell">${esc(parts.join(' · '))}</small>
          ${row.detail?`<small class="ell">${esc(row.detail)}</small>`:''}
          ${issue?`<small class="ell red">${issue}</small>`:''}</span>
          <span class="cc-status ${row.running||row.enabled?'cc-on':''}">${row.running?'<i class="spinner"></i>':''}${badge(row)}</span>
          ${icon('arrow',15)}
        </button>
        ${row.running?action('cancel',stopTitle,row.key,'secondary red','stop'):
          view==='permissions'&&row.enabled?action('pause',t('Revogar','Revoke'),row.key):''}
      </div>`
    }
    function tasks(list){
      const groups=[
        ['all',t('Todas','All'),list],['running',t('Em curso','Running'),list.filter(r=>r.running)],
        ['next',t('Agendadas','Scheduled'),list.filter(r=>r.enabled)],
        ['errors',t('Com erro','Failed'),list.filter(r=>r.failed)]
      ]
      const shown=groups.find(g=>g[0]===filter)[2]
      const order=row=>filter==='next'?0:row.running?0:row.failed?1:row.enabled?2:3
      const entries=[...shown].sort((a,b)=>order(a)-order(b)||(a.due||Infinity)-(b.due||Infinity)||b.last-a.last)
      return `<div class="cc-counts">${groups.map(([k,label,items])=>
        `<button data-cc="filter" data-value="${k}" aria-pressed="${filter===k}"><strong>${items.length}</strong>
          <span>${label}</span></button>`).join('')}</div>
        <div class="cc-scroll">${entries.map(task).join('')||note(list.length?t('Não há tarefas neste filtro.','No tasks match this filter.'):
          t('Cria uma automatização, regra ou circuito para acompanhar as execuções aqui.','Create an automation, rule or circuit to track its runs here.'))}</div>`
    }
    function activity(){
      const entries=data.events.map(e=>{
        const error=e.status==='error'||e.state==='Erro'||e.state==='Error'
        return `<div class="cc-event"><div><strong>${esc(e.label)}</strong>
          <small>${esc(projectName(e))} · ${routineDate(e.at)} · <span class="${error?'red':''}">${esc(e.state||feedback(e.status))}</span></small>
          ${e.detail?`<span class="cc-text">${esc(e.detail)}</span>`:''}</div>
          ${e.key?action('details',t('Ver tarefa','View task'),e.key):''}</div>`
      }).join('')
      return `<div class="cc-events cc-scroll">${entries||note(t('Ainda não há atividade registada.','No activity recorded yet.'))}</div>`
    }
    function permissions(list){
      const {phone,guardian,background}=data.sessions
      const access=list.filter(r=>r.enabled||r.running)
      const capabilities={chat:t('Conversa','Chat'),books:t('Passagens','Passages'),agents:t('Agentes','Agents'),approve:t('Aprovações','Approvals')}
      const option=(name,summary,button)=>`<div class="cc-event"><div><strong>${name}</strong><small>${esc(summary)}</small></div>${button}</div>`
      return `<div class="cc-access cc-scroll">
        <h3>${t('Acessos das tarefas','Task access')}</h3>
        ${note(t('Abre uma tarefa para ver os acessos. Revogar interrompe a execução e desativa o horário.','Open a task to inspect its access. Revoking stops the run and disables the schedule.'))}
        ${access.map(task).join('')||note(t('Sem tarefas autorizadas neste filtro.','No authorized tasks match this filter.'))}
        <h3>${t('Neste computador','On this computer')}</h3>
        ${option(t('Segundo plano','Background operation'),background?t('Ativo com a janela fechada','Enabled with the window closed'):t('Desativado','Disabled'),
          action('settings',t('Gerir','Manage')))}
        ${option('Guardian',guardian?t('Observação local desta sessão','Local monitoring for this session'):t('Desativado','Disabled'),
          guardian?action('guardianStop',t('Parar','Stop')):'')}
        ${option('Orchard Remote',phone?[projectName(phone),...phone.caps.map(c=>capabilities[c]||c)].join(' · '):t('Sem sessão ativa','No active session'),
          phone?action('remoteStop',t('Terminar sessão','End session')):'')}
      </div>`
    }
    function resources(){
      const r=data.resources
      const size=m=>m==null?'—':m<1024?m+' MiB':(m/1024).toLocaleString(uiLocale(),{maximumFractionDigits:1})+' GiB'
      const model=id=>id?modelLabel(id):t('Nenhum','None')
      const metric=(label,value,info)=>`<div class="cc-metric"><small>${label}</small><strong>${esc(value)}</strong><small>${esc(info)}</small></div>`
      return `<div class="cc-resources cc-scroll"><div class="cc-metrics">
        ${metric(t('Memória disponível','Available memory'),size(r.availableMiB),size(r.ramMiB)+' '+t('no total','total'))}
        ${metric(t('Espaço livre','Free space'),size(r.freeMiB),t('Disco dos dados locais','Local data drive'))}
        ${metric(t('CPU do serviço','Service CPU'),r.cpu==null?'…':r.cpu.toLocaleString(uiLocale())+'%',t('100% por núcleo','100% per core'))}
        ${metric(t('Pico de memória','Peak memory'),size(r.peakMiB),t('Serviço Orchard','Orchard service'))}
      </div>
      <div class="cc-event">${icon('cpu',20)}<div><strong>${t('Em memória','In memory')} · ${esc(model(r.loaded))}</strong>
      <small>${t('Modelo predefinido','Default model')} · ${esc(model(r.selected))}</small></div></div>
      ${note(t('A CPU e o pico de memória medem o serviço local, sem os motores externos. A memória disponível é uma estimativa do sistema.','CPU and peak memory cover the local service, excluding external engines. Available memory is a system estimate.'))}
      </div>`
    }
    function controls(row){
      const buttons=[]
      const runLabel=row.failed?t('Tentar de novo','Retry'):t('Executar agora','Run now')
      if(row.kind==='routine')buttons.push(action('edit',t('Ver automatização','View automation')))
      if(row.kind==='circuit')buttons.push(action('open',t('Abrir na Mesa','Open on canvas')))
      if(row.enabled)buttons.push(action('pause',view==='permissions'?t('Revogar','Revoke'):t('Pausar','Pause')))
      if(row.running)buttons.push(action('cancel',stopTitle,'','secondary red','stop'))
      else if(row.canResume&&!row.enabled)buttons.push(action('resume',t('Retomar','Resume'),'','primary'))
      else {
        if(row.kind==='circuit'&&!row.enabled)buttons.push(action('schedule',scheduleTitle))
        buttons.push(action('run',runLabel,'','primary','play'))
      }
      return buttons.join('')
    }
    function showDetail(){
      const {item:r,history,access}=detail
      const frequency=r.schedule==='once'&&!r.at?t('Uma vez','Once'):r.schedule&&routineFrequency(r)
      const timings=[badge(r),r.step,frequency,r.due&&t('Próxima · ','Next · ')+date(r.due),lastIssue(r)].filter(Boolean)
      const logs=history.map((h,i)=>`<details ${i===0?'open':''}><summary class="${h.status==='error'?'red':''}">
        ${routineDate(h.at)} · ${esc(feedback(h.status))}</summary>
        <div class="cc-text">${esc(h.message||t('Apenas o resultado mais recente fica guardado.','Only the latest result is kept.'))}</div></details>`).join('')
      nav.innerHTML=`<div class="cc-tools">${back()}<span class="fill"></span>${action('refresh',t('Atualizar','Refresh'),'','cc-link','retry')}</div>`
      body.innerHTML=`<div class="cc-scroll">${heading(r)}
        ${note(timings.join(' · '))}
        <h3>${t('Acessos','Access')}</h3>
        <div class="cc-text">${esc(access||t('Apenas processamento local.','Local processing only.'))}</div>
        <h3>${t('Últimos resultados','Recent results')}</h3>
        ${logs||note(t('Ainda sem resultados.','No results yet.'))}</div>`
      footer.innerHTML=`<div class="cc-tools">${controls(r)}</div>`
    }
    function showReview(){
      const r=review.item
      const when=review.intent==='resume'?
        routineFrequency(r)+' · '+t('Próxima execução · ','Next run · ')+routineDate(review.due):
        r.enabled&&r.schedule==='once'?t('Executar agora em vez da hora agendada.','Run now in place of the scheduled run.'):
          t('Autorizar apenas esta execução.','Allow this run only.')
      nav.innerHTML=back()
      body.innerHTML=`<div class="cc-scroll">${heading(r)}<h3>${reviewTitle}</h3>
        ${note(when)}<div class="cc-text">${esc(review.access)}</div></div>`
      footer.innerHTML=`<div class="cc-tools">${action('confirm',review.intent==='run'?
         t('Autorizar e executar','Allow and run'):t('Autorizar e retomar','Allow and resume'),'','primary')}</div>`
    }
    function render(){
      const navItems=views.map(([name,symbol,label])=>
        `<button data-cc="tab" data-value="${name}" aria-pressed="${view===name}">${icon(symbol,16)}${label}</button>`).join('')
      const projects=state.projects.map(p=>`<option value="${esc(p.id)}" ${scope===p.id?'selected':''}>${esc(p.name)}</option>`).join('')
      nav.innerHTML=`<div class="cc-tools"><div class="cc-tabs">${navItems}</div>${view==='resources'?'':`<select id="ccProject" aria-label="${t('Projeto','Project')}">
        <option value="">${t('Todos os projetos','All projects')}</option>${projects}</select>`}</div>`
      body.innerHTML=({tasks,activity,permissions,resources})[view](rows())
      footer.innerHTML=`<div class="cc-tools">
        ${action('automations',t('Automatizações','Automations'),'','cc-link','back')}
        <div class="fill"></div>
        ${action('refresh',t('Atualizar','Refresh'),'','cc-link','retry')}
        ${data.rows.some(r=>r.running||r.enabled)?action('all',t('Pausar todos os projetos','Pause all projects')):''}
      </div>`
    }
    function schedule(){
      clearTimeout(timer)
      if(!active()||review||(!detail&&view==='activity'))return
      if(detail&&!detail.item.running)return
      timer=setTimeout(()=>reload(true).catch(error=>{if(active())notice.textContent=error.message}),view==='resources'?2000:4500)
    }
    async function reload(quiet=false,key=''){
      if(!active()||review||quiet&&waiting)return
      const seq=++sequence
      clearTimeout(timer)
      const response=await rpc('routineControl',{view,pid:scope})
      if(!active()||seq!==sequence)return
      if(quiet&&!detail&&view!=='resources'&&JSON.stringify(data.rows)===JSON.stringify(response.rows)
        &&JSON.stringify(data.sessions)===JSON.stringify(response.sessions)&&!response.rows.some(r=>r.due>data.now&&r.due<=response.now)){
        data=response
        return schedule()
      }
      let record=null
      const row=response.rows.find(r=>r.key===(key||detail?.item.key))
      if(row)record=await rpc('routineControlRead',keyOf(row))
      if(!active()||seq!==sequence)return
      const top=before()?.scrollTop||0
      const current=document.activeElement
      const focused=panel.contains(current)?current.dataset:null
      data=response
      detail=record
      if(detail)showDetail()
      else render()
      if(quiet&&before())before().scrollTop=top
      if(focused?.cc){
        const keep=[...panel.querySelectorAll('button')].find(b=>b.dataset.cc===focused.cc&&b.dataset.value===focused.value)
        keep?.focus({preventScroll:true})
      }else if(current?.id==='ccProject')$('#ccProject')?.focus({preventScroll:true})
      schedule()
    }
    function discard(){
      if(review){
        const {token}=review
        review=null
        rpc('routineControlReview',{intent:'discard',token}).catch(()=>{})
      }
      clearTimeout(timer)
      ++sequence
    }
    async function openCircuit(row,intent){
      if(busy||sending||mic)throw Error(t('Termina primeiro a tarefa em curso.','Finish the current task first.'))
      if(row.pid!==pid)await openChat(null,row.pid)
      if(pid!==row.pid)return
      if(modal.open)modal.close()
      return mesa.open({pid:row.pid,id:row.id,revision:row.revision,intent})
    }
    async function handle(op,value){
      const row=value&&['details','pause','cancel'].includes(op)?find(value):detail?.item
      switch(op){
        case 'automations':return openRoutines()
        case 'settings':return openRoutines('settings')
        case 'edit':return openRoutines({rid:row.id})
        case 'tab':view=value;filter='all';break
        case 'filter':filter=value;break
        case 'project':scope=value;break
        case 'details':detail=await rpc('routineControlRead',keyOf(row));if(active())showDetail();return
        case 'back':if(review)discard();else detail=null;break
        case 'pause':case 'cancel':
          await rpc(op==='pause'?'routineControlPause':'routineControlCancel',keyOf(row))
          notice.textContent=op==='pause'?t('Agendamento em pausa.','Schedule paused.'):t('Execução cancelada.','Run canceled.')
          break
        case 'all':
          await rpc('routinePauseAll')
          notice.textContent=t('Agentes interrompidos e horários em pausa.','Agents stopped and schedules paused.')
          break
        case 'guardianStop':case 'remoteStop':await rpc(op);break
        case 'open':case 'schedule':return openCircuit(row,op)
        case 'run':case 'resume':{
          if(row.kind==='circuit')return openCircuit(row,op)
          const res=await rpc('routineControlReview',{...keyOf(row),intent:op})
          review={...res,intent:op}
          if(!active())return discard()
          showReview()
          return
        }
        case 'confirm':{
          if(!review)return
          const {item,token,intent}=review
          review=null
          await rpc(intent==='resume'?'routineControlResume':'routineControlRun',{...keyOf(item),token})
          break
        }
      }
      return reload()
    }
    async function dispatch(op,value){
      if(waiting||!active())return
      waiting=true
      ++sequence
      clearTimeout(timer)
      notice.textContent=''
      try{await handle(op,value)}
      catch(e){
        if(!active())return
        notice.textContent=e.message
        if(!review)await reload().catch(()=>{})
      }finally{
        waiting=false
        schedule()
      }
    }
    panel.onclick=e=>{
      const button=e.target.closest('button[data-cc]')
      if(button&&!button.disabled&&(e.isTrusted||window.webkit?.messageHandlers?.test))dispatch(button.dataset.cc,button.dataset.value)
    }
    panel.onchange=e=>{if(e.target.id==='ccProject')dispatch('project',e.target.value)}
    modal.addEventListener('close',discard,{once:true})
    return dispatch('refresh')
  }
  return {open}
})()
