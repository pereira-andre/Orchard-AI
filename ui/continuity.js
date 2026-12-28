'use strict'

// A administração só está acessível na janela local. Nenhuma credencial é guardada pela interface.
const continuityPanel=(()=>{
  let revision=0, timer, data, section, selected, review, locked=false
  const sections=[['copies','Cópias'],['updates','Atualizações'],['space','Espaço'],['health','Diagnóstico']]
  const button=(key,title,kind='secondary',extra='')=>`<button data-care="${key}" class="${kind}" ${extra}>${title}</button>`
  const row=(title,desc,tail='')=>`<div class="careLine"><div><strong>${title}</strong><small>${desc}</small></div>${tail}</div>`
  const active=()=>state&&modal.open&&modal.dataset.kind==='continuity'
  const size=n=>!Number.isFinite(n)?'—':n>=1073741824?
    (n/1073741824).toLocaleString('pt-PT',{maximumFractionDigits:2})+' GiB':vaultSize(n)
  const when=ms=>new Date(ms).toLocaleString('pt-PT',{dateStyle:'medium',timeStyle:'short'})
  const pass=(label='Palavra-passe da cópia',again=false)=>`<label for="carePass">${label}</label>
    <input id="carePass" type="password" maxlength="1024" spellcheck="false" autocomplete="off">
    ${again?'<label for="careRepeat">Repetir palavra-passe</label><input id="careRepeat" type="password" maxlength="1024" autocomplete="off">':''}`
  const actions=(key,title,kind='primary')=>`<div class="bar">${button('back','Voltar')}${button(key,title,kind)}</div>`
  const sensitive=()=>!data.encrypted?pass('Palavra-passe para proteger a cópia · mínimo de 12 caracteres',true):''
  const result=()=>data.running?'<div class="careStatus" role="status"><i class="spinner"></i>A trabalhar em segundo plano…</div>':
    data.result?.error?`<div class="careStatus red" role="alert">${esc(data.result.error)}</div>`:
    data.result?.done?`<div class="careStatus">${esc(data.result.done)}</div>`:''
  const downloads=()=>!data.release?'':`<section class="careBox">
    <strong>Orchard AI ${esc(data.release.version)}</strong>
    <small>${esc(data.release.name)} · ${size(data.release.size)}</small>
    <code>SHA-256 · ${esc(data.release.sha)}</code>
    ${data.release.ready?button('install','Rever instalação','primary'):button('download','Transferir e verificar','primary',data.running?'disabled':'')}
    </section>`
  function screen(body,message=''){
    ++revision
    clearTimeout(timer)
    const tabs=sections.map(([key,title])=>button(key,title,'',`aria-pressed="${section===key}"`)).join('')
    dialog('Manutenção',`<div class="care"><div class="careNav">${tabs}</div>
      ${message?`<div class="careStatus" role="status">${esc(message)}</div>`:''}${body}</div>`,'continuity',true)
  }
  function copies(){
    const choices=[[0,'Desligadas'],[1,'De hora a hora'],[6,'A cada 6 horas'],[24,'Diariamente'],[168,'Semanalmente']]
    const freq=choices.find(([h])=>h===data.hours)[1]
    const warning=data.encrypted?'Usa a palavra-passe do cofre em vigor na data de cada cópia.':
      'Escolhe uma palavra-passe para cada cópia ou ativa o cofre para agendar entre sessões.'
    return `<section class="careBox">
      <strong>Cópias encriptadas do histórico</strong>
      <small>Inclui conversas, anexos guardados, imagens, biblioteca e automatizações. Os modelos e ficheiros das pastas associadas ficam de fora. ${warning}</small>
      <div class="careActions">${button('manual','Criar cópia','primary',data.available?'':'disabled')}
        ${button('folder','Abrir pasta de cópias')}${button('copies','Atualizar lista')}</div>
    </section>
    ${row('Cópias automáticas',freq+(data.hours&&!data.encrypted?' · apenas nesta sessão':''),button('schedule','Configurar'))}
    ${data.problem?`<small class="red">${esc(data.problem)}</small>`:''}
    <details><summary>Migrar para outro computador</summary>
      <p>Cria uma cópia e transporta o ficheiro .orchardbak em privado. No outro computador abre esta página, coloca o ficheiro na pasta de cópias e usa Atualizar lista. Escolhe Rever. Só uses cópias tuas de confiança.</p>
    </details>
    <div class="careCaption">${data.count?'Cópias neste computador · '+data.count:'Ainda sem cópias neste computador'}</div>
    ${data.copies.map((r,i)=>row(esc(when(r.date))+' · '+size(r.size),esc(r.name),
      `<div class="careActions">${button('preview','Rever','secondary','data-idx="'+i+'"')}${button('remove','Apagar','secondary red','data-idx="'+i+'"')}</div>`)).join('')}
    ${data.count>data.copies.length?'<small>A mostrar as 150 mais recentes. Abre a pasta para ver todas.</small>':''}`
  }
  function updates(){
    return `<strong>Orchard AI ${esc(data.version)}</strong>
      <p>O Orchard consulta a última versão estável do repositório privado pereira-andre/Orchard-AI no GitHub. O GitHub recebe o pedido e o teu IP. Tens de autorizar a transferência e a instalação em separado.</p>
      ${result()}
      ${downloads()}
      ${!data.release?.ready?`<details ${data.cli?'':'open'}><summary>${data.cli?'Usar outro acesso desta vez':'Acesso de leitura ao GitHub'}</summary>
       <small>Usa um token limitado à leitura do conteúdo deste repositório. Só vale para esta operação no Orchard. A transferência pede-o de novo.</small>
       ${pass('Token de leitura')}</details>`:''}
      <small>${data.cli?'Se deixares o campo vazio, será usada a sessão existente da GitHub CLI.':'Sem GitHub CLI, introduz o token antes de pesquisar ou transferir.'}</small>
      <div class="careActions">${button('check','Procurar atualizações','primary',data.running?'disabled':'')}</div>
      ${row('Pesquisa diária','Utiliza a GitHub CLI enquanto o Orchard estiver em execução e desbloqueado. Consulta aqui o resultado.',
          button('toggleUpdate',data.scheduled?'Desativar':'Ativar','secondary',!data.scheduled&&!data.cli?'disabled':''))}`
  }
  function space(){
    const u=data.usage
    return `<strong>${size(u.free)} livres no disco</strong>
      <small>Os tamanhos do conteúdo são estimativas. Uma parte da base é usada por índices e definições.</small>
      ${row('Histórico completo',size(u.database)+' · '+size(u.reusable)+' reutilizáveis',button('compact','Compactar'))}
      ${row('Imagens e miniaturas',size(u.pictures)+' no histórico',button('art','Abrir galeria'))}
      ${row('Documentos e anexos',size(u.documents)+' de texto guardado',button('books','Abrir biblioteca'))}
      ${row('Mensagens',size(u.messages)+' de texto')}
      ${row('Cópias encriptadas',size(u.copies),button('copies','Gerir'))}
      ${row('Modelos locais',size(u.models),button('models','Ver modelos'))}
      ${row('Temporários de atualização',size(u.temporary)+' com mais de um dia',button('prune','Limpar','secondary',u.temporary?'':'disabled'))}`
  }
  function health(){
    return `<strong>Verificação local</strong><small>Os componentes opcionais só são necessários para as respetivas funções.</small>
      ${data.checks.map(([name,ok,help])=>row(esc(name),ok?'Disponível':esc(help),
          `<span class="careBadge ${ok?'':'careMissing'}">${ok?'OK':'Verificar'}</span>`)).join('')}
      ${result()}
      <div class="careActions">${button('health','Voltar a verificar')}
        ${button('repair','Reparar índices')}
        ${state.platform==='desktop'?button('setup','Modelos e componentes','primary'):
          data.dependencies?.length?button('dependencies','Rever dependências','primary'):''}
      </div>`
  }
  async function refresh(next=section,message=''){
    if(!active())return
    const n=++revision
    data=await rpc('continuityInfo')
    if(n!==revision||!active())return
    section=next
    selected=review=null
    screen(({copies,updates,space,health})[section](),message)
    if(data.running&&['health','updates'].includes(section)){
      const current=revision
      timer=setTimeout(()=>{if(current===revision&&active())perform(()=>refresh())},1200)
    }
  }
  async function open(){
    section='copies'
    screen('<p>Verificação local em curso…</p>')
    await refresh()
  }
  function password(){
    const field=$('#carePass'), twice=$('#careRepeat')
    const value=field?.value
    if(field)field.value=''
    if(twice){
      const other=twice.value
      twice.value=''
      if(value!==other)throw Error('As palavras-passe não coincidem.')
    }
    return value
  }
  async function run(key,entry){
    if(sections.some(([id])=>id===key))return refresh(key)
    const op=(name,options)=>rpc('continuity'+name,{confirmed:true,...options})
    const ask=(title,description,ok,label,style)=>screen(`<strong>${title}</strong><p>${description}</p>${actions(ok,label,style)}`)
    const later=(name,message,options={})=>op(name,options).then(()=>refresh(section,message))
    const item=data?.copies?.[Number(entry)]
    switch(key){
      case 'back':return refresh()
      case 'folder':return rpc('continuityFolder')
      case 'manual':return screen(`<strong>Guardar uma cópia encriptada</strong>
        <p>${data.encrypted?'O ficheiro usa a palavra-passe atual do cofre.':'Guarda a palavra-passe em segurança. Sem ela não poderás abrir a cópia.'} A pasta de destino fica neste computador.</p>
        ${sensitive()}${actions('backup','Criar cópia')}`)
      case 'backup':{
        const r=await op('Backup',{password:password()})
        return refresh('copies','Cópia guardada · '+r.name)
      }
      case 'schedule':{
        const choices=[[0,'Desligadas'],[1,'De hora a hora'],[6,'A cada 6 horas'],[24,'Diariamente'],[168,'Semanalmente']]
        screen(`<strong>Cópias automáticas</strong>
          <p>Ao ativar, cria uma cópia e conserva as sete automáticas mais recentes. Funciona com o Orchard aberto e desbloqueado. As cópias manuais mantêm-se.</p>
          <label for="careHours">Frequência</label><select id="careHours">${choices.map(([h,label])=>`<option value="${h}" ${h===data.hours?'selected':''}>${label}</option>`).join('')}</select>
          ${data.encrypted?'<p>Usa a palavra-passe do cofre em vigor na data da cópia. Mudar a palavra-passe não altera as cópias anteriores.</p>':
            `<div id="careKey"><p>Válido só nesta sessão. A chave temporária é descartada ao sair. Com o cofre ativo podes manter o agendamento.</p>${sensitive()}</div>`}
          ${actions('saveSchedule','Guardar')}`)
        const hours=$('#careHours')
        if($('#careKey')){
          hours.onchange=()=>{$('#careKey').hidden=!Number(hours.value)}
          hours.onchange()
        }
        return
      }
      case 'saveSchedule':{
        const hours=Number($('#careHours').value)
        return later('Schedule',hours?'Agendamento guardado. A primeira cópia será feita em breve.':'Agendamento desligado.',
          {hours,password:hours?password():undefined})
      }
      case 'remove':
        selected=item
        return ask('Apagar definitivamente?',esc(item.name)+' · '+size(item.size)+'. As outras cópias mantêm-se. Esta operação não pode ser desfeita.',
          'delete','Apagar','danger')
      case 'delete':return later('Remove','Cópia apagada.',selected)
      case 'preview':
        selected=item
        return screen(`<strong>Verificar cópia local</strong><p>${esc(item.name)} · ${size(item.size)}. Usa apenas uma cópia tua e de confiança. Aqui ainda não alteras o histórico.</p>${pass()}${actions('inspect','Desbloquear e verificar')}`)
      case 'inspect':{
        review=await op('Preview',{name:selected.name,password:password()})
        if(!active())return
        const c=review.counts
        return screen(`<strong>Substituir o histórico deste computador?</strong>
          <p>${esc(review.name)} · ${c.projects} projetos · ${c.chats} conversas · ${c.routines} automatizações</p>
          <p>O Orchard guarda primeiro uma cópia encriptada do histórico atual. Desassocia pastas, deixa as automatizações em pausa e exclui regras do projeto, autorizações, ações de desfazer e rascunhos. Revê os projetos antes de os voltar a ligar.</p>
          <p>${data.encrypted?'O histórico restaurado e a cópia de recuperação usam a palavra-passe atual do cofre neste computador.':
            'Ativa também o cofre. O histórico e a cópia de recuperação ficarão protegidos pela palavra-passe da cópia importada.'} O Orchard fica bloqueado até voltares a abrir o cofre.</p>
          ${pass('Confirma com a palavra-passe da cópia importada')}${actions('restore','Substituir e bloquear','danger')}`)
      }
      case 'restore':{
        if(busy||sending||creating||mic||pending.size)throw Error('Aguarda o fim das tarefas antes de continuar.')
        const result=await op('Restore',{token:review.token,password:password()})
        if(result.vault?.locked)showLock(result.vault)
        return
      }
      case 'toggleUpdate':return ask(data.scheduled?'Desligar pesquisa diária?':'Ativar pesquisa diária?',
        'A consulta usa a sessão da GitHub CLI para verificar a versão estável do repositório privado pereira-andre/Orchard-AI. As transferências exigem confirmação separada.','saveUpdates',data.scheduled?'Desativar':'Autorizar pesquisa diária')
      case 'saveUpdates':return later('Updates','Preferência guardada.',{enable:!data.scheduled})
      case 'check':return later('Check','',{credential:password()||''})
      case 'download':return later('Download','',{credential:password()||'',token:data.release.token})
      case 'install':return ask('Instalar o Orchard AI '+esc(data.release.version)+'?',
        'A versão vem do GitHub e a soma SHA-256 corresponde ao pacote publicado. Guarda os teus rascunhos e uma cópia do histórico. '+
        (state.platform==='desktop'?'A nova versão fica numa pasta separada. Fecha a atual antes de abrir a nova.':
         'A aplicação atual fica disponível para recuperação. Fecha e reabre o Orchard após a instalação.'),
        'confirmInstall','Instalar agora')
      case 'confirmInstall':{
        const result=await op('Install',{token:data.release.token})
        return refresh('updates',result.message)
      }
      case 'compact':return ask('Compactar o histórico?','Recupera espaço de páginas já libertadas na base local. As mensagens, documentos e imagens mantêm-se.','confirmCompact','Compactar')
      case 'confirmCompact':return later('Compact','Histórico compactado.')
      case 'prune':return ask('Limpar transferências antigas?','Apaga apenas os pacotes temporários de atualização com mais de um dia.','confirmPrune','Limpar')
      case 'confirmPrune':return later('Prune','Temporários eliminados.')
      case 'repair':return ask('Reparar índices?', 'Reconstrói os índices locais e liberta o modelo em memória. Os ficheiros e as mensagens mantêm-se.','confirmRepair','Reparar')
      case 'confirmRepair':return later('Repair','Índices reconstruídos.')
      case 'dependencies':return ask('Reparar componentes em falta?',esc(data.dependencies.join(' · '))+'. Requer acesso à Internet. Só serão executados os comandos apresentados no ambiente local do Orchard.','confirmDeps','Autorizar reparação')
      case 'confirmDeps':return later('Dependencies','',{commands:data.dependencies})
      case 'setup':modal.close();return pcSetup.open()
      case 'models':modal.close();return modelTests.open()
      case 'art':modal.close();return action('gallery')
      case 'books':modal.close();return action('bookshelf')
    }
  }
  document.addEventListener('click',async e=>{
    const button=e.target.closest('button[data-care]')
    if(!button||!active()||button.disabled||locked||(!e.isTrusted&&!window.webkit.messageHandlers.test))return
    locked=true
    const controls=$$('#modal button:not(:disabled)')
    for(const el of controls)el.disabled=true
    try{await run(button.dataset.care,button.dataset.idx)}
    catch(err){if(active())failure(err)}
    finally{
      locked=false
      for(const el of controls)if(el.isConnected)el.disabled=false
    }
  })
  document.addEventListener('cancel',e=>{if(locked&&active())e.preventDefault()},true)
  document.addEventListener('close',e=>{
    if(e.target.id!=='modal'||e.target.dataset.kind!=='continuity'||e.target.open)return
    clearTimeout(timer)
    ++revision
    data=selected=review=null
    e.target.querySelectorAll('input[type=password]').forEach(x=>x.value='')
  },true)
  return open
})()
