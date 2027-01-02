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
  surface.destroy()
  check(!host.firstChild,'A superfície ficou montada')
  root.close();root.remove()
