'use strict'

// The host persists only the language code. Browser storage stays ephemeral.
const uiChoice = ['pt','en'].includes(window.orchardLanguage) ? window.orchardLanguage : 'system'
const uiSystemLanguage = ['pt','en'].includes(window.orchardSystemLanguage)
  ? window.orchardSystemLanguage : (/^pt(?:-|$)/i.test(navigator.language) ? 'pt' : 'en')
function uiEnglish(){return (uiChoice==='system'?uiSystemLanguage:uiChoice)==='en'}
function uiText(pt,en){return uiEnglish()?en:pt}
function uiLocale(){return uiText('pt-PT','en-US')}
document.documentElement.lang=uiLocale()

function uiLanguagePicker(){
  const options=[['system',uiText('Idioma do sistema','System language')],['pt','Português (Portugal)'],['en','English']]
  return '<label for="uiLanguage">'+uiText('Idioma / Language','Language / Idioma')+'</label>'+
    '<select id="uiLanguage">'+options.map(([id,text])=>'<option value="'+id+'" '+(uiChoice===id?'selected':'')+'>'+text+'</option>').join('')+'</select>'
}

async function checkLanguageChange(value){
  if(!['system','pt','en'].includes(value))throw Error(uiText('Idioma inválido.','Invalid language.'))
  if(value===uiChoice)return
  if(busy||sending||creating||mic||smartVolatile)throw Error(uiText(
    'Termina a tarefa ou a conversa temporária antes de mudar de idioma.',
    'Finish your task or temporary chat before switching languages.'))
  // A reload can only restore drafts confirmed by the local store.
  if(!await workspaceFlushAll()){
    const projects=workspacePending().map(f=>project(f.pid)?.name).filter(Boolean).join(', ')
    throw Error(uiText('Guarda ou repõe o texto da área de trabalho antes de mudar de idioma. Projetos pendentes · ',
      'Save or reset workspace drafts before changing languages. Pending projects · ')+projects)
  }
  if(state.prefs.saveDrafts)await smartFlush()
  const saved=state.prefs.saveDrafts?(await rpc('smartResume')).drafts:[]
  const stored=new Map(saved.map(d=>[d.key,d.body]))
  for(const [key,d] of drafts){
    if(d.docs.length||d.book||(d.text&&(d.entry||d.team||d.skipBooks||stored.get(key)!==d.text)))throw Error(uiText(
      'Envia ou retira os rascunhos e anexos pendentes antes de mudar de idioma. A janela será recarregada.',
      'Send or clear pending drafts and attachments before switching languages. The window will reload.'))
  }
}

async function changeUILanguage(value){
  await checkLanguageChange(value)
  if(value===uiChoice)return
  await rpc('setLanguage',{language:value})
  window.location.reload()
}

// Only the initial static shell, before any project, message or user input is loaded.
if(uiEnglish() && document.getElementById('welcome')){
  const labels={
    "Opções da conversa": "Chat options",
    "Nova conversa": "New chat",
    "A correr neste Mac": "Running on this Mac",
    "Enviar (↵)": "Send (↵)",
    "Ditar em português": "Dictate in English",
    "Criar projeto": "Create project",
    "Ferramentas": "Tools",
    "Raciocínio": "Reasoning",
    "Usar": "Use",
    "Biblioteca": "Library",
    "Pesquisar na Internet": "Search the web",
    "Definições": "Settings",
    "Pesquisar": "Search",
    "Imagens": "Images",
    "Projetos": "Projects",
    "Palavra-passe": "Password",
    "Palavra-passe do cofre": "Vault password",
    "Desbloquear": "Unlock",
    "Bloquear o cofre (⇧⌘L)": "Lock vault (⇧⌘L)",
    "Bloquear o cofre": "Lock vault",
    "Ocultar barra lateral": "Hide sidebar",
    "Pesquisar conversas (⌘K)": "Search chats (⌘K)",
    "Biblioteca deste projeto": "Project library",
    "Automatizações": "Automations",
    "Montar e executar circuitos neste projeto": "Build and run circuits in this project",
    "Mesa de agentes": "Agent Canvas",
    "Conversas": "Chats",
    "Conversas arquivadas": "Archived chats",
    "Mostrar barra lateral": "Show sidebar",
    "Definições do projeto": "Project settings",
    "Como te posso ajudar?": "How can I help?",
    "Fim da conversa": "End of chat",
    "· Cópia isolada": "· Isolated copy",
    "Selecionar Qwen3.5 9B para as próximas respostas": "Select Qwen3.5 9B for future replies",
    "Usar 9B (recomendado)": "Use 9B (recommended)",
    "Verificar o projeto atual sem pedir alterações ao modelo": "Check the current project without asking the model for changes",
    "Correr testes": "Run tests",
    "Mensagem": "Message",
    "Escreve uma mensagem ou arrasta um ficheiro…": "Type a message or drop a file…",
    "Ignorar sugestão neste rascunho": "Dismiss suggestion for this draft",
    "Anexos e ferramentas": "Attachments and tools",
    "Raciocínio local antes de responder": "Reason locally before answering",
    "Introduzir um comando no terminal": "Enter a terminal command",
    "Resumir documento": "Summarize document",
    "Escrever email": "Write email",
    "Explorar código": "Explore code",
    "Nova funcionalidade": "New feature",
    "Corrigir um erro": "Fix a bug",
    "Criar testes": "Create tests"
  }
  const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT)
  while(walker.nextNode()){
    const n=walker.currentNode, source=n.data.trim()
    if(Object.hasOwn(labels,source))n.data=n.data.replace(source,labels[source])
  }
  for(const attr of ['title','placeholder','aria-label','alt']){
    for(const node of document.querySelectorAll('['+attr+']')){
      const value=node.getAttribute(attr)
      if(Object.hasOwn(labels,value))node.setAttribute(attr,labels[value])
    }
  }
}
