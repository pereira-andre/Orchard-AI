'use strict'

// Coordenadas em unidades da mesa. Só os callbacks podem alterar o circuito.
function mesaCanvas(host,config){
  const W=202,H=96, mime='application/x-orchard-block'
  const sources=new Set(['text','project','file','site'])
  const names={in:uiText('Entrada','Input'),out:uiText('Saída','Output'),yes:uiText('Sim','Yes'),no:uiText('Não','No')}
  const states={running:uiText('A executar','Running'),done:uiText('Concluído','Completed'),error:uiText('Erro','Error'),waiting:uiText('Em espera','Waiting'),skipped:uiText('Ignorado','Skipped')}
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
  board.setAttribute('aria-label',uiText('Mesa de trabalho. Usa Tab para percorrer os blocos e as portas. As setas deslocam a vista, mais e menos ampliam ou reduzem, zero ajusta tudo.','Agent Canvas. Use Tab to move between blocks and ports. Use arrow keys to pan, plus and minus to zoom and zero to fit the circuit.'))
  const world=create(board,'div','mc-world')
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg')
  svg.setAttribute('class','mc-lines')
  svg.setAttribute('aria-hidden','true')
  world.append(svg)
  function path(cls){
    const p=document.createElementNS(svg.namespaceURI,'path')
    p.setAttribute('class',cls)
    svg.append(p)
    return p
  }
  const preview=path('mc-preview'), cards=new Map(), links=[]
  const abort=new AbortController()
  const listen=(target,type,fn,opts)=>target.addEventListener(type,fn,{...opts,signal:abort.signal})
  let scale=1,tx=0,ty=0,first=true,selected=null,drag=null,pending=null,suppressClick=false

  function view(){
    world.style.transform='translate('+tx+'px,'+ty+'px) scale('+scale+')'
    const step=20*scale*(scale<.5?2:1)
    board.style.backgroundSize=step+'px '+step+'px'
    board.style.backgroundPosition=(tx-step/2)+'px '+(ty-step/2)+'px'
  }
  function local(e){
    const r=board.getBoundingClientRect()
    return {x:e.clientX-r.left,y:e.clientY-r.top}
  }
  const point=({x,y})=>({x:(x-tx)/scale,y:(y-ty)/scale})
  const middle=()=>({x:board.clientWidth/2,y:board.clientHeight/2})
  function center(pos=middle()){
    const p=point(pos)
    return {x:Math.round(p.x-W/2),y:Math.round(p.y-H/2)}
  }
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
    const nodes=[...cards.values()]
    if(nodes.length){
      const xs=nodes.map(c=>c.x),ys=nodes.map(c=>c.y)
      let l=Math.min(...xs),t=Math.min(...ys),r=Math.max(...xs)+W,b=Math.max(...ys)+H
      for(const link of links){
        const out=pin(link.a,link.key),input=pin(link.b,'in')
        if(input.x-out.x>=44)continue
        l=Math.min(l,input.x-66)
        r=Math.max(r,out.x+66)
        if(Math.abs(input.y-out.y)<152)b=Math.max(b,out.y+102,input.y+102)
      }
      scale=Math.max(.15,Math.min(1,(2*x-72)/(r-l),(2*y-72)/(b-t)))
      tx=x-(l+r)*scale/2
      ty=y-(t+b)*scale/2
    }else{
      scale=1;tx=0;ty=0
    }
    first=false
    view()
    config.zoomed(scale)
  }
  const resize=new ResizeObserver(()=>{if(first)fit()})
  resize.observe(board)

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
    c.face.setAttribute('aria-pressed',String(node.id===selected))
    c.face.setAttribute('aria-description',locked?uiText('Selecionar bloco','Select block'):uiText('Enter para editar, espaço para selecionar, setas para mover','Press Enter to edit, Space to select or arrow keys to move'))
    for(const [key,port] of c.ports){
      port.disabled=locked
      port.title=names[key]+' · '+node.name
      port.setAttribute('aria-label',port.title)
      port.setAttribute('aria-pressed',String(port===pending))
      port.classList.remove('mc-linked')
    }
    if(drag?.card!==c||!drag.moved)position(c,node.x,node.y)
  }
  const cardOf=el=>cards.get(el.closest('.mc-node')?.dataset.node)
  function pin(c,key){
    return {x:c.x+(key==='in'?0:W),y:c.y+(key==='yes'?29:key==='no'?67:H/2)}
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
      button.style.transform='translate('+(x-12)+'px,'+(y-12)+'px)'
      button.style.setProperty('--mc-angle',angle+'rad')
    }
    return line
  }
  function draw(link){
    const {a,b,key,button,wire}=link
    wire.setAttribute('d',curve(pin(a,key),pin(b,'in'),button))
  }
  function updateLinks(edges,locked){
    let count=0
    edges.forEach(({from,to,port='out'},index)=>{
      const a=cards.get(String(from)),b=cards.get(String(to))
      if(!a?.ports.has(port)||!b?.ports.has('in'))return
      a.ports.get(port).classList.add('mc-linked')
      b.ports.get('in').classList.add('mc-linked')
      if(!links[count])links.push({wire:path('mc-wire'),button:create(world,'button','mc-edge')})
      const link=links[count++],{wire,button}=link
      Object.assign(link,{a,b,key:port})
      const active=from===selected||to===selected
      wire.classList.toggle('mc-active',active)
      button.classList.toggle('mc-active',active)
      button.dataset.edge=index
      button.disabled=locked
      button.title=uiText('Desligar ','Disconnect ')+a.node.name+' ('+names[port]+uiText(') de ',') from ')+b.node.name
      button.setAttribute('aria-label',button.title)
      draw(link)
    })
    while(links.length>count){
      const {wire,button}=links.pop()
      wire.remove();button.remove()
    }
  }
  function render(graph,id,run={}){
    const locked=config.locked()
    selected=id
    board.classList.toggle('mc-locked',locked)
    const keys=new Map(graph.nodes.map(n=>[String(n.id),n]))
    for(const [key,c] of cards){
      if(keys.get(key)?.type===c.node.type)continue
      c.el.remove()
      cards.delete(key)
    }
    if(locked||(pending&&!board.contains(pending))||(drag?.card&&!board.contains(drag.card.el)))cancel()
    for(const [key,node] of keys){
      if(!cards.has(key))cards.set(key,addCard(node))
      updateCard(cards.get(key),node,run?.[key],locked)
    }
    updateLinks(graph.edges,locked)
    if(first)fit()
    else view()
  }

  function startLink(port){
    pending?.setAttribute('aria-pressed','false')
    pending=port
    pending?.setAttribute('aria-pressed','true')
    board.classList.toggle('mc-linking',!!port)
    board.classList.toggle('mc-from-input',port?.dataset.port==='in')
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
  function moveCard(c,x,y){
    position(c,x,y)
    for(const l of links)if(l.a===c||l.b===c)draw(l)
  }
  function endDrag(){
    const d=drag
    drag=null
    board.classList.remove('mc-panning')
    d?.card?.el.classList.remove('mc-dragging')
    if(d?.target.hasPointerCapture(d.pointer))d.target.releasePointerCapture(d.pointer)
    return d
  }
  function cancel(){
    const d=endDrag()
    if(d)suppressClick=true
    if(d?.card&&d.moved)moveCard(d.card,d.card.node.x,d.card.node.y)
    startLink(null)
  }

  listen(board,'pointerdown',e=>{
    suppressClick=false
    if(drag||e.button>1||e.target.closest('.mc-edge'))return
    const card=cardOf(e.target),port=e.target.closest('.mc-port')
    if(card&&config.locked())return
    const pan=!card||e.button===1
    const target=pan?board:port||card.face
    target.setPointerCapture(e.pointerId)
    drag={pointer:e.pointerId,target,pan,card:pan?null:card,port:pan?null:port,
          x:e.clientX,y:e.clientY,tx,ty,moved:false}
    if(pan)board.focus({preventScroll:true})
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
      else if(!d.port)d.card.el.classList.add('mc-dragging')
    }
    if(d.pan){
      tx=d.tx+dx;ty=d.ty+dy;view()
    }else if(config.locked())cancel()
    else if(d.port)showLink(point(local(e)))
    else moveCard(d.card,Math.round(d.card.node.x+dx/scale),Math.round(d.card.node.y+dy/scale))
  })
  listen(board,'pointerup',e=>{
    if(drag?.pointer!==e.pointerId)return
    if(drag.card&&config.locked())return cancel()
    const d=endDrag()
    suppressClick=d.moved
    if(!d.moved||d.pan)return
    if(d.port){
      const target=document.elementFromPoint(e.clientX,e.clientY)
      connect(target&&board.contains(target)?target.closest('.mc-port'):null)
    }else config.move(d.card.node.id,d.card.x,d.card.y)
  })
  for(const name of ['pointercancel','lostpointercapture']){
    listen(board,name,e=>{if(drag?.pointer===e.pointerId)cancel()})
  }
  listen(window,'blur',cancel)
  listen(board,'pointerleave',()=>{if(!drag)preview.removeAttribute('d')})
  listen(board,'click',e=>{
    if(suppressClick&&e.detail){suppressClick=false;return}
    const port=e.target.closest('.mc-port'),edge=e.target.closest('.mc-edge')
    if(port)return connect(port)
    startLink(null)
    if(edge){if(!config.locked())config.removeEdge(Number(edge.dataset.edge));return}
    config.select(cardOf(e.target)?.node.id??null)
  })
  listen(board,'dblclick',e=>{
    if(!config.locked()&&e.target.closest('.mc-face'))config.edit(cardOf(e.target).node.id)
  })
  listen(board,'wheel',e=>{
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
    if(e.ctrlKey||e.altKey||e.metaKey)return
    const face=e.target.closest('.mc-face'),step=e.shiftKey?40:10
    const delta={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key]
    if(e.key==='Escape'&&(drag||pending))cancel()
    else if(drag)return
    else if(e.key==='+'||e.key==='=')zoom(1.2)
    else if(e.key==='-')zoom(1/1.2)
    else if(e.key==='0')fit()
    else if(face&&e.key==='Enter'&&!config.locked())config.edit(cardOf(face).node.id)
    else if(delta){
      const [x,y]=delta
      if(face&&!config.locked()){
        const c=cardOf(face)
        config.move(c.node.id,c.x+x*step,c.y+y*step)
      }else{
        tx-=x*step*3;ty-=y*step*3;view()
      }
    }else return
    e.preventDefault()
    e.stopPropagation()
  })
  listen(board,'focusin',e=>{
    if(e.target===board||drag||!e.target.matches(':focus-visible'))return
    const r=(e.target.closest('.mc-node')||e.target).getBoundingClientRect(),b=board.getBoundingClientRect()
    tx+=Math.max(0,b.left+18-r.left)-Math.max(0,r.right-b.right+18)
    ty+=Math.max(0,b.top+18-r.top)-Math.max(0,r.bottom-b.bottom+18)
    view()
    if(pending&&e.target.dataset.port)showLink(pin(cardOf(e.target),e.target.dataset.port))
  })
  const accepts=e=>!config.locked()&&Array.from(e.dataTransfer?.types||[]).includes(mime)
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
    if(sources.has(type)||['agent','fn','code','condition','merge','output'].includes(type))config.drop(type,p.x,p.y)
  })
  function destroy(){
    abort.abort()
    resize.disconnect()
    cancel()
    board.remove()
    cards.clear();links.length=0
  }
  return {render,fit,zoom,center,destroy}
}
