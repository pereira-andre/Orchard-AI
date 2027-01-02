'use strict'

// The model can comment on the topology. All graph writes are reviewed local operations.
function mesaCopilot({call,openSheet,sheet,btn,types,active,graph,select,replace,begin}){
  const t=uiText, title=t('Copiloto','Copilot')
  let question='', response='', failed='', fingerprint='', choices=[], proposal=null, suggestion=null
  const label=n=>n.name||types[n.type][0]
  const number=n=>graph().nodes.indexOf(n)+1
  const name=n=>number(n)+' · '+label(n)
  const input=()=>sheet.querySelector('#ms-question')
  const back=()=>btn('copilot','back',t('Voltar','Back'))
  function options(g){
    const changes=[]
    if(g.nodes.length>=32||g.edges.length>=64)return changes
    for(const n of g.nodes){
      if(n.type==='output')continue
      const ports=n.type==='condition'?['yes','no']:['out']
      for(const port of ports){
        if(g.edges.some(e=>e.from===n.id&&(e.port||'out')===port))continue
        const part=port==='yes'?t(' · Sim',' · Yes'):port==='no'?t(' · Não',' · No'):''
        changes.push({n,port,kind:'output',part,
          text:t('Mostrar a saída deste ramo','Show the result of this branch'),
          why:t('A saída não tem destino. Liga-a a um resultado para a poderes consultar.',
                'This exit has no destination. Connect it to a result so you can read the value.')})
      }
    }
    for(const [index,e] of g.edges.entries()){
      const n=g.nodes.find(b=>b.id===e.from), dest=g.nodes.find(b=>b.id===e.to)
      if(!n||!dest||['supervisor','approval'].includes(n.type))continue
      if(['notify','document','output'].includes(dest.type)){
        changes.push({n,dest,index,kind:'approval',text:t('Pedir aprovação antes de continuar','Ask for approval before continuing'),
          why:t('A execução espera pela tua decisão. Este circuito só poderá correr manualmente.',
                'The run waits for your decision. This makes the circuit manual only.')})
        if(['agent','text','site','file','library'].includes(n.type))
          changes.push({n,dest,index,kind:'fn',text:t('Limpar espaços das margens','Trim surrounding whitespace'),
            why:t('Remove espaços e quebras de linha no início e no fim do texto.',
                  'Remove leading and trailing spaces and line breaks from the text.')})
      }
    }
    return changes
  }
  function open(){
    const g=graph(), key=JSON.stringify(g)
    if(key!==fingerprint){question=response=failed='';suggestion=null;fingerprint=key}
    proposal=null
    choices=options(g)
    const row=(opt,i)=>'<button data-m="copilotChange" data-index="'+i+'" class="ms-row">'+
      icon(types[opt.kind][1],18)+'<span>'+esc(opt.text)+'<small>'+esc(name(opt.n)+(opt.dest?' → '+name(opt.dest):opt.part))+'</small></span>'+icon('chev',16)+'</button>'
    const index=choices.findIndex(opt=>suggestion&&opt.kind===suggestion.kind&&
      number(opt.n)===suggestion.source&&(opt.dest?number(opt.dest):0)===suggestion.target&&
      (opt.dest?g.edges[opt.index].port:opt.port)===suggestion.port)
    const recommendation=index>=0?row(choices[index],index):btn('inspectPlan','search',t('Ver diagnóstico','View diagnostics'))
    const alternatives=choices.map((opt,i)=>i===index?'':row(opt,i)).join('')
    const map=g.nodes.map((n,i)=>'<button data-m="copilotFocus" data-index="'+i+'" title="'+esc(types[n.type][0])+'">'+esc(name(n))+'</button>').join('')
    openSheet(title,'<div class="mo-panel">'+
      '<div class="mo-map">'+map+'</div>'+
      (failed?'<p class="ms-error">'+esc(failed)+'</p>':'')+
      (response?'<div class="mo-answer"><b>'+t('Análise do modelo local','Local model review')+'</b><p>'+esc(response)+'</p>'+recommendation+'</div>':'')+
      '<label>'+t('O que queres melhorar?','What would you like to improve?')+
      '<textarea id="ms-question" maxlength="1000" rows="2" placeholder="'+
      t('Como posso evitar entregas incompletas?','How can I avoid incomplete deliveries?')+'">'+esc(question)+'</textarea></label>'+
      '<p>'+t('O modelo recebe a tua pergunta, tipos de bloco e ligações. Os nomes, instruções e conteúdos dos blocos ficam de fora.',
              'The model gets your question, block types and connections. Block names, instructions and contents stay private.')+'</p>'+
      (alternatives?'<h3>'+t('Alterações locais para rever','Local edits to review')+'</h3>'+alternatives:'')+
      '</div>',btn('inspectPlan','search',t('Diagnóstico','Diagnostics'))+
      btn('copilotAsk','wand',t('Analisar com IA','Ask local AI'),'','ms-primary'))
    input().oninput=()=>{question=input().value}
  }
  async function ask(){
    if(!input())return
    question=input().value
    const reply=await call('Copilot',{graph:graph(),description:question})
    if(!active())return call('Stop',{job:reply.job})
    sheet.close()
    begin(reply.job)
  }
  async function preview(el){
    const op=choices[Number(el.dataset.index)]
    if(!op||fingerprint!==JSON.stringify(graph()))return open()
    const next=JSON.parse(fingerprint)
    const id='m'+crypto.getRandomValues(new Uint32Array(2)).join('')
    const block={id,type:op.kind,name:types[op.kind][0],config:op.kind==='fn'?{op:'trim'}:op.kind==='approval'?
      {question:t('Aprovas este resultado?','Do you approve this result?')}:{},
      x:Math.min(99000,Math.max(-99000,op.n.x+282)),y:Math.max(-99000,Math.min(90000,op.n.y))}
    while(next.nodes.some(n=>Math.abs(n.x-block.x)<247&&Math.abs(n.y-block.y)<110))block.y+=135
    next.nodes.push(block)
    if(op.dest){
      const edge=next.edges[op.index]
      next.edges.splice(op.index,1,{...edge,to:id},{from:id,to:op.dest.id,port:'out'})
    }else next.edges.push({from:op.n.id,to:id,port:op.port})
    const {issues}=await call('Check',{graph:next})
    if(!active()||!sheet.open||!input())return
    proposal={next,id}
    const path=esc(name(op.n)+(op.part||''))+' → <b>'+esc(block.name)+'</b>'+(op.dest?' → '+esc(name(op.dest)):'')
    const warnings=issues.map(i=>'<p class="ms-error">'+esc(i.message)+'</p>').join('')
    openSheet(t('Rever alteração','Review change'),'<div class="mo-panel"><p>'+esc(op.why)+'</p><div class="mo-answer">'+path+'</div>'+
      warnings+'<p>'+t('Adiciona um bloco ao desenho. Podes desfazer antes de guardar. Não inicia uma execução.',
      'Adds one block to the drawing. You can undo it before saving. No run will start.')+'</p></div>',
      back()+btn('copilotApply','plus',t('Aplicar ao desenho','Apply to drawing'),'','ms-primary'))
  }
  return {open,ask,preview,answer(plan,error){response=plan?.review;failed=error;suggestion=plan?.suggestion;open()},
    focus(el){const n=graph().nodes[Number(el.dataset.index)];if(n){sheet.close();select(n.id)}},
    apply(){if(!proposal||fingerprint!==JSON.stringify(graph()))return open()
      sheet.close();replace(proposal.next,proposal.id);proposal=null}}
}
