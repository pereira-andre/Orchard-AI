'use strict'
// Testes de integração entre a janela e as APIs do sistema sem registar
// teclas globais, ler a área de transferência ou aceder ao ecrã verdadeiro.
const test=require('node:test')
const assert=require('node:assert/strict')
const {EventEmitter}=require('node:events')
const {pathToFileURL}=require('node:url')
const {access}=require('./access.cjs')

function harness(){
  const ipcMain=new EventEmitter()
  const f={events:[],registered:0,unregistered:0,captures:0,reply:0,allowed:true}
  class Window extends EventEmitter {
    constructor(options){
      super()
      this.options=options
      this.webContents=Object.assign(new EventEmitter(),{setWindowOpenHandler:()=>{}})
      this.visible=false
      if(options)f.panel=this
    }
    async loadFile(file){
      this.webContents.mainFrame={url:pathToFileURL(file).href}
      this.emit('ready-to-show')
    }
    getBounds(){return {width:1024,height:768}}
    show(){this.visible=true}
    focus(){this.focused=true}
    isFocused(){return this.focused}
    hide(){this.visible=false}
    isVisible(){return this.visible}
    isDestroyed(){return this.destroyed}
    isMinimized(){return false}
    destroy(){this.destroyed=true;this.emit('closed')}
  }
  f.win=new Window()
  f.win.show()
  const api={
    ipcMain,BrowserWindow:Window,
    screen:{getDisplayMatching:()=>({id:3,size:{width:1024,height:768}})},
    dialog:{showMessageBox:async()=>({response:f.reply}),showSaveDialog:async()=>f.save()},
    desktopCapturer:{async getSources(){
      f.captures++
      return [{display_id:'3',thumbnail:{isEmpty:()=>false,toDataURL:()=>'dummy'}}]
    }},
    globalShortcut:{
      register(key,launch){f.onKey=launch;f.registered++;return f.allowed},
      unregister(){f.unregistered++}
    }
  }
  const a=f.manager=access(api,data=>f.events.push(data))
  a.attach(f.win)
  f.unlock=()=>a.receive({vault:{locked:false}})
  f.lock=()=>a.receive({vault:{locked:true}})
  f.call=(action,enabled)=>a.request({action,enabled})
  f.message=(from,payload)=>ipcMain.emit('orchard:quick',{sender:from,senderFrame:from.mainFrame},payload)
  return f
}

test('Atalho opcional por sessão e revogação no bloqueio',async()=>{
  const f=harness()
  await assert.rejects(f.call('accessQuick'))
  f.unlock()
  assert.deepEqual(await f.call('accessInfo'),{shortcut:false})
  assert.equal(f.registered,0)
  await assert.rejects(f.call('accessShortcut',1))
  assert.equal(await f.call('accessShortcut',true),true)
  f.onKey()
  assert.ok(f.panel.isVisible())
  assert.equal(f.panel.options.webPreferences.sandbox,true)
  f.lock()
  assert.equal(f.unregistered,1)
  assert.ok(f.panel.isDestroyed())
  await assert.rejects(f.call('accessShortcut',true))
  f.unlock()
  assert.equal((await f.call('accessInfo')).shortcut,false)
  f.allowed=false
  await assert.rejects(f.call('accessShortcut',true))
  assert.equal((await f.call('accessInfo')).shortcut,false)
})

test('Aceitar só texto curto da janela flutuante, apenas para revisão',async()=>{
  const f=harness()
  f.unlock()
  await f.call('accessQuick')
  const sender=f.panel.webContents
  const draft={action:'compose',text:'/terminal dados como texto'}
  f.message(f.win.webContents,draft)
  f.message(sender,{action:'send',text:'indevido'})
  f.message(sender,{action:'compose',text:'x'.repeat(12001)})
  assert.deepEqual(f.events,[])
  f.message(sender,draft)
  assert.deepEqual(f.events,[{event:'accessText',text:draft.text}])
  f.message(sender,draft)
  assert.equal(f.events.length,1)
  assert.ok(f.panel.isDestroyed())
})

test('Sem captura após recusa, sem imagem após bloqueio',async()=>{
  const f=harness()
  f.unlock()
  assert.equal(await f.call('accessCapture'),false)
  assert.equal(f.captures,0)
  f.reply=1
  const capture=f.call('accessCapture')
  await new Promise(resolve=>setTimeout(resolve,30))
  f.lock()
  assert.equal(await capture,false)
  assert.equal(f.captures,0)
  assert.ok(f.win.isVisible())
  f.unlock()
  assert.equal(await f.call('accessCapture'),'dummy')
  assert.equal(f.captures,1)
  assert.ok(f.win.isVisible())
})

test('Guardar como requer confirmação, nome simples, sessão ativa e destino novo',async t=>{
  const fs=require('node:fs/promises'),path=require('node:path')
  const dir=await fs.mkdtemp(path.join(require('node:os').tmpdir(),'export-'))
  t.after(()=>fs.rm(dir,{recursive:true,force:true}))
  const f=harness(),filePath=path.join(dir,'Texto.txt')
  const write=(name='Texto.txt',bytes='YWJj')=>f.manager.request({action:'saveDocumentAs',name,bytes})
  f.unlock()
  f.win.focus()
  let visits=0
  f.save=()=>{visits++;return {canceled:true}}
  for(const name of ['../nota.txt','C:\\nota.txt','x.txt.exe','x.js','f\u202e.txt','AUX.txt','.x.txt'])
    await assert.rejects(write(name))
  await assert.rejects(write('Teste.pdf','abc?'))
  await assert.rejects(write('Grande.txt',Buffer.alloc(4194305).toString('base64')))
  assert.equal(visits,0)
  assert.deepEqual(await write(),{saved:false})
  assert.equal(visits,1)
  f.save=()=>{f.lock();f.unlock();return {filePath}}
  assert.deepEqual(await write(),{saved:false})
  f.save=()=>({filePath:filePath+'.sh'})
  await assert.rejects(write())
  assert.deepEqual(await fs.readdir(dir),[])
  f.save=()=>({filePath})
  assert.deepEqual(await write(),{saved:true})
  await assert.rejects(write('Outro.txt','ZGVm'),/já existe/)
  assert.equal(await fs.readFile(filePath,'utf8'),'abc')
})
