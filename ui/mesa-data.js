'use strict'

// Keep the block descriptions and editor fields together. Only the service reads project data.
const mesaData=(()=>{
  const t=uiText
  const types={
    number:[t('Número','Number'),'number','#359665',{value:'0'}],
    json:['JSON','braces','#80919d',{value:'{\n  "items": ["A", "B"]\n}'}],
    decision:[t('Decisão','Decision'),'branch','#c4932a',{value:'true'}],
    image:[t('Imagem','Image'),'image','#9873d4',{path:''}],
    extract:[t('Extrair','Extract'),'search','#708eae',{path:'items'}],
    memory:[t('Memória','Memory'),'brain','#a279c9',{op:'remember',key:'last'}],
    compare:[t('Comparar','Compare'),'compare','#498fb7',{op:'previous',key:'last',value:''}],
    wait:[t('Espera','Wait'),'clock','#bf8d35',{mode:'timer',seconds:'5',event:''}],
    repeat:[t('Repetir','Repeat'),'retry','#588bb8',{op:'trim',limit:'10',template:'{{index}}. {{item}}'}],
    variable:[t('Variável','Variable'),'braces','#558abe',{op:'set',key:'item',template:'{{input}}'}],
    database:[t('Base de dados','Database'),'database','#4b988a',{op:'put',table:'items',key:'latest'}],
    library:[t('Biblioteca','Library'),'book','#a38255',{limit:'3'}],
    notify:[t('Notificação','Notification'),'bell','#c88a45',{title:t('Aviso da Mesa','Canvas alert')}],
    document:[t('Documento','Document'),'doc','#c48a36',{format:'md',name:t('Relatório','Report')}],
    subcircuit:[t('Subcircuito','Subcircuit'),'circuit','#816ac1',{name:'',design:''}]
  }
  const sources=['text','project','file','site','number','json','decision','image']
  const choices={
    decision:{true:t('Verdadeiro','True'),false:t('Falso','False')},
    memory:{remember:t('Guardar entrada','Remember input'),recall:t('Ler valor','Recall value'),exchange:t('Ler e substituir','Read and replace')},
    compare:{previous:t('Com o valor anterior','With the previous value'),literal:t('Com um texto fixo','With fixed text')},
    wait:{timer:t('Temporizador','Timer'),event:t('Sinal manual','Manual signal'),alert:t('Próximo aviso do projeto','Next project alert')},
    repeat:{trim:t('Aparar espaços','Trim whitespace'),upper:t('Maiúsculas','Uppercase'),lower:t('Minúsculas','Lowercase'),template:t('Formatar cada item','Format each item')},
    variable:{set:t('Definir','Set'),get:t('Ler','Get'),template:t('Inserir em texto','Insert into text')},
    database:{put:t('Guardar ou substituir','Save or replace'),get:t('Consultar','Look up'),list:t('Listar chaves','List keys'),delete:t('Eliminar registo','Delete record')},
    document:{md:'Markdown',pdf:'PDF',xlsx:'Excel'}
  }
  const examples=[
    [t('Relatório de entregas','Delivery report'),t('Extrai uma lista, formata os itens e prepara um PDF.','Extract a list, format each item and prepare a PDF.'),['json','extract','repeat','document','output']],
    [t('Detetar alterações','Detect changes'),t('Compara duas execuções e avisa quando o texto muda.','Compare two runs and get an alert when the text changes.'),['text','compare','condition','notify','output','output']],
    [t('Checklist reutilizável','Reusable checklist'),t('Uma lista de tarefas formatada num subcircuito.','Format a task list in an embedded subcircuit.'),['text','subcircuit','output']],
    [t('Pesquisa com fontes','Search with sources'),t('Procura passagens na biblioteca ativa do projeto.','Find passages in the active project library.'),['text','library','output']]
  ]
  function sample(i, types){
    const labels=[
      [t('Encomendas','Orders'),t('Destinos','Destinations'),t('Numerar','Number items'),t('Guia de entrega','Delivery sheet'),t('Lista final','Final list')],
      [t('Estado','Status'),t('Última leitura','Last reading'),t('Mudou?','Changed?'),t('Avisar','Notify'),t('Alteração','Change'),t('Sem aviso','No alert')],
      [t('Tarefas','Tasks'),t('Preparar lista','Build checklist'),t('Checklist','Checklist')],
      [t('Pergunta','Question'),t('Procurar fontes','Find sources'),t('Passagens','Passages')]
    ][i]
    const graph={nodes:[{id:'input',type:'text',name:t('Lista','List'),config:{text:''},x:0,y:0},
      {id:'format',type:'repeat',name:t('Formatar','Format'),config:{op:'template',limit:'20',template:'[ ] {{item}}'},x:282,y:0},
      {id:'result',type:'output',name:t('Resultado','Result'),config:{},x:564,y:0}],
      edges:[{from:'input',to:'format',port:'out'},{from:'format',to:'result',port:'out'}]}
    const options=[
      [{value:JSON.stringify({order:1042,stops:['Lisboa','Coimbra','Porto']},null,2)},{path:'stops'},{op:'template'},{name:t('Guia de entrega','Delivery sheet'),format:'pdf'}],
      [{text:t('Em trânsito','In transit')},{key:'demo-status'},{op:'changed',contains:''},{title:t('Estado atualizado','Status updated')}],
      [{text:t('Confirmar morada\nEmbalar encomenda\nAgendar recolha','Verify address\nPack order\nArrange pickup')},
        {name:t('Formatar tarefas','Format tasks'),design:JSON.stringify(graph)}],
      [{text:t('Qual é o prazo de garantia?','How long is the warranty?')}]
    ][i]
    const nodes=examples[i][2].map((type,n)=>({id:'b'+n,type,name:labels[n],config:{...types[type][3],...options[n]},
      x:282*(i===1&&n===5?3:n),y:i===1&&n>=3?(n===5?88:-88):0}))
    const edges=nodes.slice(1).map((_,n)=>({from:'b'+(i===1&&n===4?2:n),to:'b'+(n+1),port:i===1&&n===2?'yes':i===1&&n===4?'no':'out'}))
    return {name:examples[i][0],graph:{nodes,edges}}
  }
  function subtitle({type,config:c}){
    if(type==='wait')return choices.wait[c.mode]+' · '+(c.mode==='event'&&c.event?c.event:c.seconds+' s')
    if(type==='document')return choices.document[c.format]+' · '+c.name
    if(type==='database')return choices.database[c.op]+' · '+c.table
    if(type==='library')return t('Até '+c.limit+' passagens','Up to '+c.limit+' passages')
    if(type==='repeat')return choices.repeat[c.op]+' · ≤ '+c.limit
    if(type==='subcircuit')return c.name||t('Escolhe um circuito','Choose a circuit')
    if(type==='decision')return choices.decision[c.value]
    if(c.op)return choices[type]?.[c.op]+(c.key&&c.op!=='template'&&c.op!=='literal'?' · '+c.key:'')
    return c.value||c.path||c.title||t('Configurar entrada','Set up input')
  }
  // Compare saved execution settings and labels, never the substituted input, notes or layout.
  const embeddable=({nodes})=>nodes.filter(n=>n.type==='text').length===1&&nodes.some(n=>n.type==='output')
  const snapshot=({nodes,edges})=>({nodes:nodes.map(n=>n.type==='text'?{...n,config:{text:''}}:n),edges})
  function content(graph){
    const {nodes,edges}=snapshot(graph)
    return JSON.stringify([nodes.map(n=>[n.id,n.name,n.type,Object.keys(n.config).sort().map(k=>[k,
      n.type==='subcircuit'&&k==='design'&&n.config.design?content(JSON.parse(n.config.design)):n.config[k]])]),
      edges.map(e=>[e.from,e.port,e.to])])
  }
  function status(c,items){
    const same=items.filter(s=>s.name===c.name)
    if(!same.length)return t('Sem circuito com este nome.','No saved circuit with this name.')
    if(same.length>1)return t('Vários circuitos com este nome. Escolhe qual comparar.','Several circuits share this name. Choose one to compare.')
    if(!embeddable(same[0].graph))return t('A versão guardada já não é compatível.','The saved circuit is no longer compatible.')
    return content(same[0].graph)===content(JSON.parse(c.design))?
      t('Sem diferenças na versão guardada.','Matches the saved circuit.'):
      t('A versão guardada é diferente.','The saved circuit differs.')
  }
  function fields({type,config:c},input,tip,opt,btn,items=[]){
    const choose=(key='op',label=t('Operação','Operation'))=>'<label>'+label+'<select data-field="'+key+'">'+
      Object.entries(choices[type]).map(([v,name])=>opt(v,name,c[key])).join('')+'</select></label>'
    const key=()=>input('key',t('Chave','Key'),64)
    const template=()=>input('template',t('Formato','Template'),2000,'',4)
    switch(type){
      case 'number':return input('value',t('Número decimal','Decimal number'),250,'12.50')+tip(t('Usa ponto ou vírgula e omite as unidades.','Use a decimal point or comma. Omit units.'))
      case 'json':return input('value','JSON',12000,'',10)+tip(t('Usa Extrair para escolher um campo ou Repetir para percorrer um array.','Use Extract to pick a field or Repeat to process an array.'))
      case 'decision':return choose('value',t('Valor','Value'))+tip(t('Para abrir dois caminhos, liga uma Condição com texto igual a true.','Branch with a Condition set to Text equals true.'))
      case 'image':return input('path',t('Imagem na pasta do projeto','Image in the project folder'),1024,t('imagens/foto.jpg','images/photo.jpg'))+
        tip(t('PNG ou JPEG até 8 MiB. Liga a um Agente com visão para interpretar os píxeis. A leitura pede autorização.','PNG or JPEG up to 8 MiB. Connect a vision Agent to analyze pixels. Reading needs permission.'))
      case 'extract':return input('path',t('Campo JSON','JSON field'),250,'items.0.name')+
        tip(t('Separa os níveis com pontos. O primeiro elemento de items é items.0.','Separate levels with dots. The first element of items is items.0.'))
      case 'memory':return choose()+key()+tip(t('Conserva um valor entre execuções neste projeto. Se a chave ainda não existir, a leitura devolve a entrada.','Keeps one value across runs in this project. A missing key falls back to the input.'))
      case 'compare':return choose()+ (c.op==='literal'?input('value',t('Texto de referência','Reference text'),12000,'',6):
        key()+tip(t('A primeira execução cria uma referência. As seguintes mostram a primeira diferença.','The first run sets a baseline. Later runs show the first difference.')))
      case 'wait':return choose('mode',t('Aguardar','Wait for'))+
        (c.mode==='event'?input('event',t('Nome do sinal','Signal name'),80,t('Encomenda pronta','Order ready')):'')+
        input('seconds',c.mode==='timer'?t('Segundos','Seconds'):t('Tempo limite em segundos','Timeout in seconds'),3,'30')+
        tip(t('Entre 1 e 300 segundos. ','Between 1 and 300 seconds. ')+(c.mode==='event'?t('Envia o sinal na janela. Só em execução manual.','Send the signal in the window. Manual runs only.'):
          c.mode==='alert'?t('Um aviso de Automatizações neste projeto retoma o percurso sem revelar o conteúdo.','An Automations alert in this project resumes the path without disclosing its contents.'):t('Parar cancela a espera.','Stop cancels the wait.')))
      case 'repeat':return choose()+input('limit',t('Máximo de itens','Item limit'),3,'10')+(c.op==='template'?template():'')+
        tip(t('Uma linha por item ou um array JSON simples. Entre 1 e 100 itens. O formato aceita {{item}} e {{index}}.','One item per line or a simple JSON array. Use 1 to 100 items. Templates accept {{item}} and {{index}}.'))
      case 'variable':return choose()+(c.op==='template'?template():key())+
        tip(t('Só nesta execução. Define primeiro uma variável e reutiliza-a como {{item}}. {{input}} representa a entrada atual.','This run only. Set a variable first and reuse it as {{item}}. {{input}} is the current input.'))
      case 'database':return choose()+input('table',t('Tabela','Table'),64)+(c.op==='list'?'':key())+
        tip(t('Registos locais deste projeto. As alterações só ficam gravadas no fim de uma execução bem-sucedida.','Local records in this project. Changes are saved only after a successful run.'))
      case 'library':return input('limit',t('Máximo de passagens','Passage limit'),2,'3')+tip(t('A entrada é a pesquisa. Devolve até 10 excertos com referência aos documentos ativos deste projeto.','The input is your search query. Returns up to 10 cited passages from enabled documents in this project.'))
      case 'notify':return input('title',t('Título do aviso','Alert title'),80)+tip(t('Fica na Caixa deste projeto com até 1 000 caracteres. O aviso do sistema é genérico e depende das tuas preferências.','Saved in this project’s Inbox with up to 1,000 characters. System alerts are generic and follow your preferences.'))
      case 'document':return choose('format',t('Formato','Format'))+input('name',t('Nome do ficheiro','File name'),80)+tip(t('O documento fica na Caixa. Escolhe aí onde o guardar. Para Excel, separa colunas com tabulações ou ponto e vírgula.','The document goes to the Inbox. Choose a destination there. For Excel, separate columns with tabs or semicolons.'))
      case 'subcircuit':return (c.design?'<strong>'+esc(c.name)+'</strong><p class="ms-sub-status">'+esc(status(c,items))+'</p>'+
        btn('compareSub','compare',t('Comparar versões','Compare versions'),'','ms-outline')+
        btn('inspectSub','circuit',t('Ver passos','View steps'),'','ms-outline'):'')+
        btn('chooseSub','folder',c.design?t('Trocar circuito','Replace circuit'):t('Escolher circuito','Choose circuit'),'','ms-outline')+
        tip(t('Usa uma cópia fixa de um circuito guardado. A entrada substitui o único bloco Texto. Os acessos são revistos de novo.','Embeds a snapshot of a saved circuit. The input replaces its single Text block. Access is reviewed again.'))
    }
  }
  return {types,sources,examples,sample,subtitle,fields,embeddable,snapshot,content}
})()

