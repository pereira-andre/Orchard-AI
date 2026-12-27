'use strict'
;(()=>{
  const files = new Map()
  let audio, recordingSession=0
  const pack = list => {
    if (list.length>128) {
      showToast('Escolhe até 128 documentos de cada vez.')
      return []
    }
    return [...list].map(file=>{
      const token = crypto.randomUUID()+'/'+file.name
      if (files.size>=256) files.delete(files.keys().next().value)
      files.set(token,file)
      return token
    })
  }
  function choose() {
    return new Promise(resolve=>{
      const input=document.createElement('input')
      input.type='file'
      input.multiple=true
      input.onchange=()=>resolve(pack(input.files))
      input.oncancel=()=>resolve([])
      input.click()
    })
  }
  function base64(blob) {
    return new Promise((resolve,reject)=>{
      const reader=new FileReader()
      reader.onload=()=>resolve(reader.result.split(',')[1])
      reader.onerror=()=>reject(Error('Não foi possível ler o ficheiro.'))
      reader.readAsDataURL(blob)
    })
  }
  function stop() {
    recordingSession++
    if (!audio) return
    const a=audio
    audio=null
    a.stream.getTracks().forEach(t=>t.stop())
    a.node?.disconnect()
    a.context?.close()
    return a
  }
  async function record() {
    stop()
    const request=recordingSession
    try {
      const stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1},video:false})
      if(request!==recordingSession || document.hidden){
        stream.getTracks().forEach(t=>t.stop())
        throw Error('Ditado cancelado.')
      }
      const a=audio={stream,parts:[],samples:0}
      a.context=new AudioContext({sampleRate:16000})
      a.node=a.context.createScriptProcessor(4096,1,1)
      a.node.onaudioprocess=e=>{
        if(a.samples>=16000*27)return
        const src=e.inputBuffer.getChannelData(0)
        a.parts.push(Int16Array.from(src,x=>Math.min(32767,Math.max(-32768,x*32768))))
        a.samples+=src.length
      }
      a.context.createMediaStreamSource(stream).connect(a.node)
      a.node.connect(a.context.destination)
      await a.context.resume()
      return true
    } catch {stop();throw Error('Ativa o acesso ao microfone para usar o ditado.')}
  }
  async function forward(d) {
    switch(d.action) {
      case 'drag':return
      case 'pickFiles':return choose()
      case 'attach':case 'shelfImport':{
        const file=files.get(d.path)
        files.delete(d.path)
        if (!file)throw Error('Volta a escolher o documento.')
        if (file.size>20*1024**2)throw Error('O ficheiro ultrapassa 20 MiB.')
        d={action:d.action,id:d.id,name:file.name,data:await base64(file),...(d.pid?{pid:d.pid}:{})}
        break
      }
      case 'record':return record()
      case 'stopRecord':{
        const a=stop()
        if (!a?.samples)throw Error('Não ouvi a tua voz. Tenta novamente.')
        d={action:'transcribe',id:d.id,audio:await base64(new Blob(a.parts))}
        break
      }
      case 'vaultLock':stop();files.clear();break
    }
    window.orchard.post(d)
  }
  window.webkit={messageHandlers:{orchard:{postMessage(d){
    forward(d).then(result=>{
      if(result!==undefined)window.receive({id:d.id,result})
    }).catch(e=>window.receive({id:d.id,error:e.message}))
  }}}}
  window.orchard.listen(row=>{
    if(row.event==='agentsHidden'){
      stop()
      if(mic?.clock)clearInterval(mic.clock)
      mic=speaking=null
      if(state)composer()
      return
    }
    if(row.event==='setupProgress'){pcSetup.progress(row);return}
    if(row.event==='speechEnded'&&row.failed)showToast('Verifica se tens uma voz local instalada.')
    window.receive(row)
  })
  addEventListener('beforeunload',stop)
  addEventListener('dragover',e=>e.preventDefault())
  for(const name of ['drop','paste'])addEventListener(name,e=>{
    if(!e.isTrusted)return
    if(name==='drop')e.preventDefault()
    const picks=(e.dataTransfer||e.clipboardData)?.files
    if(!picks?.length||!state||modal.open)return
    e.preventDefault()
    window.receive({event:'drop',paths:pack(picks)})
  })
  addEventListener('keydown',e=>{
    if(e.ctrlKey&&!e.altKey&&!e.shiftKey&&['n',','].includes(e.key.toLowerCase())){
      e.preventDefault()
      window.receive({event:e.key===','?'settings':'new'})
    }
  })
})()

async function desktopModels() {
  const button=document.querySelector('[data-a=desktopModels]')
  if (button)button.disabled=true
  try {
    state=await rpc('refreshModels')
    refreshDesktopModels()
    showToast(state.models.length?'Lista atualizada.':'Abre o Ollama e instala um modelo local.')
  } finally {if(button)button.disabled=false}
}

function refreshDesktopModels(){
  navigation()
  const field=$('#pmodel')
  if(field) {
    field.replaceChildren(...state.models.map(m=>new Option(modelLabel(m),m)))
    if(state.models.length)field.value=state.prefs.model
    else field.add(new Option('Sem modelos',''))
    bindModelSettings()
  }
  composer()
}
