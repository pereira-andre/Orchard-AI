'use strict'

// A read-only projection of completed runs. There is deliberately no Run or Advance request here.
function mesaHistory({call,openSheet,sheet,ask,active,types,labels}){
  const t=uiText, title=t('Histórico de execuções','Run history')
  const clearTitle=t('Limpar histórico de reprodução','Clear playback history')
  const q=selector=>sheet.querySelector(selector)
  const num=n=>n.toLocaleString(uiLocale(),{maximumFractionDigits:2})
  const duration=ms=>ms===0?'≤1 ms':ms<1000?num(ms)+' ms':ms<60000?num(ms/1000)+' s':
    Math.floor(ms/60000)+' min '+Math.floor(ms%60000/1000)+' s'
  const branch=port=>port==='yes'?t('Sim','Yes'):port==='no'?t('Não','No'):''
  const state=key=>labels[key]||t('Por executar','Not reached')
  const action=(key,symbol,label,show=false)=>
    '<button type="button" data-mh="'+key+'" title="'+esc(label)+'" aria-label="'+esc(label)+'">'+
    icon(symbol,16)+(show?esc(label):'')+'</button>'

  // Layering uses only numbered connection endpoints. Manual block labels are never required.
  function diagram({nodes,edges,events}){
    const W=138,H=64,G=60,P=20,D=92
    const points=nodes.map(()=>({level:0,n:0,links:[]}))
    for(const [a,b] of edges){points[a].links.push(b);points[b].n++}
    const ready=points.filter(p=>!p.n)
    for(const p of ready)for(const dest of p.links){
      const other=points[dest]
      other.level=Math.max(other.level,p.level+1)
      if(--other.n===0)ready.push(other)
    }
    const cols=[]
    for(const point of points)(cols[point.level]??=[]).push(point)
    const rows=Math.max(...cols.map(c=>c.length),2)
    const height=rows*D+P, width=cols.length*(W+G)-G+P*2
    for(const col of cols)col.forEach((p,i)=>{
      p.x=P+p.level*(W+G)
      p.y=(height-H)/2+(i-(col.length-1)/2)*D
    })
    const wires=edges.map(([a,b,port])=>{
      const x=points[a].x+W,y=points[a].y+H/2
      const u=points[b].x,v=points[b].y+H/2, mid=(x+u)/2
      const text=branch(port)
      return '<g><path d="M'+x+' '+y+' C'+mid+' '+y+' '+mid+' '+v+' '+u+' '+v+'"/>'+
        (text?'<text x="'+(u-18)+'" y="'+(v>y?v+16:v-10)+'">'+text+'</text>':'')+'</g>'
    }).join('')
    const index=new Map(events.map((e,i)=>[e.node,i]))
    const boxes=nodes.map((n,id)=>{
      const [name,symbol,color]=types[n.kind], p=points[id], i=index.get(id)
      const title=(i==null?'':(i+1)+' · ')+name+(n.nested?' · '+types.subcircuit[0]:'')
      return '<button class="mh-node" type="button" '+(i==null?'disabled':'data-mh="jump" data-index="'+i+'"')+
        ' title="'+esc(title)+'" style="--mh-color:'+color+';left:'+p.x+'px;top:'+p.y+'px">'+
        '<i>'+icon(symbol,16)+'</i><span><b>'+esc(name)+'</b><small></small></span></button>'
    }).join('')
    return '<div class="mh-viewport"><div class="mh-plot" style="width:'+width+'px;height:'+height+'px">'+
      '<svg aria-hidden="true" width="'+width+'" height="'+height+'">'+wires+'</svg>'+boxes+'</div></div>'
  }
  let timer=0, generation=0
  function stop(){
    clearInterval(timer);timer=0
    const play=q('[data-mh=play]')
    if(play){
      play.setAttribute('aria-label',play.title=t('Reproduzir','Play'))
      play.innerHTML=icon('play',16)
    }
  }
  sheet.addEventListener('close',()=>{if(!sheet.open){stop();generation++}})
  function render(anchor,row,trace){
    const {events,nodes,edges}=trace
    const selected=t('Passo','Step')
    const outcome=row.status==='done'?'good':'warn'
    const mode=trace.partial?t('Ensaio parcial','Partial test'):row.automatic?t('Agendada','Scheduled'):t('Manual','Manual')
    const indicator='<span class="mh-badge '+outcome+'">'+icon(row.status==='done'?'check':'stop',14)+esc(state(row.status))+'</span>'
    const summary='<div class="mh-summary">'+indicator+'<span>'+mode+' · '+duration(row.elapsed)+'</span></div>'
    const muted=t('A reprodução não executa blocos nem repete ações.','Playback never runs blocks or repeats actions.')
    const controls='<div class="mh-controls">'+action('prev','back',t('Passo anterior','Previous step'))+
      action('play','play',t('Reproduzir','Play'))+action('next','arrow',t('Passo seguinte','Next step'))+
      '<input type="range" min="1" max="'+events.length+'" aria-label="'+selected+'"><output></output></div>'
    anchor.innerHTML=summary+diagram(trace)+(events.length?controls+'<div class="mh-detail" role="status"></div>':
      '<p>'+t('A execução terminou antes do primeiro passo.','The run ended before the first step.')+'</p>')+
      '<small class="mh-hint">'+muted+'</small>'
    if(!events.length)return
    const slider=anchor.querySelector('input'), counter=anchor.querySelector('output')
    const viewport=anchor.querySelector('.mh-viewport')
    const display=anchor.querySelector('.mh-detail')
    const boxes=anchor.querySelectorAll('.mh-node'), wires=anchor.querySelectorAll('.mh-plot>svg>g')
    const play=q('[data-mh=play]')
    const prev=q('[data-mh=prev]'), next=q('[data-mh=next]')
    const index=new Map(events.map((e,i)=>[e.node,i]))
    let current=0
    function seek(i){
      current=Math.max(0,Math.min(i,events.length-1))
      const ev=events[current], node=nodes[ev.node]
      const text=(current+1)+' / '+events.length
      slider.value=current+1
      counter.textContent=text
      slider.setAttribute('aria-valuetext',selected+' '+text+' · '+types[node.kind][0])
      prev.disabled=current===0
      next.disabled=current===events.length-1
      if(next.disabled)stop()
      for(let j=0;j<boxes.length;j++){
        const pos=index.get(j), step=events[pos], box=boxes[j]
        const seen=pos<=current
        box.dataset.status=seen?step.status:''
        box.setAttribute('aria-current',pos===current?'step':'false')
        const detail=!seen?(pos===undefined?state(''):selected+' '+(pos+1)):
          step.status==='done'&&step.port?branch(step.port):step.status==='skipped'?t('Ignorado','Skipped'):state(step.status)
        box.querySelector('small').textContent=detail
      }
      edges.forEach(([a,b,p],i)=>{
        const source=index.get(a), dest=index.get(b), e=events[source]
        const used=source<=current&&e.status==='done'&&(p==='out'||e.port===p)
        wires[i].classList.toggle('mh-used',used)
        wires[i].classList.toggle('mh-ignored',!used&&dest<=current&&events[dest].status==='skipped')
      })
      const parts=[state(ev.status)]
      if(ev.port)parts.push(t('Ramo ','Branch ')+branch(ev.port))
      if(node.nested)parts.push(types.subcircuit[0])
      if(ev.waited)parts.push(t('Inclui espera','Includes waiting'))
      if(ev.status!=='skipped')parts.push(duration(ev.duration))
      display.innerHTML='<strong>'+esc(types[node.kind][0])+'</strong><span>'+esc(parts.join(' · '))+'</span>'+
        '<span class="mh-time">'+(ev.at?'+':'')+duration(ev.at)+'</span>'
      const b=boxes[ev.node]
      if(b.offsetLeft<viewport.scrollLeft||b.offsetLeft+b.offsetWidth>viewport.clientWidth+viewport.scrollLeft)
        viewport.scrollLeft=b.offsetLeft-(viewport.clientWidth-b.offsetWidth)/2
      if(b.offsetTop<viewport.scrollTop||b.offsetTop+b.offsetHeight>viewport.clientHeight+viewport.scrollTop)
        viewport.scrollTop=b.offsetTop-(viewport.clientHeight-b.offsetHeight)/2
    }
    slider.oninput=()=>{stop();seek(Number(slider.value)-1)}
    anchor.onclick=e=>{
      const b=e.target.closest('button[data-mh]')
      if(!b||b.disabled)return
      const wasPlaying=!!timer
      stop()
      switch(b.dataset.mh){
        case 'jump':return seek(Number(b.dataset.index))
        case 'prev':return seek(current-1)
        case 'next':return seek(current+1)
        case 'play':
          if(wasPlaying)return
          if(current===events.length-1)seek(0)
          if(events.length===1)return
          play.setAttribute('aria-label',play.title=t('Pausar','Pause'))
          play.innerHTML='<svg aria-hidden="true" width="16" height="16" viewBox="0 0 16 16" fill="currentColor"><rect x="3" y="2" width="3" height="12"/><rect x="10" y="2" width="3" height="12"/></svg>'
          timer=setInterval(()=>{
            if(!sheet.open||!anchor.isConnected||!active())return stop()
            seek(current+1)
          },950)
      }
    }
    play.disabled=events.length===1
    seek(events.length-1)
  }

  async function open(){
    stop()
    const {items,limit}=await call('HistoryList')
    if(!active())return
    const privacy=t('Só ficam guardados os tipos de bloco, ligações, estados, ramos e tempos das últimas ',
      'Only block types, connections, statuses, branches and timings are stored for the last ')+limit+
      t(' execuções deste projeto.',' runs in this project.')
    const options=items.map((r,i)=>{
      const name=r.name||t('Desenho local','Local design')
      return '<option value="'+i+'">'+esc(name+' · '+new Date(r.started).toLocaleString(uiLocale())+' · '+state(r.status))+'</option>'
    }).join('')
    const body=items.length?'<select class="mh-select" aria-label="'+esc(t('Escolher execução','Choose run'))+'">'+options+'</select><div class="mh-content"></div>':
      '<p>'+t('Executa um circuito para reveres aqui os passos.','Run a circuit to see its steps here.')+'</p>'
    openSheet(title,'<section class="mh-view">'+body+'</section>',
      '<small class="mh-privacy">'+privacy+'</small>'+(items.length?action('clear','trash',clearTitle):''))
    if(!items.length)return
    const select=q('.mh-select'), anchor=q('.mh-content')
    const clear=q('[data-mh=clear]')
    const showError=err=>{if(sheet.open&&anchor.isConnected)anchor.textContent=err.message}
    async function read(){
      stop()
      const request=++generation
      const row=items[Number(select.value)]
      anchor.replaceChildren()
      const trace=await call('HistoryRead',{run:row.id})
      if(request===generation&&active()&&sheet.open&&anchor.isConnected)render(anchor,row,trace)
    }
    select.onchange=()=>read().catch(showError)
    clear.onclick=async e=>{
      if(!e.isTrusted&&!window.webkit?.messageHandlers?.test)return
      stop()
      clear.disabled=true
      try{
        const review=await call('HistoryClear')
        if(!active()||!sheet.open||!clear.isConnected)return
        ask(clearTitle,'<p>'+esc(review.detail)+'</p>',t('Limpar','Clear'),async()=>{
          await call('HistoryClear',{token:review.token})
          if(active())await open()
        },true)
      }catch(err){showError(err)}
      finally{clear.disabled=false}
    }
    await read()
  }
  return {open}
}