function mesaRecords({call,openSheet,ask,btn,sheet,notice,active,types,describe,items,current,graph,before,paint,member}){
  const t=uiText
  const labels={inbox:t('Caixa','Inbox'),data:t('Dados','Data'),back:t('Voltar','Back'),del:t('Apagar','Delete')}
  const row=(action,i,symbol,title,detail)=>'<button class="ms-row" data-m="'+action+'" data-index="'+i+'">'+icon(symbol,18)+
    '<span>'+esc(title)+'<small>'+esc(detail)+'</small></span>'+icon('chev',14)+'</button>'
  let entries=[],records=[],entry,record,choices=[]
  const ready=()=>active()&&sheet.closest('#mesa[open]')
  const date=d=>new Date(d).toLocaleString(uiLocale())
  const back=key=>btn(key,'back',labels.back)
  const del=key=>btn(key,'trash',labels.del)
  const identity=({kind,table,key})=>({kind,table,key})
  const heading=item=>[types[item.kind][0],item.table,item.key].filter(Boolean).join(' · ')
  async function inbox(){
    const data=await call('InboxList')
    if(!ready())return
    entries=data.items
    entry=null
    const hint=t('Documentos e avisos deste projeto. Conserva as 30 entregas mais recentes, até 16 MiB.','Documents and alerts in this project. Keeps up to 30 recent items, within 16 MiB.')
    const list=entries.map((item,i)=>row('openEntry',i,item.format==='alert'?'bell':'doc',
      (item.unread?'● ':'')+item.title,date(item.created)+(item.format==='alert'?'':' · '+item.format.toUpperCase()))).join('')
    openSheet(labels.inbox+' · '+project().name,'<p>'+hint+'</p>'+(list||'<p>'+t('A caixa está vazia. Experimenta o exemplo «Relatório de entregas».','The inbox is empty. Try the Delivery report example.')+'</p>'))
  }
  async function openEntry(el){
    const it=entries[Number(el.dataset.index)]
    if(!it)return
    const response=await call('InboxOpen',{entry:it.id})
    if(!ready())return
    entry={...response,id:it.id}
    openSheet(entry.name,'<div class="ms-small">'+esc(date(it.created))+'</div><pre>'+esc(entry.message)+'</pre>'+
      (entry.bytes?'<p>'+t('O ficheiro completo sai do cofre ao guardares uma cópia.','Saving a copy places the full file outside the vault.')+'</p>':''),
      back('inbox')+del('deleteEntry')+(entry.bytes?btn('saveEntry','download',t('Guardar como…','Save as…'),'','ms-primary'):''))
  }
  async function data(){
    const response=await call('DataList')
    if(!ready())return
    records=response.items
    record=null
    openSheet(labels.data+' · '+project().name,'<p>'+t('Valores partilhados pelos circuitos deste projeto. Até 256 registos e 2 MiB.','Values shared by the circuits in this project. Up to 256 records and 2 MiB.')+'</p>'+
      (records.map((item,i)=>row('openRecord',i,types[item.kind][1],heading(item),date(item.updated)+' · '+item.size+' B')).join('')||
      '<p>'+t('Ainda sem registos.','No saved records yet.')+'</p>'),records.length?btn('clearRecords','trash',t('Apagar todos','Delete all')):'')
  }
  async function openRecord(el){
    const item=records[Number(el.dataset.index)]
    if(!item)return
    const r=await call('DataList',identity(item))
    if(!ready())return
    record=item
    openSheet(heading(item),'<pre>'+esc(r.value)+'</pre>',back('data')+del('deleteRecord'))
  }
  async function remove(op,args,after){
    const review=await call(op,args)
    if(!ready())return
    ask(t('Confirmar remoção','Confirm deletion'),'<pre>'+esc(review.detail)+'</pre>',labels.del,async()=>{
      await call(op,{...args,token:review.token})
      await after()
    },true)
  }
  let proposal
  function chooseSub(list=items(),message=''){
    const replacing=!!current()?.config.design
    choices=list.filter(s=>mesaData.embeddable(s.graph))
    openSheet(t('Escolher circuito','Choose circuit'),
      '<p>'+esc(message||(replacing?
        t('Seleciona uma versão guardada neste projeto para comparar com a cópia.','Select a circuit saved in this project to compare it with the copy.'):
        t('Cada opção tem uma entrada Texto e pelo menos um Resultado. Inclui uma cópia dos blocos e das suas configurações.','Each option has one Text input and at least one Result. Embeds a copy of the blocks and their settings.')) )+'</p>'+
      (choices.map((s,i)=>row(replacing?'reviewSub':'bindSub',i,'circuit',s.name,
        (choices.some(other=>other!==s&&other.name===s.name)?'#'+s.id.slice(-6)+' · ':'')+s.graph.nodes.map(n=>n.name).join(' · '))).join('')||
        '<p>'+t('Guarda um circuito com um bloco Texto neste projeto para o reutilizares.','Save a circuit with one Text block in this project to reuse it.')+'</p>'))
  }
  function copySettings(it){
    const design=JSON.stringify(mesaData.snapshot(it.graph))
    if(Array.from(design).length>256000)throw Error(t('O desenho excede 256 000 caracteres.','The design exceeds 256,000 characters.'))
    return {name:it.name,design}
  }
  function candidateGraph(n,config){
    const parent=graph()
    return {...parent,nodes:parent.nodes.map(b=>b===n?{...b,config}:b)}
  }
  async function applyCopy(candidate){
    const {n,config,id,revision}=candidate
    const panel=sheet.firstElementChild
    const valid=()=>ready()&&sheet.open&&sheet.firstElementChild===panel&&current()===n&&
      (!n.config.design||proposal===candidate)
    if(!valid())return false
    // Saved drafts may still have missing wires. Check the entire candidate,
    // including the parent's size and depth limits, before changing undo history.
    await call('TemplateFit',{graph:candidateGraph(n,config)})
    if(!valid())return false
    const list=await savedDesigns()
    if(!valid())return false
    if(!list.some(s=>s.id===id&&s.revision===revision))
      throw Error(t('O circuito mudou entretanto. Compara as versões de novo.','The circuit has changed. Compare versions again.'))
    before()
    n.config=config
    sheet.close()
    paint()
    return true
  }
  function bindSub(el){
    const n=current(), it=choices[Number(el.dataset.index)]
    if(n?.type==='subcircuit'&&!n.config.design&&it)
      return applyCopy({n,config:copySettings(it),id:it.id,revision:it.revision})
  }
  async function savedDesigns(){
    const list=(await call('List')).items
    if(ready()){
      // Refresh status badges and the picker without replacing the open draft.
      const cache=items()
      cache.length=0
      for(const saved of list)cache.push(saved)
    }
    return list
  }
  async function compareSub(id){
    const n=current()
    if(n?.type!=='subcircuit'||!n.config.design)return
    const list=await savedDesigns()
    if(!ready()||current()!==n)return
    const matches=list.filter(s=>id?s.id===id:s.name===n.config.name)
    if(matches.length!==1||!mesaData.embeddable(matches[0].graph)){
      const message=matches.length>1?t('Há vários circuitos com este nome. Escolhe o que queres comparar.','Several circuits share this name. Choose one to compare.'):
        t('Não há uma versão compatível com este nome. Escolhe outro circuito para comparar.','No compatible version was found. Choose another circuit to compare.')
      return chooseSub(list,message)
    }
    const it=matches[0]
    const config=copySettings(it)
    const changes=subChanges(n.config,config,types,member)
    proposal=null
    if(changes){
      // Check the complete parent, including nested size/depth limits. No new settings
      // reach the editor until the user applies this exact, reviewed revision.
      const check=await call('Check',{graph:candidateGraph(n,config)})
      if(!ready()||current()!==n)return
      const problems=check.issues.filter(i=>i.node===n.id)
      proposal={n,config,id:it.id,revision:it.revision}
      openSheet(t('Comparar versões','Compare versions'),
        '<div class="ms-sub-diff"><strong>'+esc(it.name)+'</strong><p>'+
        t('A cópia permanece igual até aplicares as alterações. A entrada continua a vir do circuito principal.','Your copy stays unchanged until you apply the update. The parent still supplies the input.')+'</p>'+
        changes+(problems.length?'<div class="ms-error">'+esc(problems.map(i=>i.message).join('\n'))+'</div>':'')+
        '<small>'+t('Revê os acessos antes de executar. Guardar a alteração pode pausar o horário.','Review access before running. Saving a change may pause the schedule.')+'</small></div>',
        btn('dismiss','',t('Manter cópia','Keep copy'))+btn('updateSub','check',t('Atualizar cópia','Update copy'),'','ms-primary'))
    }else{
      openSheet(it.name,'<p>'+t('Os blocos, as configurações e as ligações coincidem. A comparação ignora o texto substituído, posições, grupos e notas.',
        'Blocks, settings and connections match. This comparison ignores the replaced input, positions, groups and notes.')+'</p>',
        btn('dismiss','check',t('Concluir','Done')))
    }
  }
  async function updateSub(){
    const saved=proposal
    if(!saved||current()!==saved.n)return
    if(!await applyCopy(saved))return
    notice(t('Cópia atualizada. Podes desfazer antes de guardar.','Copy updated. You can undo this before saving.'))
  }
  function inspectSub(){
    const n=current()
    if(n?.type!=='subcircuit'||!n.config.design)return
    const graph=JSON.parse(n.config.design)
    const source=graph.nodes.find(b=>b.type==='text')
    openSheet(n.config.name,graph.nodes.map(b=>{
      const type=types[b.type], bound=b===source
      b={...b,name:b.name||type[0],config:{...type[3],...b.config}}
      const detail=bound?t('Entrada substituída em cada execução.','Input replaced on each run.'):describe(b).subtitle
      return '<div class="ms-small">'+esc(type[0]+' · '+b.name)+'</div><pre>'+esc(detail||'')+'</pre>'
    }).join(''),btn('chooseSub','folder',t('Trocar circuito','Replace circuit')))
  }
  sheet.addEventListener('close',()=>{if(!sheet.open){entry=null;record=null;choices=[];proposal=null}})
  return {sync:{chooseSub:()=>chooseSub(),inspectSub},async:{
    bindSub,
    compareSub:()=>compareSub(),reviewSub:el=>compareSub(choices[Number(el.dataset.index)]?.id),updateSub,
    inbox,openEntry,data,openRecord,openInbox:inbox,
    deleteEntry:()=>remove('InboxDelete',{entry:entry.id},inbox),
    deleteRecord:()=>remove('DataClear',identity(record),data),
    clearRecords:()=>remove('DataClear',{},data),
    async saveEntry(){
      if(!entry?.bytes)return
      const result=await rpc('saveDocumentAs',{name:entry.name,bytes:entry.bytes})
      if(!ready()||!result?.saved)return
      sheet.close()
      notice(t('Cópia guardada.','Copy saved.'))
    }
  }}
}

