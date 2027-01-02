  // Paleta e inspetor reais. A transferência usa o mesmo MIME da janela.
  const check=(ok,message)=>{if(!ok)throw Error(message)}
  const mid=el=>{
    const r=el.getBoundingClientRect()
    return {clientX:r.left+r.width/2,clientY:r.top+r.height/2}
  }
  const sel=s=>document.querySelector('#mesa '+s)
  const action=name=>click('#mesa [data-m="'+name+'"]')
  const view=()=>new DOMMatrix(getComputedStyle(sel('.mc-world')).transform)
  const pointer=(target,type,pos,opts={})=>target.dispatchEvent(new PointerEvent('pointer'+type,
    {pointerId:72,bubbles:true,cancelable:true,...pos,...opts}))
  a('mesa')
  await wait(()=>sel('[data-m=new]')&&!sel('[data-m=new]').disabled)
  action('new')
  action('plus')
  const zoom=view().a
  function drop(type){
    const board=sel('.mc-board'),data=new DataTransfer()
    function transfer(el,name){
      const event=new MouseEvent(name,{...mid(board),bubbles:true,cancelable:true})
      Object.defineProperty(event,'dataTransfer',{value:data})
      el.dispatchEvent(event)
      return event.defaultPrevented
    }
    transfer(sel('[data-block="'+type+'"]'),'dragstart')
    check(transfer(board,'dragover')&&transfer(board,'drop'),'Largada recusada de '+type)
    check(sel('[data-type="'+type+'"]')&&view().a===zoom,'Falta o bloco ou a escala mudou ao largar '+type)
  }
  drop('approval')
  const review=sel('[data-block=supervisor]')
  function dragReview(target){
    pointer(review,'down',mid(review))
    pointer(review,'move',mid(target))
    pointer(review,'up',mid(target))
    review.dispatchEvent(new MouseEvent('click',{bubbles:true,detail:1}))
  }
  const reviewCount=()=>document.querySelectorAll('#mesa [data-type=supervisor]').length
  dragReview(sel('[data-m=back]'))
  check(!reviewCount()&&!sel('.mc-drop'),'Largada fora da Mesa')
  dragReview(sel('.mc-board'))
  check(reviewCount()===1&&view().a===zoom&&!sel('.mc-drop'),'Arrastar Supervisor uma única vez')
  const before=String(view())
  action('hide')
  check(String(view())===before,'Fechar o inspetor alterou a vista')
  sel('[data-type=supervisor] .mc-face').click()
  check(String(view())===before,'Abrir o inspetor alterou a vista')
  dragReview(review)
  check(reviewCount()===2&&view().a===zoom,'Clique simples depois de arrastar')
  mesa.close()

  // Superfície real com coordenadas fixas. Os callbacks registam as transações.
  const root=document.createElement('dialog'),host=document.createElement('div')
  root.id='mesa'
  host.style.cssText='position:relative;width:min(760px,100%);height:min(490px,100%);margin:auto'
  root.append(host)
  document.body.append(root)
  root.showModal()
  const graph={
    nodes:[['a','condition',0,0],['b','fn',282,0],['c','output',282,180]].map(([id,type,x,y])=>({id,name:id,type,x,y})),
    edges:[{from:'a',to:'b',port:'yes'}]
  }
  let ids=[],locked=false,picker,edge,edited,moves=[],noteMove,joined
  const render=()=>surface.render(graph,null,{},ids)
  const surface=mesaCanvas(host,{
    locked:()=>locked,zoomed:()=>{},describe:()=>({label:'',color:'#558abe',subtitle:'',icon:''}),
    selectMany:next=>{ids=next;render()},select:id=>{ids=id?[id]:[];render()},
    moveMany:next=>{moves.push(next);render()},moveNote:(id,x,y)=>{noteMove={id,x,y};render()},
    connect:(a,b,p)=>{joined=[a,b,p]},pick:p=>{picker=p},openPicker:p=>{picker=p},
    removeEdge:i=>{edge=i},editGroup:id=>{edited=id},editNote:id=>{edited=id}
  })
  render()
  const board=sel('.mc-board')
  const face=id=>sel('[data-node="'+id+'"] .mc-face')
  const at=(x,y)=>{
    const m=view(),r=board.getBoundingClientRect()
    return {clientX:r.left+m.e+x*m.a,clientY:r.top+m.f+y*m.d}
  }
  function drag(target,from,to,opts={}){
    pointer(target,'down',from,opts)
    pointer(board,'move',to,opts)
    pointer(board,'up',to,opts)
  }
  const shift=id=>face(id).dispatchEvent(new MouseEvent('click',{bubbles:true,shiftKey:true}))
  shift('a');shift('b');shift('b')
  check(ids.join()==='a','Shift e clique não alternam a seleção')
  drag(board,at(-12,-12),at(480,104),{shiftKey:true})
  check(ids.join()==='a,b'&&sel('[data-node=b] .mc-face[aria-pressed=true]'),'Seleção por área')
  pointer(face('a'),'down',mid(face('a')))
  pointer(board,'move',at(141,226))
  check(!sel('.mc-guide-y').hidden,'Falta a guia de alinhamento')
  board.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))
  check(!moves.length&&sel('.mc-guide-y').hidden&&Math.abs(mid(face('a')).clientY-at(101,48).clientY)<1,'Anular o arrasto')
  drag(face('a'),mid(face('a')),at(141,226))
  check(moves.length===1&&moves[0].length===2&&moves[0][0].y===180&&moves[0][1].x-moves[0][0].x===282,'Translação e alinhamento da seleção')
  const out=sel('[data-port=no]'),input=sel('[data-node=c] [data-port=in]')
  drag(out,mid(out),mid(input))
  check(joined?.join()==='a,c,no','Ligação entre portas')
  for(const port of [out,input]){
    drag(port,mid(port),at(121,132))
    check(picker?.port===port.dataset.port&&picker.id===port.closest('[data-node]').dataset.node&&Math.abs(picker.x-20)<=1,'Escolher bloco ao largar um cabo')
  }
  board.dispatchEvent(new MouseEvent('dblclick',{bubbles:true,...at(250,144)}))
  check(!picker.port&&Math.abs(picker.x-149)<=1,'Adicionar por duplo clique na grelha')
  sel('[data-insert="0"]').click()
  check(picker.edge===0&&Math.abs(picker.x-141)<=1,'Inserir no meio da ligação')
  sel('[data-edge="0"]').click()
  check(edge===0,'Desligar cabo')
  graph.groups=[{id:'g',name:'Revisão',color:'green',nodes:['a','b']}]
  graph.notes=[{id:'n',text:'Ler <a> & confirmar',color:'amber',x:0,y:180}]
  render();surface.fit()
  const group=sel('.mc-group-title'),note=sel('.mc-note')
  check(note.textContent===graph.notes[0].text&&!note.querySelector('a'),'Texto da nota')
  group.click()
  check(edited==='g','Editar grupo')
  note.click()
  check(edited==='n','Editar nota')
  const by=(target,dx,dy)=>{
    const p=mid(target)
    drag(target,p,{clientX:p.clientX+dx*view().a,clientY:p.clientY+dy*view().d},{altKey:true})
  }
  by(group,37,42)
  check(moves.length===2&&Math.abs(moves[1][1].x-319)<=1,'Mover membros pelo título')
  face('a').dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}))
  check(moves.length===3&&moves[2][0].x===10&&moves[2][1].x===292,'Mover a seleção com o teclado')
  by(note,56,30)
  check(noteMove?.id==='n'&&Math.abs(noteMove.y-210)<=1,'Mover nota')
  surface.zoom(2.2)
  const mini=sel('.mc-mini'),toggle=sel('.mc-map-toggle'),map=sel('.mc-map')
  check(!mini.hidden,'Falta o minimapa para navegar fora da vista')
  if(map.hidden)toggle.click()
  const old=view().e
  by(map,12,0)
  check(view().e!==old,'Navegar no minimapa')
  toggle.click()
  check(map.hidden,'Recolher o minimapa')
  locked=true;surface.render(graph,null,{a:{state:'rejected'}},ids)
  check(sel('[data-node=a]').dataset.state==='rejected','Destacar uma revisão recusada')
  by(group,40,40)
  check(moves.length===3&&out.disabled&&note.disabled&&sel('[data-insert]').disabled,'Bloqueio durante a execução')
  // A cor pertence aos dados que saem da porta, e não à categoria do bloco.
  locked=false
  const kinds=['text','number','file','image','decision','json']
  const routes={nodes:[],edges:[]}
  for(const [i,type] of kinds.entries()){
    const id='src'+i,to='dst'+i
    routes.nodes.push({id,type,name:type,x:0,y:i*155},{id:to,type:'output',name:to,x:282,y:i*155})
    routes.edges.push({from:id,to,port:'out'})
  }
  surface.render(routes,null)
  surface.fit()
  const wires=()=>[...board.querySelectorAll('.mc-wire')]
  const port=(id,key)=>sel('[data-node="'+id+'"] [data-port="'+key+'"]')
  const strokes=()=>wires().map(w=>getComputedStyle(w).stroke)
  const key=sel('.mc-key-toggle'),panel=sel('.mc-key-panel')
  const row=kind=>panel.querySelector('[data-wire="'+kind+'"]')
  check(wires().map(w=>w.dataset.wire).join()===kinds.join(),'Tipo de cabo incorreto')
  for(const [i,kind] of kinds.entries()){
    const dest=port('dst'+i,'in'),src=port('src'+i,'out')
    const name=row(kind).querySelector('.mc-key-name').textContent
    check(!port('src'+i,'in')&&src.dataset.wire===kind&&dest.dataset.wire===kind,'Portas de '+kind)
    check(src.getAttribute('aria-label').includes(name)&&dest.title.includes(name)&&
          sel('[data-insert="'+i+'"]').title.includes(name),'Etiqueta do tipo '+name)
  }
  const doc=document.documentElement,theme=doc.dataset.theme
  try{
    for(const mode of ['light','dark']){
      doc.dataset.theme=mode
      check(new Set(strokes()).size===6&&!strokes().includes('none'),'Cores indistintas em '+mode)
    }
  }finally{doc.dataset.theme=theme}
  const colors=strokes()
  surface.render(routes,'src4')
  check(strokes().join()===colors.join(),'A seleção trocou as cores dos tipos')
  key.click()
  check(key.getAttribute('aria-expanded')==='true'&&!panel.hidden&&panel.clientWidth>200,'Legenda dos cabos')
  row('image').click()
  check(row('image').getAttribute('aria-pressed')==='true'&&wires().filter(w=>w.classList.contains('mc-muted')).length===5,'Destacar as imagens')
  key.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))
  check(panel.hidden&&!sel('.mc-wire.mc-muted'),'Fechar legenda e limpar destaque')
  const chained={
    nodes:['number','condition','wait','approval','notify','output'].map((type,i)=>({id:'step'+i,type,name:type,x:i*282,y:0})).reverse(),
    edges:Array.from({length:5},(_,i)=>({from:'step'+i,to:'step'+(i+1),port:i===1?'yes':'out'}))
  }
  const shape=JSON.stringify(chained)
  locked=true
  surface.render(chained,null,{step0:{state:'done'},step1:{state:'running'},step5:{state:'skipped'}})
  check(wires().map(w=>w.dataset.wire).join()==='number,decision,number,number,number','Tipo ao atravessar uma condição')
  check(wires()[0].classList.contains('mc-flow')&&wires()[4].classList.contains('mc-skipped'),'Execução e percurso ignorado')
  key.click()
  check(row('number').querySelector('.mc-count').textContent==='4'&&row('file').disabled,'Contagem dos tipos')
  key.click()
  check(JSON.stringify(chained)===shape,'A legenda alterou o circuito')
  locked=false
  const fn=chained.nodes.at(-1)
  fn.type='fn'
  fn.config={op:'lines'}
  surface.render(chained,null)
  check(wires()[0].dataset.wire==='number'&&!sel('.mc-flow'),'Contagem numérica e limpeza do percurso')
  fn.config.op='upper'
  surface.render(chained,null)
  check(wires()[0].dataset.wire==='text','Mudança de operação')
  surface.render(chained,null,{step0:{state:'done',outputType:'json'}})
  check(wires().at(-1).dataset.wire==='json','Tipo de dados confirmado na execução')
  const src=port('step0','out')
  src.click()
  check(sel('.mc-preview').dataset.wire==='json','Pré-visualização do cabo')
  src.click()
  check(!sel('.mc-preview').dataset.wire,'Fim da pré-visualização')
  const stops={
    nodes:['json','extract','repeat','document','output'].map((type,i)=>({id:'s'+i,type,name:type,x:i*282,y:0})),
    edges:Array.from({length:4},(_,i)=>({from:'s'+i,to:'s'+(i+1),port:'out'}))
  }
  const fixed='{"stops":["Lisboa","Coimbra"],"orders":[{"price":12,"ready":true}]}'
  function extract(value,path,expected){
    stops.nodes[0].config={value}
    stops.nodes[1].config={path}
    surface.render(stops,null)
    check(wires()[1].dataset.wire===expected,'Tipo previsto de '+path)
  }
  extract(fixed,'stops','json')
  check(wires().map(w=>w.dataset.wire).join()==='json,json,json,file','Tipos do relatório antes da execução')
  extract(fixed,'orders[0]','json')
  extract(fixed,'orders.0.price','number')
  extract(fixed,'orders[0].ready','decision')
  extract(fixed,'stops.0','text')
  extract('[{"ok":false}]','[0].ok','decision')
  extract(fixed,'stops.length','text')
  extract(fixed,'__proto__','text')
  extract(fixed,'orders..0','text')
  extract(fixed,'orders[1]','text')
  extract('{','stops','text')
  extract(fixed+' '.repeat(12000),'stops','text')
  // The receiving Merge is active on both wires. Only the chosen port may expose a value.
  const nested={
    nodes:['number','condition','merge'].map((type,i)=>({id:'s'+i,type,name:type,x:i*282,y:0})),
    edges:[{from:'s0',to:'s1',port:'out'},...['yes','no'].map(port=>({from:'s1',to:'s2',port}))]
  }
  locked=true
  const trace={s0:{state:'done',text:'28'},s1:{state:'done',port:'yes',text:'28'},s2:{state:'running'}}
  surface.render(nested,null,trace)
  check(wires()[1].classList.contains('mc-flow')&&!wires()[2].classList.contains('mc-flow')&&
    wires()[2].classList.contains('mc-skipped'),'O cabo da decisão ignorada ficou ativo')
  sel('.mc-monitor').click()
  check(sel('.mc-route').value==='1'&&sel('.mc-value').textContent==='28','Monitorizar a ligação ativa')
  sel('.mc-next').click()
  check(sel('.mc-value').hidden&&!sel('.mc-value').textContent.includes('28'),'O ramo ignorado mostrou dados')
  trace.s1.port='no'
  trace.s1.text='<b>falso</b>'+'*'.repeat(2100)
  surface.render(nested,null,trace)
  check(!sel('.mc-value').hidden&&sel('.mc-value').textContent.length===2001&&!sel('.mc-value b'),'Excerto seguro durante a execução')
  trace.s1.state='error'
  surface.render(nested,null,trace)
  check(sel('.mc-value').hidden,'A falha mostrou a saída anterior')
  locked=false
  surface.render(nested,null)
  check(sel('.mc-monitor').hidden&&sel('.mc-reading').hidden&&!sel('.mc-value').textContent,'Limpeza dos dados')
  check(board.querySelectorAll('.mc-hit').length===nested.edges.length,'Zonas de clique de ligações antigas')
  board.dispatchEvent(new KeyboardEvent('keydown',{key:'/',bubbles:true}))
  check(!sel('.mc-finder').hidden&&document.activeElement===sel('.mc-query'),'Localizar um bloco existente')
  set('#mesa .mc-query','mérge')
  check(board.querySelectorAll('.mc-match').length===1,'Procurar no desenho sem acentos')
  sel('.mc-query').dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))
  check(sel('.mc-finder').hidden,'Fechar a pesquisa na Mesa')
  surface.destroy()
  check(!host.firstChild,'A superfície ficou montada')
  root.close();root.remove()
