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
      const a=audio={stream,parts:[],samples:0,level:0}
      a.context=new AudioContext({sampleRate:16000})
      a.node=a.context.createScriptProcessor(4096,1,1)
      a.node.onaudioprocess=e=>{
        if(a.samples>=16000*27)return
        const src=e.inputBuffer.getChannelData(0)
        a.level=Math.max(a.level,Math.sqrt(src.reduce((sum,n)=>sum+n*n,0)/src.length))
        a.parts.push(Int16Array.from(src,x=>Math.min(32767,Math.max(-32768,x*32768))))
        a.samples+=src.length
      }
      a.context.createMediaStreamSource(stream).connect(a.node)
      a.node.connect(a.context.destination)
      await a.context.resume()
      return true
    } catch {stop();throw Error('Ativa o acesso ao microfone para usar o ditado.')}
  }
  let transcript
  function stopFile(){
    const job=transcript
    transcript=null
    if(job){
      job.cancel?.()
      job.context?.close().catch(()=>{})
      if(job.url)URL.revokeObjectURL(job.url)
    }
  }
  async function transcribeFile(){
    if(transcript)throw Error('Já está em curso uma transcrição.')
    const job=transcript={}
    try{
      const file=await new Promise(resolve=>{
        const input=document.createElement('input')
        input.type='file'
        input.accept='audio/*,video/*'
        job.cancel=input.oncancel=()=>resolve(null)
        input.onchange=()=>resolve(input.files[0])
        input.click()
      })
      if(job!==transcript||!file)return ''
      if(!file.size||file.size>100*1024**2)throw Error('Escolhe um ficheiro entre 1 byte e 100 MiB.')
      const length=await new Promise((resolve,reject)=>{
        const media=document.createElement('video')
        const timer=setTimeout(()=>end(0),10000)
        const end=time=>{
          clearTimeout(timer)
          media.onloadedmetadata=media.onerror=null
          media.removeAttribute('src')
          media.load()
          URL.revokeObjectURL(job.url)
          job.url=null
          if(!time)reject(Error('Formato indisponível. Experimenta WAV, MP3 ou WebM.'))
          else resolve(time)
        }
        job.cancel=media.onerror=()=>end(0)
        media.onloadedmetadata=()=>end(media.duration)
        media.preload='metadata'
        media.src=job.url=URL.createObjectURL(file)
      })
      job.cancel=null
      if(job!==transcript)return ''
      if(!Number.isFinite(length)||length>900)throw Error('Escolhe uma gravação até 15 minutos.')
      const context=job.context=new AudioContext({sampleRate:16000})
      const data=await file.arrayBuffer()
      if(job!==transcript)return ''
      const audioFile=await context.decodeAudioData(data)
      if(audioFile.duration>900||audioFile.sampleRate!==16000)throw Error('Escolhe uma gravação até 15 minutos.')
      const samples=audioFile.getChannelData(0), result=[]
      for(let offset=0;offset<samples.length;offset+=25*16000){
        if(job!==transcript)return ''
        window.receive({event:'accessProgress',value:Math.floor(100*offset/samples.length)})
        const segment=samples.subarray(offset,offset+25*16000)
        if(!segment.some(n=>Math.abs(n)>.0005))continue
        const pcm=Int16Array.from(segment,n=>Math.max(-32768,Math.min(32767,n*32768)))
        const raw=await base64(new Blob([pcm]))
        if(job!==transcript)return ''
        try{result.push(await rpc('transcribe',{audio:raw}))}
        catch(e){
          if(!e.message.includes('Não consegui perceber o ditado'))throw e
        }
      }
      if(!result.length)throw Error('Não detetei voz em português nesta gravação.')
      return result.join(' ')
    }catch(error){
      if(job!==transcript)return ''
      if(error.name==='EncodingError')throw Error('Não consegui ler o áudio. Experimenta WAV, MP3 ou WebM.')
      throw error
    }finally{if(job===transcript)stopFile()}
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
      case 'accessLevel':{
        if(!audio)return -1
        const level=audio.level
        audio.level=0
        return level
      }
      case 'accessStop':stop();d={action:'stopSpeak',id:d.id};break
      case 'accessImage':{
        const name='Região-'+crypto.randomUUID().slice(0,8)+'.png'
        if(!(d.image instanceof Blob)||!d.image.size||d.image.size>20*1024**2)throw Error('Escolhe uma região menor.')
        return pack([new File([d.image],name,{type:'image/png'})])
      }
      case 'accessTranscribe':return transcribeFile()
      case 'accessCancelTranscription':stopFile();return true
      case 'stopRecord':{
        const a=stop()
        if (!a?.samples)throw Error('Não ouvi a tua voz. Tenta novamente.')
        d={action:'transcribe',id:d.id,audio:await base64(new Blob(a.parts))}
        break
      }
      case 'vaultLock':stop();stopFile();files.clear();break
    }
    window.orchard.post(d)
  }
  window.webkit={messageHandlers:{orchard:{postMessage(d){
    forward(d).then(result=>{
      if(result!==undefined)window.receive({id:d.id,result})
    }).catch(e=>window.receive({id:d.id,error:e.message}))
  }}}}
  window.orchard.listen(row=>{
    if((row.result?.state||row.result)?.vault?.locked){stop();stopFile();files.clear()}
    if(row.event==='agentsHidden'){
      stop();stopFile()
      window.receive({event:'accessHidden'})
      if(mic?.clock)clearInterval(mic.clock)
      mic=speaking=null
      if(state)composer()
      return
    }
    if(row.event==='setupProgress'){pcSetup.progress(row);return}
    if(row.event==='speechEnded'&&row.failed)showToast('Verifica se tens uma voz local instalada.')
    window.receive(row)
  })
  addEventListener('beforeunload',()=>{stop();stopFile()})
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
