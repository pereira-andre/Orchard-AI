'use strict'
const test = require('node:test')
const assert = require('node:assert/strict')
const {EventEmitter} = require('node:events')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const {agents} = require('./agents.cjs')

// Simular as duas plataformas sem mostrar avisos nem criar atalhos do sistema.
function fixture(t, platform='linux') {
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'orchard-agents-'))
  t.after(()=>fs.rmSync(dir,{recursive:true,force:true}))
  const f={events:[],notices:[],prompts:[],writes:[],supported:true,answer:0,
    link:path.join(dir,'Microsoft','Windows','Start Menu','Programs','Orchard AI.lnk')}
  const win=f.win=Object.assign(new EventEmitter(),{
    webContents:new EventEmitter(), visible:true, minimized:false,
    isDestroyed(){return false}, isVisible(){return this.visible},
    isMinimized(){return this.minimized}, restore(){this.minimized=false},
    show(){this.visible=true}, hide(){this.visible=false},
    focus(){this.focused=true}, minimize(){this.minimized=true}
  })
  class Notification extends EventEmitter {
    static isSupported(){return f.supported}
    static handleActivation(action){f.activate=action}
    constructor(options){super();this.options=options}
    show(){f.notices.push(this)}
    close(){this.closed=true;this.emit('close')}
  }
  class Tray extends EventEmitter {
    constructor(){super();if(f.noTray)throw Error('Sem ícone');f.tray=this}
    setContextMenu(menu){this.menu=menu}
    setToolTip(text){this.tip=text}
    destroy(){this.destroyed=true}
  }
  const app={
    getPath(key){assert.equal(key,'appData');return dir},
    setAppUserModelId(id){f.appId=id}, setToastActivatorCLSID(id){f.clsid=id},
    quit(){f.quit=true;f.controller.quit()}
  }
  const dialog={
    async showMessageBox(_win,options){f.prompts.push(options);return {response:f.answer}}
  }
  const shell={
    writeShortcutLink(file,op,data){
      f.writes.push({file,op,data})
      fs.writeFileSync(file,JSON.stringify(data),{flag:'wx'})
      if(f.race)fs.writeFileSync(f.link,'outro atalho',{flag:'wx'})
      return true
    },
    readShortcutLink(file){return JSON.parse(fs.readFileSync(file,'utf8'))}
  }
  const api={app,dialog,shell,Notification,Tray,Menu:{buildFromTemplate:menu=>menu},
    nativeImage:{createFromPath:()=>({resize:()=>({})})}}
  const a=f.controller=agents(api,event=>f.events.push(event),platform)
  a.attach(win,()=>{f.hidden=true})
  a.healthy()
  f.close=()=>{
    let prevented=false
    win.emit('close',{preventDefault(){prevented=true}})
    return prevented
  }
  f.unlock=()=>a.receive({result:{state:{vault:{locked:false}}}})
  f.prefs=(routineBackground,routineNotifications)=>a.receive({result:{routineBackground,routineNotifications}})
  f.alert=(unread=1)=>a.receive({event:'routine',summary:{unread},alert:{title:'PRIVADO',body:'PRIVADO'}})
  return f
}

for(const platform of ['linux','win32']){
  test(platform+' · consentimento, privacidade, clique e bloqueio',async t=>{
    const f=fixture(t,platform), a=f.controller
    assert.equal((await a.permission()).allowed,false)
    f.unlock()
    f.alert()
    assert.equal(f.close(),false)
    assert.equal(f.tray,undefined)
    f.prefs(true,false)
    assert.equal(f.close(),true)
    assert.ok(f.hidden && !f.win.visible)
    assert.equal((await a.permission()).allowed,false)
    f.alert()
    assert.equal(f.notices.length,0)
    f.tray.emit('click')
    assert.ok(f.win.visible)
    f.answer=1
    assert.equal((await a.permission()).allowed,true)
    f.prefs(true,true)
    f.close()
    f.alert(0)
    assert.equal(f.notices.length,0)
    f.alert()
    assert.equal(f.notices.length,1)
    const notice=f.notices[0]
    assert.equal(notice.options.title,'Orchard AI')
    assert.equal(notice.options.silent,true)
    assert.doesNotMatch(notice.options.body+f.tray.tip,/PRIVADO/)
    if(platform==='win32')f.activate()
    else notice.emit('click')
    assert.ok(f.win.visible && f.win.focused)
    assert.deepEqual(f.events,[{event:'openRoutines'}])
    f.alert()
    assert.ok(notice.closed)
    a.receive({result:{vault:{locked:true}}})
    assert.ok(f.tray.destroyed && f.notices[1].closed)
    assert.equal(f.close(),false)
    f.alert()
    f.unlock()
    f.alert()
    assert.equal(f.notices.length,2)
    assert.equal(f.close(),false)
  })
}

