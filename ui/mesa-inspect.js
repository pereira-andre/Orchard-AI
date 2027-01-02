'use strict'

// Work only with the drawing, local inventory and measured throughput. Never
// request source contents, start a model or grant access from this panel.
function mesaInspect({call,openSheet,sheet,btn,graph,select,types,member,active}){
  const t=uiText
  const get=(obj,key)=>obj&&Object.hasOwn(obj,key)?obj[key]:null
  const number=n=>n.toLocaleString(uiLocale(),{maximumFractionDigits:1})
  const memory=mb=>mb>=1024?number(mb/1024)+' GiB':number(mb)+' MiB'
  const range=([lo,hi])=>lo===hi?String(lo):lo+'–'+hi
  function duration([lo,hi]){
    if(hi<1)return '< 1 s'
    const [unit,label]=hi>=3600?[3600,' h']:hi>=180?[60,' min']:[1,' s']
    const lower=Math.floor(lo/unit),upper=Math.ceil(hi/unit)
    return (lower?range([lower,upper]):'≤ '+upper)+label
  }

  // Group by longest path, not horizontal position. A level describes data
  // dependencies, not permission to execute all of its blocks concurrently.
  function phases(g,bound=false){
    const steps=new Map(g.nodes.map(n=>[n.id,{n,inputs:[],next:[],level:0,optional:bound}]))
    for(const edge of g.edges){
      steps.get(edge.to).inputs.push(edge)
      steps.get(edge.from).next.push(edge)
    }
    const rows=[]
    for(const row of steps.values()){
      row.pending=row.inputs.length
      if(!row.pending)rows.push(row)
    }
    const levels=[]
    for(const row of rows){
      const stage=levels[row.level]??(levels[row.level]=[])
      stage.push(row)
      for(const edge of row.next){
        const child=steps.get(edge.to)
        child.level=Math.max(child.level,row.level+1)
        if(!--child.pending){
          // A Merge can continue with any active input.
          child.optional=child.inputs.every(e=>steps.get(e.from).optional||e.port!=='out')
          rows.push(child)
        }
      }
    }
    return {levels,steps,rows}
  }

  function estimate(plan,concurrent){
    const total={steps:[0,0],time:[0,0],calls:[0,0],sites:[0,0],files:[0,0],images:[0,0],
      library:[0,0],deliveries:[0,0],timers:[0,0],models:new Map(),nested:0,pause:false,branch:false}
    const batch=[]
    function walk(rows,inner=false){
      for(const {n,optional} of rows){
        const count=(key,value=1)=>{
          if(!optional)total[key][0]+=value
          total[key][1]+=value
        }
        const cfg=n.config
        const elapsed=(lo,hi)=>{
          if(!optional)total.time[0]+=lo
          total.time[1]+=hi
        }
        count('steps')
        if(inner)total.nested++
        if(n.type==='subcircuit'&&cfg.design){
          walk(phases(JSON.parse(cfg.design),optional).rows,true)
        }else if(n.type==='agent'||n.type==='supervisor'){
          count('calls')
          const profile=cfg.member?member(cfg.member):null
          if(profile?.library)count('library')
          const key=cfg.member&&!profile?'':(profile||cfg).model||state.prefs.model
          const benchmark=get(state.performance,key)
          const speed=benchmark?.tps>0?benchmark.tps:null
          const latency=benchmark?.firstMs>0?benchmark.firstMs/1000:0
          const [low,high]=n.type==='agent'?[30,120]:[4,24]
          elapsed(low/(speed||20),latency+high/(speed||5))
          total.models.set(key,benchmark)
        }else if(['site','file','image'].includes(n.type)){
          count({site:'sites',file:'files',image:'images'}[n.type])
          const cost=n.type==='site'?[0.5,8]:[0.1,1]
          if(!inner&&concurrent.has(n.id))batch.push(cost)
          else elapsed(...cost)
        }else if(n.type==='approval'||(n.type==='wait'&&cfg.mode==='event')){
          total.pause=true
        }else if(n.type==='wait'){
          const secs=Number(cfg.seconds)
          if(cfg.mode==='timer'){count('timers',secs);elapsed(secs,secs)}
          else elapsed(0,secs)
        }else{
          if(['document','notify'].includes(n.type))count('deliveries')
          if(n.type==='library')count('library')
          if(n.type==='condition')total.branch=true
          elapsed(...(['document','library'].includes(n.type)?[0.1,1]:[0.01,0.1]))
        }
      }
    }
    walk(plan.rows)
    for(let i=0;i<batch.length;i+=3){
      const group=batch.slice(i,i+3)
      for(const k of [0,1])total.time[k]+=Math.max(...group.map(a=>a[k]))
    }
    return total
  }

  const name=n=>n.name||types[n.type][0]
  function metrics(data,stats){
    const metric=(title,val,symbol,key)=>'<div data-mi="'+key+'"><span>'+icon(symbol,14)+title+
      '</span><strong>'+esc(val)+'</strong></div>'
    const measured=[...data.models].map(([id,result])=>{
      const size=get(stats.sizes,id)
      const details=[size>0&&memory(size)+t(' no disco',' on disk'),
        result?.tps>0?number(result.tps)+' tokens/s':t('sem medição','no benchmark'),
        result?.memoryMiB>0&&memory(result.memoryMiB)+t(' no teste',' in benchmark')].filter(Boolean)
      return '<div class="mi-model">'+icon('cpu',15)+'<strong>'+esc(modelLabel(id))+'</strong><span>'+esc(details.join(' · '))+'</span></div>'
    }).join('')
    const modes=[
      ['files',t('Ficheiros','Files')],['images',t('Imagens','Images')],['sites',t('Sites','Websites')],
      ['library',t('Pesquisas na biblioteca','Library searches')],['timers',t('Temporizadores (s)','Timers (s)')]
    ]
    const items=modes.filter(([k])=>data[k][1]).map(([k,label])=>label+' · '+range(data[k]))
    const ram=[stats.ramMiB>0&&'RAM · '+memory(stats.ramMiB),
      Number.isFinite(stats.availableMiB)&&memory(stats.availableMiB)+t(' disponíveis',' available'),
      Number.isFinite(stats.freeMiB)&&memory(stats.freeMiB)+t(' livres no disco',' free on disk')].filter(Boolean)
    const assumptions=[
      t('Intervalo aproximado para uma passagem normal, sem contabilizar novas tentativas. Cada bloco local conta 0,01–0,1 s. Ficheiros, imagens, documentos e pesquisas contam 0,1–1 s. Cada site conta 0,5–8 s.',
        'Rough range for one standard pass, excluding retries. Allow 0.01–0.1 s per local block, 0.1–1 s per file, image, document or search, and 0.5–8 s per website.'),
      data.calls[1]&&t('Usamos 30–120 tokens por agente e 4–24 por supervisor. A velocidade vem do teste local com a latência inicial no extremo superior. Sem teste usamos 5–20 tokens/s. O carregamento, o contexto e a rede podem aumentar o tempo.',
        'Allow 30–120 tokens per agent and 4–24 per supervisor. We use local benchmark speed with first response latency at the upper end, or 5–20 tokens/s without a test. Loading, context and network delays can add time.'),
      data.branch&&t('Os intervalos incluem caminhos alternativos. O valor superior soma os dois ramos, mesmo quando só um pode correr.',
        'Ranges account for alternatives. The high estimate counts both branches even when only one can run.'),
      data.nested&&t('Os passos incluem os blocos incorporados. O diagrama mostra o circuito principal.',
        'Step counts include embedded blocks. The diagram shows the main circuit.'),
      t('Os temporizadores entram no cálculo. Para um aviso contamos até ao limite de espera. A duração real pode ficar fora deste intervalo.',
        'Timers are included. Alerts can take up to their timeout. Actual duration can fall outside this range.')
    ].filter(Boolean)
    return '<div class="mi-metrics">'+metric(t('Tempo previsto','Estimated time'),duration(data.time),'clock','duration')+
      metric(t('Passos','Steps'),range(data.steps),'circuit','steps')+
      metric(t('Chamadas à IA','Model calls'),range(data.calls),'brain','calls')+
      metric(t('Entregas','Deliveries'),range(data.deliveries),'bell','deliveries')+'</div>'+
      (data.pause?'<p class="mi-wait">'+t('Acresce o tempo de espera por aprovação ou sinal manual.','Allow extra time for manual approvals or signals.')+'</p>':'')+
      '<details class="mi-cost"><summary>'+t('Recursos e cálculo','Resources and assumptions')+'</summary>'+
      (items.length?'<div class="mi-tags">'+items.map(s=>'<span>'+s+'</span>').join('')+'</div>':'')+
      measured+(ram.length?'<p>'+ram.join(' · ')+'</p>':'')+
      assumptions.map(a=>'<p>'+a+'</p>').join('')+'</details>'
  }

  function diagram(plan,concurrent,errors){
    const names=(edges,key)=>edges.map(e=>name(plan.steps.get(e[key]).n)+
      (e.port==='yes'?t(' (sim)',' (yes)'):e.port==='no'?t(' (não)',' (no)'):'')).join(', ')
    const side=(label,edges,key)=>edges.length?label+' · '+names(edges,key):''
    const stage=(rows,index)=>'<div class="mi-lane"><small>'+t('Fase ','Stage ')+(index+1)+'</small>'+
      rows.map(({n,inputs,next})=>{
        const info=[side(t('Recebe de','From'),inputs,'from'),side(t('Envia para','To'),next,'to')].filter(Boolean).join('   /   ')
        const bad=errors.has(n.id)
        const extra=concurrent.has(n.id)?t(' · paralelo',' · parallel'):''
        const label=types[n.type][0]+extra
        return '<button type="button" class="mi-node'+(bad?' mi-bad':'')+'" data-mi-id="'+esc(n.id)+'" title="'+
          esc([name(n),label,info].filter(Boolean).join(' — '))+'" style="--mi-color:'+types[n.type][2]+'">'+
          icon(types[n.type][1],16)+'<span><strong>'+esc(name(n))+'</strong><small>'+esc(label)+'</small></span></button>'
      }).join('')+'</div>'
    const hint=errors.size?t('Revê os blocos assinalados','Review the highlighted blocks'):concurrent.size>1?
      t('Até '+Math.min(3,concurrent.size)+' leituras em paralelo','Up to '+Math.min(3,concurrent.size)+' parallel reads'):
      t('Execução sequencial','Sequential run')
    return '<div class="mi-title"><strong>'+t('Dependências','Dependencies')+'</strong><span>'+hint+'</span></div>'+
      '<div class="mi-scroll"><div class="mi-graph" style="--mi-count:'+plan.levels.length+'">'+
      '<svg aria-hidden="true"></svg>'+plan.levels.map(stage).join('')+'</div></div>'+
      '<div class="mi-selected" aria-live="polite"></div>'
  }

  function draw(plan,errors){
    const root=sheet.querySelector('.mi-graph')
    if(!root)return
    const buttons=new Map([...root.querySelectorAll('.mi-node')].map(b=>[b.dataset.miId,b]))
    const svg=root.querySelector('svg')
    const paths=[]
    for(const [id,{next}] of plan.steps){
      for(const edge of next){
        const path=document.createElementNS('http://www.w3.org/2000/svg','path')
        path.dataset.port=edge.port
        svg.append(path)
        paths.push({path,edge})
      }
    }
    const layout=()=>{
      const boxes=new Map([...buttons].map(([key,b])=>[key,{left:b.offsetLeft,
        right:b.offsetLeft+b.offsetWidth,center:b.offsetTop+b.offsetHeight/2}]))
      for(const {path,edge} of paths){
        const {right:x,center:y}=boxes.get(edge.from)
        const {left:end,center:z}=boxes.get(edge.to)
        const mid=(x+end)/2
        path.setAttribute('d','M'+x+' '+y+' C'+mid+' '+y+' '+mid+' '+z+' '+end+' '+z)
      }
    }
    const resize=new ResizeObserver(()=>{
      if(!root.isConnected||!sheet.open)resize.disconnect()
      else layout()
    })
    resize.observe(root)
    layout()
    function choose(id){
      for(const [key,b] of buttons)b.setAttribute('aria-pressed',String(key===id))
      for(const {path,edge} of paths)path.classList.toggle('mi-active',edge.from===id||edge.to===id)
      const target=buttons.get(id)
      sheet.querySelector('.mi-selected').innerHTML='<div>'+esc(target.title)+'</div>'+jump(id)
    }
    for(const [id,b] of buttons){
      b.addEventListener('click',()=>choose(id))
      b.addEventListener('focus',()=>choose(id))
    }
    const first=[...errors].find(k=>buttons.has(k))||plan.rows.find(r=>r.inputs.length>1)?.n.id||plan.rows[0]?.n.id
    if(first){
      choose(first)
      const b=buttons.get(first)
      if(errors.has(first)){
        const area=root.parentElement
        area.scrollLeft=b.offsetLeft+b.offsetWidth/2-area.clientWidth/2
        area.scrollTop=b.offsetTop+b.offsetHeight/2-area.clientHeight/2
      }
    }
  }

  const jump=id=>'<button type="button" data-m="inspectFocus" data-mi-id="'+esc(id)+'">'+
    t('Ver bloco','Show block')+icon('arrow',14)+'</button>'
  function problems(issues,g){
    if(!issues.length)return ''
    return '<section class="mi-issues">'+issues.map(issue=>{
      const n=g.nodes.find(b=>b.id===issue.node)
      const prefix=n?t('«'+name(n)+'» · ','“'+name(n)+'” · '):''
      const text=issue.message.startsWith(prefix)?issue.message.slice(prefix.length):issue.message
      return '<div><span>'+(n?'<strong>'+esc(name(n))+'</strong>':'')+esc(text)+'</span>'+(n?jump(n.id):'')+'</div>'
    }).join('')+'</section>'
  }

  async function open(){
    const g=graph(),target=sheet.firstElementChild
    if(!g.nodes.length)return
    let report,plan,counts
    const resources=rpc('modelResources').catch(()=>({}))
    try{
      report=await call('Check',{graph:g})
      plan=phases(g)
    }catch(error){
      report={issues:[{message:error.message}]}
    }
    const stats=await resources
    if(!active()||!sheet.open||sheet.firstElementChild!==target||graph()!==g)return
    const issues=report.issues
    const ids=new Set(!issues.length?report.parallelReads:[])
    const errors=new Set(issues.map(i=>i.node).filter(Boolean))
    const status=issues.length?
      t('A corrigir · ','Needs attention · ')+issues.length:
      t('Verificação concluída','Checks passed')
    if(!issues.length)counts=estimate(plan,ids)
    const headline='<div class="mi-status'+(issues.length?' mi-error':'')+'">'+icon(issues.length?'x':'check',17)+
      '<strong>'+status+'</strong><span>'+t('Sem executar o circuito','No blocks were run')+'</span></div>'
    const body='<section class="mi-panel">'+headline+problems(issues,g)+(counts?metrics(counts,stats):'')+
      (plan?diagram(plan,ids,errors):'')+'</section>'
    openSheet(t('Antes de executar','Before you run'),body,
      btn('runOptions','back',t('Voltar','Back'))+btn('copilot','wand',t('Copiloto','Copilot'),'','ms-primary'))
    if(plan)draw(plan,errors)
  }
  function focus(el){
    const id=el.dataset.miId
    if(!graph().nodes.some(n=>n.id===id))return
    sheet.close()
    select(id)
  }
  return {open,focus}
}
