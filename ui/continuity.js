'use strict'

// A administração só está acessível na janela local. Nenhuma credencial é guardada pela interface.
const continuityPanel=(()=>{
  let revision=0, timer, data, section, selected, review, locked=false
  const sections=[['copies',uiText('Cópias','Backups')],['updates',uiText('Atualizações','Updates')],['space',uiText('Espaço','Storage')],['health',uiText('Diagnóstico','Diagnostics')]]
  const button=(key,title,kind='secondary',extra='')=>`<button data-care="${key}" class="${kind}" ${extra}>${title}</button>`
  const row=(title,desc,tail='')=>`<div class="careLine"><div><strong>${title}</strong><small>${desc}</small></div>${tail}</div>`
  const active=()=>state&&modal.open&&modal.dataset.kind==='continuity'
  const size=n=>!Number.isFinite(n)?'—':n>=1073741824?
    (n/1073741824).toLocaleString(uiLocale(),{maximumFractionDigits:2})+' GiB':vaultSize(n)
  const when=ms=>new Date(ms).toLocaleString(uiLocale(),{dateStyle:'medium',timeStyle:'short'})
  const pass=(label=uiText('Palavra-passe da cópia','Backup password'),again=false)=>`<label for="carePass">${label}</label>
    <input id="carePass" type="password" maxlength="1024" spellcheck="false" autocomplete="off">
    ${again?`<label for="careRepeat">${uiText('Repetir palavra-passe','Repeat password')}</label><input id="careRepeat" type="password" maxlength="1024" autocomplete="off">`:''}`
  const actions=(key,title,kind='primary')=>`<div class="bar">${button('back',uiText('Voltar','Back'))}${button(key,title,kind)}</div>`
  const sensitive=()=>!data.encrypted?pass(uiText('Palavra-passe para proteger a cópia · mínimo de 12 caracteres','Password to protect the backup · at least 12 characters'),true):''
  const result=()=>data.running?`<div class="careStatus" role="status"><i class="spinner"></i>${uiText('A trabalhar em segundo plano…','Working in the background…')}</div>`:
    data.result?.error?`<div class="careStatus red" role="alert">${esc(data.result.error)}</div>`:
    data.result?.done?`<div class="careStatus">${esc(data.result.done)}</div>`:''
  const downloads=()=>!data.release?'':`<section class="careBox">
    <strong>Orchard AI ${esc(data.release.version)}</strong>
    <small>${esc(data.release.name)} · ${size(data.release.size)}</small>
    <code>SHA-256 · ${esc(data.release.sha)}</code>
    ${data.release.ready?button('install',uiText('Rever instalação','Review installation'),'primary'):button('download',uiText('Transferir e verificar','Download and verify'),'primary',data.running?'disabled':'')}
    </section>`
  function screen(body,message=''){
    ++revision
    clearTimeout(timer)
    const tabs=sections.map(([key,title])=>button(key,title,'',`aria-pressed="${section===key}"`)).join('')
    dialog(uiText('Manutenção','Maintenance'),`<div class="care"><div class="careNav">${tabs}</div>
      ${message?`<div class="careStatus" role="status">${esc(message)}</div>`:''}${body}</div>`,'continuity',true)
  }
  function copies(){
    const choices=[[0,uiText('Desligadas','Off')],[1,uiText('De hora a hora','Hourly')],[6,uiText('A cada 6 horas','Every 6 hours')],[24,uiText('Diariamente','Daily')],[168,uiText('Semanalmente','Weekly')]]
    const freq=choices.find(([h])=>h===data.hours)[1]
    const warning=data.encrypted?uiText('Usa a palavra-passe do cofre em vigor na data de cada cópia.','Each backup uses the vault password in effect when it was created.'):
      uiText('Escolhe uma palavra-passe para cada cópia ou ativa o cofre para agendar entre sessões.','Choose a password for each backup or enable the vault to schedule backups across sessions.')
    return `<section class="careBox">
      <strong>${uiText('Cópias encriptadas do histórico','Encrypted history backups')}</strong>
      <small>${uiText('Inclui conversas, anexos guardados, imagens, biblioteca e automatizações. Os modelos e ficheiros das pastas associadas ficam de fora.','Includes chats, saved attachments, images, library and automations. Models and files in linked folders are excluded.')} ${warning}</small>
      <div class="careActions">${button('manual',uiText('Criar cópia','Create backup'),'primary',data.available?'':'disabled')}
        ${button('folder',uiText('Abrir pasta de cópias','Open backup folder'))}${button('copies',uiText('Atualizar lista','Refresh list'))}</div>
    </section>
    ${row(uiText('Cópias automáticas','Automatic backups'),freq+(data.hours&&!data.encrypted?uiText(' · apenas nesta sessão',' · this session only'):''),button('schedule',uiText('Configurar','Set up')))}
    ${data.problem?`<small class="red">${esc(data.problem)}</small>`:''}
    <details><summary>${uiText('Migrar para outro computador','Move to another computer')}</summary>
      <p>${uiText('Cria uma cópia e transporta o ficheiro .orchardbak em privado. No outro computador abre esta página, coloca o ficheiro na pasta de cópias e usa Atualizar lista. Escolhe Rever. Só uses cópias tuas de confiança.','Create a backup and transfer the .orchardbak file privately. On the other computer, open this page, put the file in the backup folder and select Refresh list, then Review. Only use your own trusted backups.')}</p>
    </details>
    <div class="careCaption">${data.count?uiText('Cópias neste computador · ','Backups on this computer · ')+data.count:uiText('Ainda sem cópias neste computador','No backups on this computer yet')}</div>
    ${data.copies.map((r,i)=>row(esc(when(r.date))+' · '+size(r.size),esc(r.name),
      `<div class="careActions">${button('preview',uiText('Rever','Review'),'secondary','data-idx="'+i+'"')}${button('remove',uiText('Apagar','Delete'),'secondary red','data-idx="'+i+'"')}</div>`)).join('')}
    ${data.count>data.copies.length?`<small>${uiText('A mostrar as 150 mais recentes. Abre a pasta para ver todas.','Showing the 150 most recent. Open the folder to see all.')}</small>`:''}`
  }
  function updates(){
    return `<strong>Orchard AI ${esc(data.version)}</strong>
      <p>${uiText('O Orchard consulta a última versão estável do repositório pereira-andre/Orchard-AI no GitHub. O GitHub recebe o pedido e o teu IP. Tens de autorizar a transferência e a instalação em separado.','Orchard checks GitHub for the latest stable release of pereira-andre/Orchard-AI. GitHub receives the request and your IP address. Downloads and installations require separate approval.')}</p>
      ${result()}
      ${downloads()}
      ${!data.release?.ready?`<details ${data.cli?'':'open'}><summary>${data.cli?uiText('Usar outro acesso desta vez','Use different credentials this time'):uiText('Acesso de leitura ao GitHub','Read access to GitHub')}</summary>
       <small>${uiText('Usa um token limitado à leitura do conteúdo deste repositório. Só vale para esta operação no Orchard. A transferência pede-o de novo.','Use a token limited to reading this repository’s contents. Orchard uses it only for this operation. Downloading requires the token again.')}</small>
       ${pass(uiText('Token de leitura','Read token'))}</details>`:''}
      <small>${data.cli?uiText('Se deixares o campo vazio, será usada a sessão existente da GitHub CLI.','Leave this field empty to use your current GitHub CLI session.'):uiText('Sem GitHub CLI, introduz o token antes de pesquisar ou transferir.','Without GitHub CLI, enter a token before checking for updates or downloading.')}</small>
      <div class="careActions">${button('check',uiText('Procurar atualizações','Check for updates'),'primary',data.running?'disabled':'')}</div>
      ${row(uiText('Pesquisa diária','Daily check'),uiText('Utiliza a GitHub CLI enquanto o Orchard estiver em execução e desbloqueado. Consulta aqui o resultado.','Uses GitHub CLI while Orchard is running and unlocked. Check here for the result.'),
          button('toggleUpdate',data.scheduled?uiText('Desativar','Disable'):uiText('Ativar','Enable'),'secondary',!data.scheduled&&!data.cli?'disabled':''))}`
  }
  function space(){
    const u=data.usage
    return `<strong>${size(u.free)} ${uiText('livres no disco','free disk space')}</strong>
      <small>${uiText('Os tamanhos do conteúdo são estimativas. Uma parte da base é usada por índices e definições.','Content sizes are estimates. Indexes and settings use part of the database.')}</small>
      ${row(uiText('Histórico completo','Full history'),size(u.database)+' · '+size(u.reusable)+uiText(' reutilizáveis',' reusable'),button('compact',uiText('Compactar','Compact')))}
      ${row(uiText('Imagens e miniaturas','Images and thumbnails'),size(u.pictures)+uiText(' no histórico',' in history'),button('art',uiText('Abrir galeria','Open gallery')))}
      ${row(uiText('Documentos e anexos','Documents and attachments'),size(u.documents)+uiText(' de texto guardado',' of saved text'),button('books',uiText('Abrir biblioteca','Open library')))}
      ${row(uiText('Mensagens','Messages'),size(u.messages)+uiText(' de texto',' of text'))}
      ${row(uiText('Cópias encriptadas','Encrypted backups'),size(u.copies),button('copies',uiText('Gerir','Manage')))}
      ${row(uiText('Modelos locais','Local models'),size(u.models),button('models',uiText('Ver modelos','View models')))}
      ${row(uiText('Temporários de atualização','Temporary update files'),size(u.temporary)+uiText(' com mais de um dia',' older than one day'),button('prune',uiText('Limpar','Clean up'),'secondary',u.temporary?'':'disabled'))}`
  }
  function health(){
    return `<strong>${uiText('Verificação local','Local check')}</strong><small>${uiText('Os componentes opcionais só são necessários para as respetivas funções.','Optional components are only needed for their respective features.')}</small>
      ${data.checks.map(([name,ok,help])=>row(esc(name),ok?uiText('Disponível','Available'):esc(help),
          `<span class="careBadge ${ok?'':'careMissing'}">${ok?'OK':uiText('Verificar','Check')}</span>`)).join('')}
      ${result()}
      <div class="careActions">${button('health',uiText('Voltar a verificar','Check again'))}
        ${button('repair',uiText('Reparar índices','Repair indexes'))}
        ${state.platform==='desktop'?button('setup',uiText('Modelos e componentes','Models and components'),'primary'):
          data.dependencies?.length?button('dependencies',uiText('Rever dependências','Review dependencies'),'primary'):''}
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
    screen(`<p>${uiText('Verificação local em curso…','Running local checks…')}</p>`)
    await refresh()
  }
  function password(){
    const field=$('#carePass'), twice=$('#careRepeat')
    const value=field?.value
    if(field)field.value=''
    if(twice){
      const other=twice.value
      twice.value=''
      if(value!==other)throw Error(uiText('As palavras-passe não coincidem.','The passwords do not match.'))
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
      case 'manual':return screen(`<strong>${uiText('Guardar uma cópia encriptada','Save an encrypted backup')}</strong>
        <p>${data.encrypted?uiText('O ficheiro usa a palavra-passe atual do cofre.','This file uses the current vault password.'):uiText('Guarda a palavra-passe em segurança. Sem ela não poderás abrir a cópia.','Keep your password safe. You cannot open the backup without it.')} ${uiText('A pasta de destino fica neste computador.','The destination folder is on this computer.')}</p>
        ${sensitive()}${actions('backup',uiText('Criar cópia','Create backup'))}`)
      case 'backup':{
        const r=await op('Backup',{password:password()})
        return refresh('copies',uiText('Cópia guardada · ','Backup saved · ')+r.name)
      }
      case 'schedule':{
        const choices=[[0,uiText('Desligadas','Off')],[1,uiText('De hora a hora','Hourly')],[6,uiText('A cada 6 horas','Every 6 hours')],[24,uiText('Diariamente','Daily')],[168,uiText('Semanalmente','Weekly')]]
        screen(`<strong>${uiText('Cópias automáticas','Automatic backups')}</strong>
          <p>${uiText('Ao ativar, cria uma cópia e conserva as sete automáticas mais recentes. Funciona com o Orchard aberto e desbloqueado. As cópias manuais mantêm-se.','Enabling backups creates a backup and keeps the seven most recent automatic backups. Orchard must be open and unlocked. Manual backups are preserved.')}</p>
          <label for="careHours">${uiText('Frequência','Frequency')}</label><select id="careHours">${choices.map(([h,label])=>`<option value="${h}" ${h===data.hours?'selected':''}>${label}</option>`).join('')}</select>
          ${data.encrypted?`<p>${uiText('Usa a palavra-passe do cofre em vigor na data da cópia. Mudar a palavra-passe não altera as cópias anteriores.','Use the vault password in effect when this backup was made. Changing the password does not affect earlier backups.')}</p>`:
            `<div id="careKey"><p>${uiText('Válido só nesta sessão. A chave temporária é descartada ao sair. Com o cofre ativo podes manter o agendamento.','Valid for this session only. The temporary key is discarded when you quit. Enabling the vault preserves the schedule.')}</p>${sensitive()}</div>`}
          ${actions('saveSchedule',uiText('Guardar','Save'))}`)
        const hours=$('#careHours')
        if($('#careKey')){
          hours.onchange=()=>{$('#careKey').hidden=!Number(hours.value)}
          hours.onchange()
        }
        return
      }
      case 'saveSchedule':{
        const hours=Number($('#careHours').value)
        return later('Schedule',hours?uiText('Agendamento guardado. A primeira cópia será feita em breve.','Schedule saved. The first backup will run shortly.'):uiText('Agendamento desligado.','Schedule disabled.'),
          {hours,password:hours?password():undefined})
      }
      case 'remove':
        selected=item
        return ask(uiText('Apagar definitivamente?','Delete permanently?'),esc(item.name)+' · '+size(item.size)+uiText('. As outras cópias mantêm-se. Esta operação não pode ser desfeita.','. Other backups will remain. This action cannot be undone.'),
          'delete',uiText('Apagar','Delete'),'danger')
      case 'delete':return later('Remove',uiText('Cópia apagada.','Backup deleted.'),selected)
      case 'preview':
        selected=item
        return screen(`<strong>${uiText('Verificar cópia local','Verify local backup')}</strong><p>${esc(item.name)} · ${size(item.size)}${uiText('. Usa apenas uma cópia tua e de confiança. Aqui ainda não alteras o histórico.','. Only use a trusted backup of your own. This step leaves your history unchanged.')}</p>${pass()}${actions('inspect',uiText('Desbloquear e verificar','Unlock and verify'))}`)
      case 'inspect':{
        review=await op('Preview',{name:selected.name,password:password()})
        if(!active())return
        const c=review.counts
        return screen(`<strong>${uiText('Substituir o histórico deste computador?','Replace history on this computer?')}</strong>
          <p>${esc(review.name)} · ${c.projects} ${uiText('projetos ·','projects ·')} ${c.chats} ${uiText('conversas ·','chats ·')} ${c.routines} ${uiText('automatizações','automations')}</p>
          <p>${uiText('O Orchard guarda primeiro uma cópia encriptada do histórico atual. Desassocia pastas, deixa as automatizações em pausa e exclui regras do projeto, autorizações, ações de desfazer e rascunhos. Revê os projetos antes de os voltar a ligar.','Orchard first creates an encrypted backup of your current history. It unlinks folders, pauses automations and excludes project rules, permissions, undo history and drafts. Review projects before reconnecting them.')}</p>
          <p>${data.encrypted?uiText('O histórico restaurado e a cópia de recuperação usam a palavra-passe atual do cofre neste computador.','Your restored history and recovery backup will use the current vault password on this computer.'):
            uiText('Ativa também o cofre. O histórico e a cópia de recuperação ficarão protegidos pela palavra-passe da cópia importada.','The vault will also be enabled. The imported backup password will protect your history and recovery backup.')} ${uiText('O Orchard fica bloqueado até voltares a abrir o cofre.','Orchard will stay locked until you unlock the vault.')}</p>
          ${pass(uiText('Confirma com a palavra-passe da cópia importada','Confirm with the imported backup password'))}${actions('restore',uiText('Substituir e bloquear','Replace and lock'),'danger')}`)
      }
      case 'restore':{
        if(busy||sending||creating||mic||pending.size)throw Error(uiText('Aguarda o fim das tarefas antes de continuar.','Wait for all tasks to finish before continuing.'))
        const result=await op('Restore',{token:review.token,password:password()})
        if(result.vault?.locked)showLock(result.vault)
        return
      }
      case 'toggleUpdate':return ask(data.scheduled?uiText('Desligar pesquisa diária?','Turn off daily checks?'):uiText('Ativar pesquisa diária?','Enable daily checks?'),
        uiText('A consulta usa a sessão da GitHub CLI para verificar a versão estável do repositório pereira-andre/Orchard-AI. As transferências exigem confirmação separada.','Orchard will use your GitHub CLI session to check the latest stable release of pereira-andre/Orchard-AI. Downloads need separate approval.'),'saveUpdates',data.scheduled?uiText('Desativar','Disable'):uiText('Autorizar pesquisa diária','Allow daily checks'))
      case 'saveUpdates':return later('Updates',uiText('Preferência guardada.','Preference saved.'),{enable:!data.scheduled})
      case 'check':return later('Check','',{credential:password()||''})
      case 'download':return later('Download','',{credential:password()||'',token:data.release.token})
      case 'install':return ask(uiText('Instalar o Orchard AI ','Install Orchard AI ')+esc(data.release.version)+'?',
        uiText('A versão vem do GitHub e a soma SHA-256 corresponde ao pacote publicado. Guarda os teus rascunhos e uma cópia do histórico. ','This version comes from GitHub and the SHA-256 checksum matches the published package. Save your drafts and back up your history. ')+
        (state.platform==='desktop'?uiText('A nova versão fica numa pasta separada. Fecha a atual antes de abrir a nova.','The new version will be placed in a separate folder. Quit the current version before opening the new one.'):
         uiText('A aplicação atual fica disponível para recuperação. Fecha e reabre o Orchard após a instalação.','The current app will be kept for recovery. Quit and reopen Orchard after installation.')),
        'confirmInstall',uiText('Instalar agora','Install now'))
      case 'confirmInstall':{
        const result=await op('Install',{token:data.release.token})
        return refresh('updates',result.message)
      }
      case 'compact':return ask(uiText('Compactar o histórico?','Compact history?'),uiText('Recupera espaço de páginas já libertadas na base local. As mensagens, documentos e imagens mantêm-se.','Reclaim unused pages in the local database. Messages, documents and images will stay intact.'),'confirmCompact',uiText('Compactar','Compact'))
      case 'confirmCompact':return later('Compact',uiText('Histórico compactado.','History compacted.'))
      case 'prune':return ask(uiText('Limpar transferências antigas?','Clean up old downloads?'),uiText('Apaga apenas os pacotes temporários de atualização com mais de um dia.','Only temporary update packages older than one day will be deleted.'),'confirmPrune',uiText('Limpar','Clean up'))
      case 'confirmPrune':return later('Prune',uiText('Temporários eliminados.','Temporary files removed.'))
      case 'repair':return ask(uiText('Reparar índices?','Repair indexes?'), uiText('Reconstrói os índices locais e liberta o modelo em memória. Os ficheiros e as mensagens mantêm-se.','Rebuild local indexes and unload the model from memory. Files and messages will stay intact.'),'confirmRepair',uiText('Reparar','Repair'))
      case 'confirmRepair':return later('Repair',uiText('Índices reconstruídos.','Indexes rebuilt.'))
      case 'dependencies':return ask(uiText('Reparar componentes em falta?','Repair missing components?'),esc(data.dependencies.join(' · '))+uiText('. Requer acesso à Internet. Só serão executados os comandos apresentados no ambiente local do Orchard.','. Requires internet access. Only the commands shown will run in Orchard’s local environment.'),'confirmDeps',uiText('Autorizar reparação','Allow repair'))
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