test('Sair pelo menu interrompe o segundo plano e dispensa o aviso',t=>{
  const f=fixture(t)
  f.unlock()
  f.prefs(true,true)
  f.alert()
  f.tray.menu.find(item=>item.label==='Sair do Orchard AI').click()
  assert.ok(f.quit && f.tray.destroyed && f.notices[0].closed)
  assert.equal(f.close(),false)
  f.alert()
  assert.equal(f.notices.length,1)
})

test('Sem ícone, a janela minimiza e continua acessível',async t=>{
  const f=fixture(t)
  f.noTray=true
  f.supported=false
  f.unlock()
  assert.equal((await f.controller.permission()).allowed,false)
  f.prefs(true,false)
  assert.equal(f.events[0].event,'notificationError')
  assert.equal(f.close(),true)
  assert.ok(f.win.visible && f.win.minimized)
  f.controller.restore()
  assert.equal(f.win.minimized,false)
})

test('Falha de entrega e avisos dispensados ao marcar como lido ou desativar',t=>{
  const f=fixture(t)
  f.unlock()
  f.prefs(false,true)
  f.alert()
  f.notices[0].emit('failed',new Error('PRIVADO'))
  assert.equal(f.events[0].event,'notificationError')
  assert.doesNotMatch(f.events[0].message,/PRIVADO/)
  f.alert()
  f.controller.receive({summary:{unread:0}})
  assert.ok(f.notices[1].closed)
  f.alert()
  f.prefs(false,false)
  assert.ok(f.notices[2].closed)
})

test('Windows pede autorização, cria em privado e reutiliza um atalho válido',async t=>{
  const f=fixture(t,'win32')
  f.unlock()
  assert.equal((await f.controller.permission()).allowed,false)
  assert.equal(f.prompts[0].defaultId,0)
  assert.equal(f.prompts[0].cancelId,0)
  assert.equal(f.writes.length,0)
  assert.equal(fs.existsSync(f.link),false)
  f.answer=1
  assert.equal((await f.controller.permission()).allowed,true)
  const {file,op,data}=f.writes[0]
  assert.equal(op,'create')
  assert.notEqual(file,f.link)
  assert.ok(!fs.existsSync(file) && fs.existsSync(f.link))
  assert.equal(data.target,process.execPath)
  assert.equal(data.appUserModelId,f.appId)
  assert.equal(data.toastActivatorClsid,f.clsid)
  assert.equal((await f.controller.permission()).allowed,true)
  assert.equal(f.writes.length,1)
  assert.equal(f.prompts.length,2)
})

test('Windows preserva atalhos alheios e ficheiros criados durante a autorização',async t=>{
  const f=fixture(t,'win32')
  f.unlock()
  f.answer=1
  f.race=true
  assert.equal((await f.controller.permission()).allowed,false)
  assert.equal(fs.readFileSync(f.link,'utf8'),'outro atalho')
  assert.equal(fs.existsSync(f.writes[0].file),false)
  const other=JSON.stringify({...f.writes[0].data,target:'outro.exe'})
  fs.writeFileSync(f.link,other)
  assert.equal((await f.controller.permission()).allowed,false)
  assert.equal(fs.readFileSync(f.link,'utf8'),other)
  assert.equal(f.prompts.length,1)
  assert.equal(f.writes.length,1)
})

test('language uses the system by default, persists only known choices and rejects invalid input', async t=>{
  const language=require('./language.cjs')
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'orchard-language-'))
  const file=path.join(dir,'orchard-language')
  t.after(async()=>{
    fs.rmSync(dir,{recursive:true,force:true})
    await language.initialize(dir,'pt-PT')
  })
  await language.initialize(dir,'de-DE')
  assert.deepEqual(language.snapshot(),{choice:'system',system:'en'})
  assert.equal(language.tr('Olá','Hello'),'Hello')
  await assert.rejects(language.change('../../en'),/Invalid language/)
  assert.equal(fs.existsSync(file),false)
  assert.equal(await language.change('pt'),'pt')
  await language.initialize(dir,'en-US')
  assert.equal(language.tr('Olá','Hello'),'Olá')
  assert.equal(await language.change('system'),'en')
  assert.equal(fs.readFileSync(file,'utf8'),'system')
  fs.writeFileSync(file,'unknown')
  await language.initialize(dir,'pt-BR')
  assert.deepEqual(language.snapshot(),{choice:'system',system:'pt'})
})
