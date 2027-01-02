'use strict'

// Coordenadas em unidades da mesa. Só os callbacks podem alterar o circuito.
function mesaCanvas(host,config){
  const W=202,H=96, mime='application/x-orchard-block'
  const sources=new Set(['text','project','file','site','number','image','decision','json'])
  const wireNames={
    text:uiText('Texto','Text'),number:uiText('Número','Number'),file:uiText('Ficheiro','File'),
    image:uiText('Imagem','Image'),decision:uiText('Decisão','Decision'),json:'JSON'
  }
  const names={in:uiText('Entrada','Input'),out:uiText('Saída','Output'),yes:uiText('Sim','Yes'),no:uiText('Não','No')}
  const states={running:uiText('A executar','Running'),done:uiText('Concluído','Completed'),error:uiText('Erro','Error'),
    waiting:uiText('Em espera','Waiting'),stopped:uiText('Interrompido','Stopped'),skipped:uiText('Ignorado','Skipped'),rejected:uiText('Revisão recusada','Review rejected')}
  const create=(parent,tag,cls)=>{
    const el=document.createElement(tag)
    if(tag==='button')el.type='button'
    el.className=cls
    parent.append(el)
    return el
  }
  const board=create(host,'div','mc-board')
  board.tabIndex=0
  board.setAttribute('role','region')
  board.setAttribute('aria-label',uiText('Mesa de trabalho. Tab percorre os blocos e as portas. Shift com clique ou arrasto seleciona vários blocos. As setas deslocam a vista, mais e menos alteram a escala, zero ajusta tudo.','Agent Canvas. Tab moves between blocks and ports. Shift-click or Shift-drag to select multiple blocks. Arrow keys pan, plus and minus zoom and zero fits the circuit.'))
  const world=create(board,'div','mc-world')
  const frames=create(world,'div','mc-frames')
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg')
  svg.setAttribute('class','mc-lines')
  svg.setAttribute('aria-hidden','true')
  world.append(svg)
  function path(cls,parent=svg){
    const p=document.createElementNS(svg.namespaceURI,'path')
    p.setAttribute('class',cls)
    parent.append(p)
    return p
  }
  const preview=path('mc-preview'), cards=new Map(), links=[], groups=new Map(), notes=new Map()
  const marquee=create(board,'div','mc-marquee'), guideX=create(board,'div','mc-guide-x'),guideY=create(board,'div','mc-guide-y')
  marquee.hidden=guideX.hidden=guideY.hidden=true
  const abort=new AbortController()
  const listen=(target,type,fn,opts)=>target.addEventListener(type,fn,{...opts,signal:abort.signal})
  let scale=1,tx=0,ty=0,first=true,selected=new Set(),drag=null,pending=null,suppressClick=false

  function label(button,text){
    button.title=text
    button.setAttribute('aria-label',text)
  }
  const objects=()=>[...cards.values(),...notes.values()]
  function bounds(items){
    const xs=items.map(c=>c.x),ys=items.map(c=>c.y)
    return {l:Math.min(...xs),t:Math.min(...ys),r:Math.max(...xs)+W,b:Math.max(...ys)+H}
  }

  function view(){
    world.style.transform='translate('+tx+'px,'+ty+'px) scale('+scale+')'
    world.style.setProperty('--mc-bump',Math.max(.58,Math.min(1.6,1/scale)))
    const step=20*scale*(scale<.5?2:1)
    board.style.backgroundSize=step+'px '+step+'px'
    board.style.backgroundPosition=(tx-step/2)+'px '+(ty-step/2)+'px'
    updateMap()
  }
  function local(e){
    const r=board.getBoundingClientRect()
    return {x:e.clientX-r.left,y:e.clientY-r.top}
  }
  const point=({x,y})=>({x:(x-tx)/scale,y:(y-ty)/scale})
  const middle=()=>({x:board.clientWidth/2,y:board.clientHeight/2})
  const limit=n=>Math.max(-100000,Math.min(100000,Math.round(n)))
  function center(pos=middle()){
    const p=point(pos)
    return {x:limit(p.x-W/2),y:limit(p.y-H/2)}
  }
  const pickAt=({clientX,clientY})=>({clientX,clientY,...center(local({clientX,clientY}))})
  function zoom(factor,anchor=middle()){
    if(drag||!Number.isFinite(factor)||factor<=0)return
    const p=point(anchor)
    scale=Math.max(.15,Math.min(2.4,scale*factor))
    tx=anchor.x-p.x*scale
    ty=anchor.y-p.y*scale
    view()
    config.zoomed(scale)
  }
  function fit(){
    const {x,y}=middle()
    if(!x||!y){first=true;return}
    const nodes=objects()
    if(nodes.length){
      let {l,t,r,b}=bounds(nodes)
      for(const {box} of groups.values()){
        l=Math.min(l,box.l);t=Math.min(t,box.t);r=Math.max(r,box.r);b=Math.max(b,box.b)
      }
      for(const link of links){
        const out=pin(link.a,link.key),input=pin(link.b,'in')
        if(input.x-out.x>=44)continue
        l=Math.min(l,input.x-66)
        r=Math.max(r,out.x+66)
        if(Math.abs(input.y-out.y)<152)b=Math.max(b,out.y+102,input.y+102)
      }
      scale=Math.max(.15,Math.min(1,(2*x-72)/(r-l),(2*y-108)/(b-t)))
      tx=x-(l+r)*scale/2
      ty=y-20-(t+b)*scale/2
    }else{
      scale=1;tx=0;ty=0
    }
    first=false
    view()
    config.zoomed(scale)
  }
  const resize=new ResizeObserver(()=>first?fit():updateMap())
  resize.observe(board)

  // Só desloca o necessário para ver o alvo. Abrir o inspetor não muda a escala.
  function revealElement(el){
    if(!el)return
    const r=el.getBoundingClientRect(),b=board.getBoundingClientRect()
    const shift=(lo,hi,min,max)=>hi-lo>max-min?(min+max-lo-hi)/2:Math.max(0,min-lo)-Math.max(0,hi-max)
    const dx=shift(r.left,r.right,b.left+22,b.right-22),dy=shift(r.top,r.bottom,b.top+22,b.bottom-70)
    if(Math.abs(dx)>.5||Math.abs(dy)>.5){tx+=dx;ty+=dy;view()}
  }
  const reveal=id=>revealElement(cards.get(String(id))?.el)
  const revealNote=id=>revealElement(notes.get(String(id))?.el)

  // A escala do minimapa inclui a área visível mesmo após sair do circuito.
  // Fica estável durante um arrasto para não deslocar o alvo sob o ponteiro.
  const mini=create(board,'div','mc-mini'), map=create(mini,'button','mc-map'),toggle=create(mini,'button','mc-map-toggle')
  label(map,uiText('Clica ou arrasta para navegar. Enter ajusta tudo.','Click or drag to navigate. Enter fits the circuit.'))
  const chart=document.createElementNS(svg.namespaceURI,'svg')
  chart.setAttribute('viewBox','0 0 164 92')
  chart.setAttribute('aria-hidden','true')
  map.append(chart)
  const dots=path('mc-dots',chart),hot=path('mc-hot',chart),viewport=path('mc-viewport',chart)
  let projection,expanded
  function updateMap(){
    const items=objects(),w=board.clientWidth,h=board.clientHeight
    if(!items.length||!w||!h){mini.hidden=true;return}
    const {l,t,r,b}=bounds(items),a=point({x:0,y:0}),z=point({x:w,y:h})
    mini.hidden=items.length<7&&a.x<=l&&a.y<=t&&z.x>=r&&z.y>=b&&!drag?.map
    if(mini.hidden)return
    // Recolher por omissão se o mapa tapar um bloco ou uma nota.
    const clear=!items.some(c=>tx+scale*(c.x+W)>w-190&&tx+scale*c.x<w&&
                               ty+scale*(c.y+H)>h-195&&ty+scale*c.y<h-70)
    const open=expanded??(!!drag?.map||w>=490&&h>=390&&clear)
    if(toggle.getAttribute('aria-expanded')!==String(open)){
      map.hidden=!open
      toggle.innerHTML=icon(open?'chev':'frame',15)
      toggle.setAttribute('aria-expanded',String(open))
      label(toggle,open?uiText('Recolher minimapa','Collapse minimap'):uiText('Mostrar minimapa','Show minimap'))
    }
    if(!open)return
    const left=Math.min(l,a.x),top=Math.min(t,a.y),right=Math.max(r,z.x),bottom=Math.max(b,z.y)
    const k=Math.min(148/(right-left),76/(bottom-top))
    projection=drag?.map||{k,x:82-k*(left+right)/2,y:46-k*(top+bottom)/2}
    function rect(x,y,width,height){
      const {x:dx,y:dy,k}=projection
      return 'M'+(dx+x*k)+' '+(dy+y*k)+'h'+Math.max(2,width*k)+'v'+Math.max(2,height*k)+'H'+(dx+x*k)+'Z'
    }
    let basic='',active=''
    for(const c of items){
      const d=rect(c.x,c.y,W,H)
      if(selected.has(c.node.id)||c.el.dataset.state==='running')active+=d
      else basic+=d
    }
    dots.setAttribute('d',basic)
    hot.setAttribute('d',active)
    viewport.setAttribute('d',rect(a.x,a.y,w/scale,h/scale))
  }
  function jump(e){
    const r=map.getBoundingClientRect(),{x,y}=middle()
    expanded=true
    tx=x-(e.clientX-r.left-projection.x)*scale/projection.k
    ty=y-(e.clientY-r.top-projection.y)*scale/projection.k
    view()
  }

  // A legenda é local à vista. A seleção de um tipo nunca altera o desenho.
  const keyBox=create(board,'div','mc-key'),bar=create(keyBox,'div','mc-key-bar')
  const keyToggle=create(bar,'button','mc-key-toggle'),locate=create(bar,'button','mc-locate'),monitor=create(bar,'button','mc-monitor')
  const keyPanel=create(keyBox,'div','mc-key-panel'),keyRows=new Map()
  create(keyToggle,'i','mc-swatches').setAttribute('aria-hidden','true')
  create(keyToggle,'span','mc-key-label').textContent=uiText('Cabos','Wires')
  keyPanel.setAttribute('role','group')
  keyPanel.setAttribute('aria-label',uiText('Destacar por tipo de dados','Highlight by data type'))
  for(const [type,name] of Object.entries(wireNames)){
    const row=create(keyPanel,'button','mc-key-row')
    row.dataset.wire=type
    create(row,'i','mc-sample').setAttribute('aria-hidden','true')
    create(row,'span','mc-key-name').textContent=name
    keyRows.set(type,{row,count:create(row,'span','mc-count')})
  }
  let highlighted=''
  function highlight(type){
    highlighted=type
    for(const [key,{row}] of keyRows)row.setAttribute('aria-pressed',String(key===type))
    for(const {wire,button} of links){
      const muted=!!type&&wire.dataset.wire!==type
      wire.classList.toggle('mc-muted',muted)
      button.classList.toggle('mc-muted',muted)
    }
  }
  function showKey(open){
    if(open){showFinder(false);showReading(false)}
    keyPanel.hidden=!open
    keyToggle.setAttribute('aria-expanded',String(open))
    label(keyToggle,open?uiText('Fechar legenda dos cabos','Close wire legend'):uiText('Ver tipos de cabos','Show wire types'))
    if(!open)highlight('')
  }
  function updateKey(){
    keyBox.hidden=!cards.size
    if(keyBox.hidden){showKey(false);showFinder(false);showReading(false);return}
    if(!finder.hidden)showMatches()
    const counts=new Map()
    for(const {wire} of links){
      const type=wire.dataset.wire
      counts.set(type,(counts.get(type)||0)+1)
    }
    for(const [type,{row,count}] of keyRows){
      const n=counts.get(type)||0
      count.textContent=n
      row.disabled=!n
      label(row,wireNames[type]+' · '+n+uiText(n===1?' cabo':' cabos',n===1?' wire':' wires')+
        (n?uiText(' · Destacar',' · Highlight'):''))
    }
    highlight(counts.has(highlighted)?highlighted:'')
  }
  // The result panel can float over a long graph without changing its zoom or position.
  let docked, floating=false, mode=''
  function present(side,report,graph,state){
    mode=state
    const preferDock=docked??(graph.nodes.length<7)
    floating=!!report&&!preferDock
    side.classList.toggle('ms-floating',floating)
    if(!report)return
    const header=side.querySelector('.ms-heading')
    if(!header||header.querySelector('.mc-dock-report'))return
    const dock=document.createElement('button')
    dock.type='button'
    dock.className='mc-dock-report'
    dock.innerHTML=icon('pin',16)
    header.insertBefore(dock,header.querySelector('[data-m=expand]'))
    function reflect(){
      dock.setAttribute('aria-pressed',String(!floating))
      label(dock,floating?uiText('Fixar painel lateral','Dock results'):uiText('Sobrepor painel à Mesa','Float results over the canvas'))
    }
    reflect()
    dock.addEventListener('click',()=>{
      docked=floating
      floating=!docked
      side.classList.toggle('ms-floating',floating)
      reflect()
    })
  }
  function fitResults(){
    if(!floating)fit()
  }

  // Jump directly to a named block, including one outside the current view.
  const finder=create(keyBox,'div','mc-finder'),query=create(finder,'input','mc-query')
  const matches=create(finder,'div','mc-matches')
  locate.innerHTML=icon('search',15)
  label(locate,uiText('Ir para um bloco','Go to a block'))
  query.type='search'
  query.autocomplete='off'
  query.placeholder=uiText('Nome ou tipo de bloco','Block name or type')
  label(query,query.placeholder)
  const plain=value=>value.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase()
  function showMatches(){
    const term=plain(query.value.trim())
    matches.replaceChildren()
    for(const [id,c] of cards){
      if(!plain(c.node.name+' '+c.label.textContent).includes(term))continue
      const choice=create(matches,'button','mc-match')
      choice.dataset.goto=id
      choice.innerHTML=c.svg
      create(choice,'span','').textContent=c.node.name
      create(choice,'small','').textContent=c.label.textContent
    }
    if(!matches.childElementCount)create(matches,'small','').textContent=uiText('Sem correspondências.','No matches.')
  }
  function showFinder(open){
    if(open){showKey(false);showReading(false)}
    finder.hidden=!open
    locate.setAttribute('aria-expanded',String(open))
    query.value=''
    if(open){showMatches();query.focus()}
    else matches.replaceChildren()
  }
  function centerAt(x,y){
    scale=Math.max(.85,scale)
    tx=board.clientWidth/2-x*scale
    ty=board.clientHeight/2-20-y*scale
    view()
    config.zoomed(scale)
  }
  function goTo(id){
    const c=cards.get(id)
    showFinder(false)
    if(!c)return
    config.select(id)
    centerAt(c.x+W/2,c.y+H/2)
    c.face.focus({preventScroll:true})
  }
  listen(query,'input',showMatches)
  listen(finder,'keydown',e=>{
    if(e.isComposing)return
    const row=e.target.closest('.mc-match')
    if(e.key==='Enter'&&e.target===query){
      e.preventDefault()
      const first=matches.querySelector('.mc-match')
      if(first)goTo(first.dataset.goto)
    }else if(e.key==='ArrowDown'||e.key==='ArrowUp'){
      e.preventDefault()
      if(!row)matches.querySelector('.mc-match')?.focus()
      else if(e.key==='ArrowDown')row.nextElementSibling?.focus()
      else (row.previousElementSibling||query).focus()
    }
  })

  // Keep the wire reader local to this view. Only show output from a completed
  // source on the chosen route. Never infer a decision from the next Merge.
  const reading=create(keyBox,'div','mc-reading'),route=create(reading,'select','mc-route')
  const info=create(reading,'div','mc-details'),swatch=create(info,'i','mc-sample')
  const kindLabel=create(info,'span',''),phase=create(info,'span','mc-phase')
  const value=create(reading,'pre','mc-value'),controls=create(reading,'div','mc-controls')
  const prev=create(controls,'button','mc-prev'),next=create(controls,'button','mc-next')
  const counter=create(controls,'small',''),centerWire=create(controls,'button','mc-center')
  swatch.setAttribute('aria-hidden','true')
  phase.setAttribute('aria-live','polite')
  monitor.innerHTML=icon('branch',15)
  create(monitor,'span','').textContent=uiText('Inspecionar','Inspect')
  monitor.hidden=true
  label(monitor,uiText('Inspecionar dados nos cabos','Inspect wire data'))
  label(route,uiText('Escolher ligação','Choose a connection'))
  prev.innerHTML=icon('back',15);next.innerHTML=icon('arrow',15);centerWire.innerHTML=icon('frame',15)
  label(prev,uiText('Cabo anterior','Previous wire'))
  label(next,uiText('Cabo seguinte','Next wire'))
  label(centerWire,uiText('Centrar no cabo','Center on wire'))
  let index=0,routeKey=''
  function readWire(i){
    if(!links.length)return
    index=(i+links.length)%links.length
    route.value=String(index)
    const link=links[index],{wire,skipped,source,dest}=link
    for(const l of links)l.wire.classList.toggle('mc-reading-now',l===link)
    const type=wire.dataset.wire
    info.dataset.wire=type
    kindLabel.textContent=(mode==='preview'?uiText('Simulação · ','Simulation · '):'')+wireNames[type]
    const passed=source?.state==='done'&&dest&&!skipped&&typeof source.text==='string'
    const status=skipped?'skipped':source?.state==='done'?dest?.state:source?.state
    phase.textContent=states[status]||uiText('Sem execução','Not run')
    const text=passed?source.text:''
    value.hidden=!passed
    value.textContent=text.length>2000?text.slice(0,2000)+'…':text||uiText('(vazio)','(empty)')
    counter.textContent=(index+1)+' / '+links.length
    prev.disabled=next.disabled=links.length<2
  }
  function showReading(open,i=index){
    if(open){showKey(false);showFinder(false)}
    reading.hidden=!open
    board.classList.toggle('mc-monitoring',open)
    monitor.setAttribute('aria-expanded',String(open))
    if(!open){
      for(const link of links)link.wire.classList.remove('mc-reading-now')
      value.textContent=''
      return
    }
    const names=links.map(l=>l.caption),key=JSON.stringify(names)
    if(key!==routeKey){
      routeKey=key
      route.replaceChildren()
      names.forEach((name,n)=>{
        const option=create(route,'option','')
        option.value=String(n)
        option.textContent=name
      })
    }
    readWire(i)
  }
  function refreshReading(){
    const hasData=links.some(l=>l.source||l.dest)
    monitor.hidden=!hasData
    if(!hasData){
      if(!reading.hidden)showReading(false)
      if(routeKey){route.replaceChildren();routeKey='';index=0}
    }else if(!reading.hidden)showReading(true)
  }
  function inspect(i){
    if(monitor.hidden)return
    startLink(null)
    showReading(true,i)
  }
  listen(route,'change',()=>readWire(Number(route.value)))
  showKey(false);showFinder(false);showReading(false)
  listen(keyBox,'click',e=>{
    e.stopPropagation()
    const choice=e.target.closest('button')
    if(!choice||choice.disabled)return
    if(choice===keyToggle)showKey(keyPanel.hidden)
    else if(choice===locate)showFinder(finder.hidden)
    else if(choice.dataset.goto)goTo(choice.dataset.goto)
    else if(choice===monitor){
      if(reading.hidden){
        const running=links.findIndex(l=>l.wire.classList.contains('mc-flow'))
        inspect(running>=0?running:index)
      }else showReading(false)
    }
    else if(choice===prev||choice===next)readWire(index+(choice===next?1:-1))
    else if(choice===centerWire){
      const p=links[index].wire
      const mid=p.getPointAtLength(p.getTotalLength()/2)
      centerAt(mid.x,mid.y)
    }
    else if(choice.dataset.wire)highlight(highlighted===choice.dataset.wire?'':choice.dataset.wire)
  })
  listen(window,'pointerdown',e=>{
    if(!keyBox.contains(e.target)){
      if(!keyPanel.hidden)showKey(false)
      if(!finder.hidden)showFinder(false)
    }
  },{capture:true})

  // Antecipar apenas o tipo de uma constante, sem expandir o valor no desenho.
  // A validação e os dados de execução continuam a pertencer ao motor.
  function extractType(source,path){
    const text=source?.config?.value
    if(source?.type!=='json'||typeof text!=='string'||text.length>12000||
       typeof path!=='string'||path.length>250)return 'text'
    const key=path.trim()
    const fields=key.replace(/\[([0-9]+)\](?=\.|\[|$)/g,'.$1').split('.')
    if(key.startsWith('['))fields.shift()
    if(fields.length>32||fields.some(k=>!k||/[\[\]]/.test(k)))return 'text'
    let value
    try{value=JSON.parse(text)}catch{return 'text'}
    for(let field of fields){
      if(Array.isArray(value)){
        if(!/^[0-9]+$/.test(field))return 'text'
        field=Number(field)
      }
      if(value===null||typeof value!=='object'||!Object.hasOwn(value,field))return 'text'
      value=value[field]
    }
    if(typeof value==='number')return 'number'
    if(typeof value==='boolean')return 'decision'
    return typeof value==='string'?'text':'json'
  }

  // O circuito pode ter sido importado em qualquer ordem. Uma condição transmite
  // a entrada ao ramo escolhido, embora o cabo Sim/Não indique uma decisão.
  function wireTypes(edges,run){
    const upstream=new Map(),types=new Map()
    for(const edge of edges)upstream.set(edge.to,edge.from)
    function value(id){
      if(types.has(id))return types.get(id)
      const n=cards.get(id)?.node
      if(!n)return 'text'
      types.set(id,'text') // também permite desenhar uma ligação incompleta
      const k=n.type,op=n.config?.op,actual=run?.[id]?.dataType||run?.[id]?.outputType
      let type='text'
      if(k!=='condition'&&Object.hasOwn(wireNames,actual))type=actual
      else if(sources.has(k)&&Object.hasOwn(wireNames,k))type=k
      else if(k==='document')type='file'
      else if(k==='extract')type=extractType(cards.get(upstream.get(id))?.node,n.config?.path)
      else if(k==='database'&&op==='list')type='json'
      else if(k==='fn'&&(op==='lines'||op==='count'))type='number'
      else if(['condition','wait','approval','supervisor','notify','output'].includes(k)||
              k==='memory'&&op==='remember'||k==='variable'&&op==='set'||k==='database'&&(op==='put'||op==='delete'))
        type=value(upstream.get(id))
      else if(k==='repeat'&&value(upstream.get(id))==='json')type='json'
      types.set(id,type)
      return type
    }
    const result=new Map()
    for(const [id,c] of cards)result.set(id,c.node.type==='condition'?'decision':value(id))
    return result
  }

  function addCard(node){
    const el=create(world,'div','mc-node')
    el.dataset.node=node.id
    el.dataset.type=node.type
    const face=create(el,'button','mc-face')
    const icon=create(face,'span','mc-icon'), label=create(face,'span','mc-label')
    const title=create(face,'span','mc-title'), sub=create(face,'span','mc-sub')
    const ports=new Map()
    const keys=sources.has(node.type)?[]:['in']
    if(node.type==='condition')keys.push('yes','no')
    else if(node.type!=='output')keys.push('out')
    for(const key of keys){
      const port=create(el,'button','mc-port')
      port.dataset.port=key
      if(key==='yes'||key==='no')create(port,'span','mc-branch').textContent=names[key]
      ports.set(key,port)
    }
    return {el,face,icon,label,title,sub,ports,node}
  }
  function position(c,x,y){
    c.x=x;c.y=y
    c.el.style.transform='translate('+x+'px,'+y+'px)'
  }
  function updateCard(c,node,result,locked){
    const d=config.describe(node),state=states[result?.state]||''
    c.node=node
    if(d.icon!==c.svg){c.icon.innerHTML=d.icon;c.svg=d.icon}
    c.el.style.setProperty('--mc-color',d.color)
    c.el.dataset.state=state?result.state:''
    c.title.textContent=node.name
    c.label.textContent=d.label
    c.sub.textContent=state?(result.text||state):d.subtitle
    c.face.title=[node.name,d.subtitle,state,result?.text].filter(Boolean).join('\n')
    c.face.setAttribute('aria-label',[node.name,d.label,state||d.subtitle].filter(Boolean).join(', '))
    c.face.setAttribute('aria-pressed',String(selected.has(node.id)))
    c.face.setAttribute('aria-description',locked?uiText('Selecionar bloco','Select block'):uiText('Enter para editar, espaço para selecionar, Shift e espaço para juntar à seleção, setas para mover','Enter to edit, Space to select, Shift-Space to extend selection or arrow keys to move'))
    for(const [key,port] of c.ports){
      port.disabled=locked
      port.setAttribute('aria-pressed',String(port===pending))
      port.classList.remove('mc-linked')
    }
    if(!drag?.moved||!drag.items?.includes(c))position(c,node.x,node.y)
  }
  const cardOf=el=>cards.get(el.closest('.mc-node')?.dataset.node)
  function pin(c,key){
    return {x:c.x+(key==='in'?0:W),y:c.y+(key==='yes'?29:key==='no'?67:H/2)}
  }

  // Os grupos seguem os seus membros. Só o título captura o arrasto.
  function drawGroups(){
    for(const g of groups.values()){
      const {l,t,r,b}=bounds(g.items)
      g.box={l:l-22,t:t-46,r:r+22,b:b+20}
      position(g,g.box.l,g.box.t)
      g.el.style.width=(g.box.r-g.box.l)+'px'
      g.el.style.height=(g.box.b-g.box.t)+'px'
    }
  }
  function annotations(graph,locked){
    for(const [items,data] of [[groups,graph.groups||[]],[notes,graph.notes||[]]]){
      for(const [key,c] of items){
        if(data.some(d=>d.id===key))continue
        c.el.remove()
        items.delete(key)
      }
      for(const node of data){
        const group=items===groups
        if(!items.has(node.id)){
          const el=group?create(frames,'div','mc-group'):create(world,'button','mc-note')
          const face=group?create(el,'button','mc-group-title'):el
          face.dataset[group?'group':'note']=node.id
          items.set(node.id,{el,face,text:create(face,'span','mc-copy')})
        }
        const c=items.get(node.id)
        c.node=node
        c.el.style.setProperty('--mc-mark','var(--ms-'+node.color+',var(--focus))')
        c.face.disabled=locked
        c.text.textContent=group?node.name:node.text||uiText('Nota','Note')
        label(c.face,c.text.textContent+'\n'+uiText('Clica para editar ou arrasta para mover.','Click to edit or drag to move.'))
        if(group){
          c.items=node.nodes.map(id=>cards.get(id)).filter(Boolean)
          if(!c.items.length){c.el.remove();items.delete(node.id)}
        }else if(!drag?.moved||!drag.items?.includes(c))position(c,node.x,node.y)
      }
    }
    drawGroups()
  }

  // As voltas passam fora dos blocos mesmo quando estão na mesma linha.
  function curve(a,b,button){
    const dx=b.x-a.x,dy=b.y-a.y,x=(a.x+b.x)/2
    let y=(a.y+b.y)/2,angle,line='M'+a.x+' '+a.y
    if(dx>=44||!button){
      const reach=Math.max(16,Math.min(Math.abs(dx)*.48,110))
      line+=' C'+(a.x+reach)+' '+a.y+' '+(b.x-reach)+' '+b.y+' '+b.x+' '+b.y
      angle=Math.atan2(dy,dx-reach)
    }else{
      if(Math.abs(dy)<152)y=Math.max(a.y,b.y)+102
      const u=a.x+52,v=b.x-52
      line+=' C'+(u+14)+' '+a.y+' '+(u+14)+' '+y+' '+u+' '+y
      line+=' H'+v+' C'+(v-14)+' '+y+' '+(v-14)+' '+b.y+' '+b.x+' '+b.y
      angle=Math.PI
    }
    if(button){
      button.style.transform='translate('+(x-12)+'px,'+(y-12)+'px) scale(var(--mc-bump))'
      button.style.setProperty('--mc-angle',angle+'rad')
    }
    return line
  }
  function draw(link){
    const {a,b,key,button,wire}=link
    const line=curve(pin(a,key),pin(b,'in'),button)
    wire.setAttribute('d',line)
    link.hit.setAttribute('d',line)
  }
  function updateLinks(edges,locked,run){
    const types=wireTypes(edges,run),incoming=new Map()
    let count=0
    edges.forEach(({from,to,port='out'},index)=>{
      const a=cards.get(String(from)),b=cards.get(String(to))
      if(!a?.ports.has(port)||!b?.ports.has('in'))return
      a.ports.get(port).classList.add('mc-linked')
      b.ports.get('in').classList.add('mc-linked')
      if(!links[count]){
        const button=create(world,'div','mc-actions')
        const insert=create(button,'button','mc-insert'),remove=create(button,'button','mc-edge')
        insert.innerHTML=icon('plus',15)
        remove.innerHTML=icon('x',15)
        const probe=create(button,'button','mc-probe')
        probe.innerHTML=icon('branch',14)
        links.push({wire:path('mc-wire'),hit:path('mc-hit'),button,insert,remove,probe})
      }
      const link=links[count++],{wire,button,insert,remove,probe,hit}=link
      Object.assign(link,{a,b,key:port})
      const type=types.get(from)
      wire.dataset.wire=button.dataset.wire=type
      if(!incoming.has(to))incoming.set(to,new Set())
      incoming.get(to).add(type)
      const active=selected.has(from)||selected.has(to)
      const sourceResult=run?.[from],destResult=run?.[to]
      const skipped=sourceResult?.state==='skipped'||destResult?.state==='skipped'||
        !!(a.node.type==='condition'&&sourceResult?.port&&sourceResult.port!==port)
      const live=!skipped&&sourceResult?.state==='done'&&destResult?.state==='running'
      const caption=a.node.name+(port==='out'?'':' · '+names[port])+' → '+b.node.name
      Object.assign(link,{source:sourceResult,dest:destResult,skipped,caption})
      probe.hidden=!(sourceResult||destResult)
      probe.dataset.probe=hit.dataset.probe=String(count-1)
      hit.classList.toggle('mc-readable',!probe.hidden)
      button.classList.toggle('mc-readable',!probe.hidden)
      label(probe,uiText('Inspecionar cabo · ','Inspect wire · ')+caption)
      wire.classList.toggle('mc-skipped',skipped)
      wire.classList.toggle('mc-flow',live)
      wire.classList.toggle('mc-active',active)
      button.classList.toggle('mc-active',active)
      insert.dataset.insert=remove.dataset.edge=index
      insert.disabled=remove.disabled=locked
      const source=a.node.name+' ('+names[port]+' · '+wireNames[type]+')'
      label(insert,uiText('Inserir bloco entre ','Insert block between ')+source+uiText(' e ',' and ')+b.node.name)
      label(remove,uiText('Desligar ','Disconnect ')+source+uiText(' de ',' from ')+b.node.name)
      draw(link)
    })
    while(links.length>count){
      const {wire,hit,button}=links.pop()
      wire.remove();hit.remove();button.remove()
    }
    for(const [id,c] of cards){
      for(const [key,port] of c.ports){
        const kinds=key==='in'?[...(incoming.get(id)||[])]:[types.get(id)]
        if(kinds.length===1)port.dataset.wire=kinds[0]
        else delete port.dataset.wire
        label(port,[names[key],c.node.name,...kinds.map(k=>wireNames[k])].join(' · '))
      }
    }
    updateKey()
    refreshReading()
  }
  function render(graph,id,run={},ids=id?[id]:[]){
    const locked=config.locked()
    selected=new Set(ids)
    board.classList.toggle('mc-locked',locked)
    const keys=new Map(graph.nodes.map(n=>[String(n.id),n]))
    for(const [key,c] of cards){
      if(keys.get(key)?.type===c.node.type)continue
      c.el.remove()
      cards.delete(key)
    }
    for(const [key,node] of keys){
      if(!cards.has(key))cards.set(key,addCard(node))
      updateCard(cards.get(key),node,run?.[key],locked)
    }
    annotations(graph,locked)
    updateLinks(graph.edges,locked,run)
    if(locked||(pending&&!board.contains(pending))||(drag&&!board.contains(drag.target))||drag?.items?.some(c=>!board.contains(c.el)))cancel()
    if(first)fit()
    else view()
  }

  function startLink(port){
    pending?.setAttribute('aria-pressed','false')
    pending=port
    pending?.setAttribute('aria-pressed','true')
    board.classList.toggle('mc-linking',!!port)
    board.classList.toggle('mc-from-input',port?.dataset.port==='in')
    if(port?.dataset.wire)preview.dataset.wire=port.dataset.wire
    else delete preview.dataset.wire
    preview.removeAttribute('d')
  }
  function showLink(pos){
    if(!pending)return
    const key=pending.dataset.port,p=pin(cardOf(pending),key)
    preview.setAttribute('d',key==='in'?curve(pos,p):curve(p,pos))
  }
  function connect(port){
    const from=pending
    if(config.locked()||from===port||!port)return startLink(null)
    if(!from)return startLink(port)
    const reverse=from.dataset.port==='in'
    if(reverse===(port.dataset.port==='in'))return startLink(port)
    const [out,input]=reverse?[port,from]:[from,port]
    const a=cardOf(out).node.id,b=cardOf(input).node.id
    startLink(null)
    if(a===b)return config.error(uiText('Escolhe a entrada de outro bloco.','Choose the input of another block.'))
    config.connect(a,b,out.dataset.port)
  }
  function moving(target){
    const c=cardOf(target)
    if(c)return selected.has(c.node.id)?[...cards.values()].filter(n=>selected.has(n.node.id)):[c]
    const note=notes.get(target.closest('.mc-note')?.dataset.note)
    return note?[note]:groups.get(target.closest('.mc-group-title')?.dataset.group)?.items
  }
  function toggleSelection(id){
    const next=new Set(selected)
    if(!next.delete(id))next.add(id)
    config.selectMany([...next])
  }
  function selectArea(d,e){
    const a=local({clientX:d.x,clientY:d.y}),z=local(e)
    const x=Math.min(a.x,z.x),y=Math.min(a.y,z.y),w=Math.abs(a.x-z.x),h=Math.abs(a.y-z.y)
    marquee.hidden=false
    marquee.style.transform='translate('+x+'px,'+y+'px)'
    marquee.style.width=w+'px'
    marquee.style.height=h+'px'
    const p=point({x,y}),q=point({x:x+w,y:y+h})
    d.ids=new Set(selected)
    for(const c of cards.values()){
      if(c.x<=q.x&&c.x+W>=p.x&&c.y<=q.y&&c.y+H>=p.y)d.ids.add(c.node.id)
      c.face.setAttribute('aria-pressed',String(d.ids.has(c.node.id)))
    }
  }
  // Uma única translação mantém intactas as distâncias numa seleção.
  function offset(items,axis,by){
    const original=items.map(c=>c.node[axis])
    return Math.max(-100000-Math.min(...original),Math.min(100000-Math.max(...original),Math.round(by)))
  }
  function snap(d,axis,by,guide,free){
    guide.hidden=true
    if(free)return offset(d.items,axis,by)
    let target,delta=6/scale
    const base=d.items[0].node[axis]+by
    for(const c of d.items){
      for(const other of d.fixed){
        const distance=other[axis]-c.node[axis]-by
        if(Math.abs(distance)<Math.abs(delta)){delta=distance;target=other[axis]}
      }
    }
    const grid=Math.round(base/20)*20-base
    if(target===undefined)return offset(d.items,axis,by+(Math.abs(grid)*scale<3?grid:0))
    const result=offset(d.items,axis,by+delta)
    if(Math.abs(result-by-delta)<.5){
      guide.hidden=false
      const start=axis==='x'?tx:ty
      guide.style.transform='translate'+axis.toUpperCase()+'('+Math.round(start+target*scale)+'px)'
    }
    return result
  }
  function moveItems(items,dx,dy){
    for(const c of items)position(c,c.node.x+dx,c.node.y+dy)
    for(const l of links)if(items.includes(l.a)||items.includes(l.b))draw(l)
    drawGroups()
    updateMap()
  }
  function commitMove(items){
    const [c]=items
    if(c.x===c.node.x&&c.y===c.node.y)return
    if(items.length>1)config.moveMany(items.map(({node,x,y})=>({id:node.id,x,y})))
    else if(c.el.classList.contains('mc-note'))config.moveNote(c.node.id,c.x,c.y)
    else config.move(c.node.id,c.x,c.y)
  }
  function endDrag(){
    const d=drag
    drag=null
    if(!d)return
    board.classList.remove('mc-panning')
    marquee.hidden=guideX.hidden=guideY.hidden=true
    for(const c of d.items||[])c.el.classList.remove('mc-dragging')
    if(d.target.hasPointerCapture(d.pointer))d.target.releasePointerCapture(d.pointer)
    if(d.map)updateMap()
    return d
  }
  function cancel(){
    const d=endDrag()
    if(d)suppressClick=true
    if(d?.items&&d.moved)moveItems(d.items,0,0)
    if(d?.ids)for(const c of cards.values())c.face.setAttribute('aria-pressed',String(selected.has(c.node.id)))
    startLink(null)
  }
  const empty=target=>target&&board.contains(target)&&!target.closest('.mc-node,.mc-note,.mc-group-title,.mc-actions,.mc-mini,.mc-key,.mc-hit')
  function finishLink(e,port){
    const target=document.elementFromPoint(e.clientX,e.clientY)
    if(!empty(target))return connect(target&&board.contains(target)?target.closest('.mc-port'):null)
    startLink(null)
    config.pick({...pickAt(e),id:cardOf(port).node.id,port:port.dataset.port})
  }
  listen(board,'pointerdown',e=>{
    suppressClick=false
    if(drag||e.button>1||e.target.closest('.mc-actions,.mc-map-toggle,.mc-key,.mc-hit'))return
    const onMap=e.target.closest('.mc-map')
    const blank=empty(e.target)
    const area=blank&&e.shiftKey&&e.button===0&&!config.locked()
    const pan=!onMap&&!area&&(blank||e.button===1)
    if(!pan&&!onMap&&config.locked())return
    const target=pan||area?board:e.target.closest('button')
    if(!target)return
    if(e.isTrusted)target.setPointerCapture(e.pointerId)
    const port=target.closest('.mc-port')
    drag={pointer:e.pointerId,target,pan,area,port,map:onMap?projection:null,
          x:e.clientX,y:e.clientY,tx,ty,moved:false}
    if(pan||area)board.focus({preventScroll:true})
    else if(!port&&!onMap)drag.items=moving(target)
  })
  listen(board,'pointermove',e=>{
    const d=drag
    if(!d){if(pending)showLink(point(local(e)));return}
    if(d.pointer!==e.pointerId)return
    const dx=e.clientX-d.x,dy=e.clientY-d.y
    if(!d.moved&&Math.hypot(dx,dy)<4)return
    if(!d.moved){
      d.moved=true
      startLink(d.port)
      if(d.pan)board.classList.add('mc-panning')
      if(d.items){
        d.fixed=objects().filter(c=>!d.items.includes(c))
        for(const c of d.items)c.el.classList.add('mc-dragging')
      }
    }
    if(d.map)jump(e)
    else if(d.pan){
      tx=d.tx+dx;ty=d.ty+dy;view()
    }else if(config.locked())cancel()
    else if(d.port)showLink(point(local(e)))
    else if(d.area)selectArea(d,e)
    else if(d.items)moveItems(d.items,snap(d,'x',dx/scale,guideX,e.altKey),snap(d,'y',dy/scale,guideY,e.altKey))
  })
  listen(board,'pointerup',e=>{
    if(drag?.pointer!==e.pointerId)return
    if(!drag.pan&&!drag.map&&config.locked())return cancel()
    const d=endDrag()
    suppressClick=d.moved
    if(!d.moved||d.pan||d.map)return
    if(d.port)finishLink(e,d.port)
    else if(d.ids)config.selectMany([...d.ids])
    else if(d.items)commitMove(d.items)
  })
  for(const name of ['pointercancel','lostpointercapture']){
    listen(board,name,e=>{if(drag?.pointer===e.pointerId)cancel()})
  }
  listen(window,'blur',cancel)
  listen(board,'pointerleave',()=>{if(!drag)preview.removeAttribute('d')})
  listen(board,'click',e=>{
    if(suppressClick&&e.detail){suppressClick=false;return}
    const button=e.target.closest('button'),data=button?.dataset||{}
    if(data.port)return connect(button)
    startLink(null)
    if(button===toggle){expanded=map.hidden;updateMap();return}
    if(button===map)return e.detail?jump(e):fit()
    const wire=e.target.closest('[data-probe]')
    if(wire)return inspect(Number(wire.dataset.probe))
    if(config.locked()&&button&&!button.classList.contains('mc-face'))return
    if(data.edge!==undefined)return config.removeEdge(Number(data.edge))
    if(data.insert!==undefined){
      const r=button.getBoundingClientRect()
      const pos=pickAt({clientX:r.left+r.width/2,clientY:r.top+r.height/2})
      return config.pick({...pos,edge:Number(data.insert)})
    }
    if(data.note)return config.editNote(data.note)
    if(data.group){
      if(e.shiftKey)return config.selectMany(groups.get(data.group).node.nodes.slice())
      return config.editGroup(data.group)
    }
    const id=cardOf(e.target)?.node.id
    if(id&&e.shiftKey&&!config.locked())return toggleSelection(id)
    config.select(id??null)
  })
  listen(board,'dblclick',e=>{
    if(config.locked()||e.shiftKey)return
    if(e.target.closest('.mc-face'))config.edit(cardOf(e.target).node.id)
    else if(empty(e.target))config.openPicker(pickAt(e))
  })
  listen(board,'wheel',e=>{
    if(keyBox.contains(e.target))return
    e.preventDefault()
    if(drag)return
    if(e.ctrlKey||e.metaKey||(!e.deltaX&&!e.shiftKey)){
      const amount=e.deltaY*(e.deltaMode ? .08 : .003)
      zoom(Math.exp(-Math.max(-.35,Math.min(.35,amount))),local(e))
    }else{
      tx-=e.deltaX||(e.shiftKey?e.deltaY:0)
      if(!e.shiftKey)ty-=e.deltaY
      view()
    }
  },{passive:false})
  // O WebKit envia a pinça do trackpad como gesto em vez da roda com Ctrl.
  let pinch=1
  listen(board,'gesturestart',e=>{e.preventDefault();pinch=1},{passive:false})
  listen(board,'gesturechange',e=>{
    e.preventDefault()
    if(e.scale>0){zoom(e.scale/pinch,local(e));pinch=e.scale}
  },{passive:false})

  listen(board,'keydown',e=>{
    if(e.key==='Escape'&&(!keyPanel.hidden||!finder.hidden||!reading.hidden)){
      const returnTo=!finder.hidden?locate:!reading.hidden?monitor:keyToggle
      showKey(false);showFinder(false);showReading(false)
      returnTo.focus({preventScroll:true})
      e.preventDefault();e.stopPropagation()
      return
    }
    if(e.key==='Escape'&&(drag||pending)){
      cancel();e.preventDefault();e.stopPropagation()
      return
    }
    if(keyBox.contains(e.target)){
      if(e.target.matches('input,select'))e.stopPropagation()
      return
    }
    if(drag||e.ctrlKey||e.altKey||e.metaKey)return
    const face=e.target.closest('.mc-face'),step=e.shiftKey?40:10
    const delta={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key]
    if(e.key==='/'&&!keyBox.hidden)showFinder(true)
    else if(e.key==='+'||e.key==='=')zoom(1.2)
    else if(e.key==='-')zoom(1/1.2)
    else if(e.key==='0')fit()
    else if(face&&e.shiftKey&&e.key===' '&&!config.locked())toggleSelection(cardOf(face).node.id)
    else if(face&&e.key==='Enter'&&!config.locked())config.edit(cardOf(face).node.id)
    else if(delta){
      const [x,y]=delta
      const items=(face||e.target.matches('.mc-note,.mc-group-title'))&&moving(e.target)
      if(items&&!config.locked()){
        moveItems(items,offset(items,'x',x*step),offset(items,'y',y*step))
        commitMove(items)
        revealElement(e.target)
      }else{
        tx-=x*step*3;ty-=y*step*3;view()
      }
    }else return
    e.preventDefault()
    e.stopPropagation()
  })
  listen(board,'focusin',e=>{
    if(!world.contains(e.target)||drag||!e.target.matches(':focus-visible'))return
    revealElement(e.target.closest('.mc-node')||e.target)
    if(pending&&e.target.dataset.port)showLink(pin(cardOf(e.target),e.target.dataset.port))
  })
  const accepts=e=>!config.locked()&&Array.from(e.dataTransfer?.types||[]).includes(mime)
  // No Mac o NSDraggingDestination da janela recebe anexos. Manter o gesto
  // da paleta no WebKit evita entregá-lo ao recetor de ficheiros do Finder.
  const palette=host.closest('#mesa')?.querySelector('.ms-palette')
  if(palette&&state.platform!=='desktop'){
    for(const button of palette.querySelectorAll('[data-block]'))button.draggable=false
    let held,skip
    function release(){
      const d=held
      held=null
      if(!d)return
      if(d.preview){
        skip=d.button
        d.preview.remove()
      }
      if(d.button.hasPointerCapture(d.pointer))d.button.releasePointerCapture(d.pointer)
    }
    listen(palette,'pointerdown',e=>{
      skip=null
      const button=e.target.closest('[data-block]')
      if(!button||held||drag||config.locked()||e.button!==0)return
      if(e.isTrusted)button.setPointerCapture(e.pointerId)
      held={button,pointer:e.pointerId,x:e.clientX,y:e.clientY}
    })
    listen(palette,'pointermove',e=>{
      if(held?.pointer!==e.pointerId)return
      if(config.locked())return release()
      if(!held.preview){
        if(Math.hypot(e.clientX-held.x,e.clientY-held.y)<5)return
        held.preview=create(host,'div','mc-drop')
        held.preview.textContent=held.button.dataset.dragLabel||held.button.textContent
        held.preview.style.borderLeftColor=held.button.style.getPropertyValue('--mc-color')
      }
      held.preview.style.transform='translate('+e.clientX+'px,'+e.clientY+'px) translate(-50%,-50%)'
    })
    listen(palette,'pointerup',e=>{
      if(held?.pointer!==e.pointerId)return
      const {button,preview}=held
      release()
      if(!preview||config.locked()||!board.contains(document.elementFromPoint(e.clientX,e.clientY)))return
      cancel()
      const p=center(local(e))
      config.drop(button.dataset.block,p.x,p.y)
    })
    // A captura do ponteiro volta a enviar o clique ao botão após o arrasto.
    listen(palette,'click',e=>{
      if(!skip||!e.detail||!skip.contains(e.target))return
      skip=null
      e.preventDefault()
      e.stopPropagation()
    },{capture:true})
    for(const name of ['pointercancel','lostpointercapture']){
      listen(palette,name,e=>{if(held?.pointer===e.pointerId)release()})
    }
    listen(window,'blur',release)
    listen(window,'keydown',e=>{
      if(!held||e.key!=='Escape')return
      release();e.stopPropagation();e.preventDefault()
    },{capture:true})
    abort.signal.addEventListener('abort',release)
  }
  listen(board,'dragover',e=>{
    if(!accepts(e))return
    e.preventDefault()
    e.dataTransfer.dropEffect='copy'
  })
  listen(board,'drop',e=>{
    if(!accepts(e))return
    e.preventDefault()
    cancel()
    const type=e.dataTransfer.getData(mime),p=center(local(e))
    // O catálogo da Mesa valida o tipo, como ao clicar na paleta.
    config.drop(type,p.x,p.y)
  })
  function destroy(){
    abort.abort()
    resize.disconnect()
    cancel()
    board.remove()
    cards.clear();groups.clear();notes.clear();links.length=0
  }
  return {render,fit,present,fitResults,zoom,center,reveal,revealNote,destroy}
}