// Compare ordered nodes and wires. Order matters for Merge and for shared project state.
function subChanges(original,updated,types,member){
  const t=uiText
  const label={
    op:t('Operação','Operation'),role:t('Instrução','Instruction'),path:t('Caminho','Path'),
    member:t('Perfil','Profile'),model:t('Modelo','Model'),name:t('Nome','Name'),expr:t('Expressão','Expression'),
    contains:t('Comparação','Comparison'),value:t('Valor','Value'),question:t('Pergunta','Question'),
    title:t('Título','Title'),table:t('Tabela','Table'),key:t('Chave','Key'),seconds:t('Segundos','Seconds'),
    mode:t('Modo','Mode'),limit:t('Limite','Limit'),format:t('Formato','Format'),
    template:t('Modelo de texto','Template'),event:t('Sinal','Signal'),url:'URL'
  }
  const linkName={out:'',yes:t(' · Sim',' · Yes'),no:t(' · Não',' · No')}
  let html=''
  function difference(title,from,to){
    if(from===to)return
    const cell=(kind,name,value)=>value===undefined?'':'<div class="ms-sub-'+kind+'"><small>'+name+'</small><pre>'+
      esc(value===''?t('(vazio)','(empty)'):String(value))+'</pre></div>'
    html+='<div class="ms-sub-change"><strong>'+esc(title)+'</strong><div>'+
      cell('old',t('Na cópia','Current copy'),from)+cell('new',t('Guardado','Saved'),to)+'</div></div>'
  }
  function visit(before,after,scope=''){
    const a=before?mesaData.snapshot(JSON.parse(before)):{nodes:[],edges:[]}
    const b=after?mesaData.snapshot(JSON.parse(after)):{nodes:[],edges:[]}
    const nodes=g=>new Map(g.nodes.map(n=>[n.id,n]))
    const left=nodes(a),right=nodes(b)
    const describe=n=>n?types[n.type][0]+' · '+n.name:undefined
    const order=g=>g.nodes.map(n=>n.name).join(' → ')
    const names=(g,index)=>g.edges.map(e=>index.get(e.from).name+linkName[e.port]+' → '+index.get(e.to).name)
    const wireKey=g=>JSON.stringify(g.edges.map(e=>[e.from,e.port,e.to]))
    for(const id of new Set([...left.keys(),...right.keys()])){
      const old=left.get(id),next=right.get(id)
      const name=scope+(next||old).name
      difference(scope+t('Bloco','Block'),describe(old),describe(next))
      const x=old?.config||{},y=next?.config||{}
      for(const field of new Set([...Object.keys(x),...Object.keys(y)])){
        if(field==='design'){
          if(x.design!==y.design)visit(x.design,y.design,name+' › ')
        }else if(field==='member'){
          const profile=id=>id===undefined?undefined:id==='unbound'?t('Sem ligação','Unlinked'):
            (member?.(id)?.name||t('Indisponível','Unavailable'))+' · #'+id.slice(-6)
          const before=profile(x.member),after=profile(y.member)
          difference(name+' · '+label.member,before===after?x.member:before,before===after?y.member:after)
        }else if(field!=='text')difference(name+' · '+(label[field]||field),x[field],y[field])
      }
    }
    const common=arr=>arr.filter(n=>left.has(n.id)&&right.has(n.id))
    const sharedA=common(a.nodes),sharedB=common(b.nodes)
    if(sharedA.some((n,i)=>n.id!==sharedB[i].id)){
      const orderOf=g=>order(a)===order(b)?g.nodes.map(n=>n.name+' · '+n.id).join('\n'):order(g)
      difference(scope+t('Ordem dos blocos','Block order'),orderOf(a),orderOf(b))
    }
    if(wireKey(a)!==wireKey(b)){
      const was=names(a,left).join('\n'),now=names(b,right).join('\n')
      const details=g=>g.edges.map(e=>e.from+linkName[e.port]+' → '+e.to).join('\n')
      difference(scope+t('Ligações','Connections'),was===now?details(a):was,was===now?details(b):now)
    }
  }
  difference(t('Circuito','Circuit'),original.name,updated.name)
  visit(original.design,updated.design)
  return html
}
