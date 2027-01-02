'use strict'
// Ensaio integral opt-in. Só em máquinas descartáveis, com um perfil novo e sem Ollama.
const {_electron} = require('playwright')
const assert = require('node:assert/strict')
const path = require('node:path')
const os = require('node:os')
const fs = require('node:fs/promises')
const net = require('node:net')
const {setTimeout: delay} = require('node:timers/promises')

function listening(){
  return new Promise(resolve=>{
    const socket=net.connect({host:'127.0.0.1',port:11434})
    socket.setTimeout(5000)
    socket.once('connect',()=>{socket.destroy();resolve(true)})
    socket.once('timeout',()=>{socket.destroy();resolve(true)})
    socket.once('error',e=>resolve(e.code!=='ECONNREFUSED'))
  })
}
// Exclusivo do Ollama privado iniciado pelo ensaio na VM descartável.
async function resident(name){
  const res=await fetch('http://127.0.0.1:11434/api/ps',{redirect:'error',signal:AbortSignal.timeout(6000)})
  assert.ok(res.ok)
  const {models}=await res.json()
  const row=models.find(item=>[name,name+':local'].includes(item.model||item.name))
  assert.ok(row?.size>0 && row.digest,'O modelo escolhido não está residente no Ollama local.')
  return row
}

async function run(){
  assert.equal(process.env.GITHUB_ACTIONS,'true')
  assert.equal(process.env.RUNNER_ENVIRONMENT,'github-hosted')
  assert.equal(await listening(),false)
  const tmp=await fs.mkdtemp(path.join(os.tmpdir(),'orchard-live-'))
  let expected,teamResult
  try {
    for(const fresh of [true,false]){
      const app=await _electron.launch({
        executablePath:path.resolve(process.argv[2]),
        args:['--user-data-dir='+path.join(tmp,'profile')],
        env:{...process.env,ORCHARD_LANGUAGE:'pt',HOME:tmp,USERPROFILE:tmp,APPDATA:tmp,LOCALAPPDATA:tmp,
          XDG_DATA_HOME:tmp,XDG_CONFIG_HOME:tmp},
        timeout:40000,chromiumSandbox:true
      })
      const page=await app.firstWindow()
      try {
        page.setDefaultTimeout(35000)
        page.on('pageerror',e=>console.error(e.message))
        await page.locator('#projects .row').first().waitFor()
        if(fresh){
          await page.locator('#pcSetup[open] .pcCard').first().waitFor()
          await page.locator('[data-mode=fast]').check()
          expected=await page.locator('[data-mode=fast]').inputValue()
          assert.match(expected,/^qwen3\.5:(0\.8|2|4)b$/)
          assert.equal(await page.locator('#pcSetup input[type=checkbox]:checked').count(),0)
          await app.evaluate(({dialog},model)=>{
            dialog.showMessageBox=async(_,options)=>{
              const detail=options.detail
              const ok=options.defaultId===0 && detail.includes('github.com/ollama/ollama') && detail.includes(model)
              return {response:ok?1:0}
            }
          },expected)
          await page.locator('#pcNext').click()
          await page.locator('#pcDone, #pcSetup #pcSkip').first().waitFor({timeout:420000})
          if(!await page.locator('#pcDone').count()) throw Error(await page.locator('#pcSetup').innerText())
          await page.locator('#pcDone').click()
        }
        assert.equal(await page.locator('#pcSetup[open]').count(),0)
        assert.equal(await page.locator('#model').innerText(),expected)
        assert.ok(await listening())
        if(fresh){
          assert.equal(await page.evaluate(()=>state.prefs.preloadModel),false)
          await page.locator('[data-a=settings]:visible').first().click()
          await page.locator('[data-id=models]').click()
          await page.locator('#preloadModel').check()
          await page.locator('#modal [data-a=submit]').click()
          await page.locator('#modal').waitFor({state:'hidden'})
        }
        await page.waitForFunction(model=>state.loaded===model,expected,{timeout:150000})
        const prepared=await page.evaluate(()=>rpc('init'))
        assert.equal(prepared.prefs.preloadModel,true)
        assert.equal(prepared.loaded,expected)
        assert.equal(prepared.chats.length,0,'A preparação criou uma conversa')
        const before=await resident(expected)
        console.log('PASS Preparação local',fresh?'ao ativar':'ao reabrir',expected,before.size)
        if(!fresh){
          await page.locator('#prompt').fill('Quanto é 3 + 5? Responde só com o número.')
          await page.locator('#send').click()
          await page.waitForFunction(()=>!busy&&turns.length>=2,null,{timeout:150000})
          const first=await page.evaluate(()=>turns.at(-1))
          assert.equal(first.role,'assistant')
          assert.ok(!first.meta.error&&first.text.trim(),JSON.stringify(first).slice(0,250))
          assert.equal(first.meta.model,expected)
          const after=await resident(expected)
          assert.equal(after.digest,before.digest)
          if(before.context_length)assert.equal(after.context_length,before.context_length)
          assert.equal(await page.evaluate(()=>state.loaded),expected)
          console.log('PASS Conversa com o modelo já preparado',expected)
          await page.evaluate(async()=>{await prefs({preloadModel:false});await rpc('unload')})
          await page.locator('[data-a=new]:visible').first().click()
          await page.waitForFunction(()=>!cid&&turns.length===0)
          const sample=await page.evaluate(async model=>{
            const data=await rpc('modelResources')
            const test=await rpc('benchmark',{models:[model]})
            await prefs({autoModel:true})
            return {size:data.sizes[model],ram:data.ramMiB,errors:test.errors,
                    result:test.performance[model],enabled:state.prefs.autoModel}
          },expected)
          assert.ok(sample.ram>0 && sample.size>0,JSON.stringify(sample))
          assert.deepEqual(sample.errors,{})
          assert.ok(sample.result.tps>0 && sample.result.firstMs>0 && sample.result.tokens<=48)
          assert.ok(sample.enabled)
          console.log('PASS Medição local',expected,JSON.stringify(sample.result))
          await page.locator('#prompt').fill('Quanto é 2 + 2? Responde só com o número.')
          await page.locator('#send').click()
          await page.waitForFunction(()=>!busy&&turns.length>=2,null,{timeout:150000})
          const answer=await page.evaluate(()=>turns.at(-1))
          assert.equal(answer.role,'assistant')
          assert.ok(!answer.meta.error&&answer.text.trim(),JSON.stringify(answer).slice(0,250))
          assert.equal(answer.meta.model,expected)
          assert.ok(answer.meta.selection)
          const saved=await page.evaluate(()=>rpc('init'))
          assert.deepEqual(saved.performance[expected],sample.result)
          console.log('PASS Escolha automática',expected,answer.meta.selection)

          // Apenas no ambiente descartável do GitHub, com o Ollama privado iniciado no primeiro arranque.
          const extra='gemma3:1b'
          assert.deepEqual(saved.models,[expected])
          const manage=async()=>{
            await page.locator('#model').click()
            await page.locator('#popup [data-a=modelManager]').click()
            await page.locator('#modelManager[open][aria-busy=false] #mgrSearch').waitFor()
          }
          const mgr=(action,id='')=>page.locator('#modelManager [data-mgr="'+action+'"]'+(id?'[data-model="'+id+'"]':''))
          await manage()
          await mgr('catalog').click()
          await mgr('pull',extra).click()
          await mgr('approve').waitFor()
          assert.ok((await page.locator('#mgrConfirm').innerText()).includes(extra))
          await mgr('approve').click()
          await mgr('choose',extra).waitFor({timeout:240000})
          await mgr('choose',extra).click()
          await page.waitForFunction(model=>!state.prefs.autoModel&&state.prefs.model===model,extra)
          await page.locator('#prompt').fill('Qual é a capital de Portugal? Responde numa palavra.')
          await page.locator('#send').click()
          await page.waitForFunction(()=>!busy&&turns.length>=4,null,{timeout:150000})
          const reply=await page.evaluate(()=>turns.at(-1))
          assert.ok(!reply.meta.error&&reply.text.trim())
          assert.equal(reply.meta.model,extra)
          await manage()
          await mgr('choose',expected).click()
          await page.waitForFunction(model=>state.prefs.model===model,expected)
          await manage()
          await mgr('delete',extra).click()
          await mgr('approve').waitFor()
          assert.ok((await page.locator('#mgrConfirm').innerText()).includes(extra))
          await mgr('approve').click()
          await page.waitForFunction(()=>document.querySelector('#mgrCount')?.textContent==='1')
          await mgr('close').click()
          assert.deepEqual(await page.evaluate(async()=>(await rpc('init')).models),[expected])
          console.log('PASS Gestor real · transferência, conversa, troca e remoção',extra)
        }
        // A real, scoped inference through the trusted approval button. The next
        // process must be able to read its memory without creating a conversation.
        if(fresh){
          const action=key=>page.locator('#mesa [data-m="'+key+'"]:visible').first().click()
          await page.locator('[data-a=mesa]:visible').first().click()
          await page.locator('#mesa[open] [data-m=new]:enabled').waitFor()
          await action('team')
          await page.locator('#ms-sheet [data-m=teamPreset][data-index="0"]').click()
          await page.locator('#ms-sheet [data-mt=instructions]').fill('Repete a palavra recebida sem acrescentar qualquer explicação.')
          await page.locator('#ms-sheet [data-mt=memory]').check()
          await action('teamSave')
          await action('accept')
          await action('teamLineup')
          await action('teamStep')
          await page.locator('#ms-sheet [data-mt=brief]').fill('Lisboa')
          await action('teamBuild')
          await page.locator('#mesa [data-type=agent]').waitFor()
          await action('run')
          await action('accept')
          await page.locator('#ms-status').filter({hasText:'Concluído'}).waitFor({timeout:150000})
          teamResult=await page.locator('#ms-side pre').first().textContent()
          assert.match(teamResult,/Lisboa/i)
          await action('history')
          await page.locator('#ms-sheet .mh-controls').waitFor()
          await page.locator('#ms-sheet [data-mh=prev]').click()
          await action('dismiss')
          await action('runOptions')
          await page.locator('#ms-sheet [data-m=copilot]').click()
          await page.locator('#ms-question').fill('Indica uma melhoria em dez palavras.')
          await action('copilotAsk')
          const suggestion=page.locator('#ms-sheet[open] .mo-answer p')
          await suggestion.waitFor({timeout:150000})
          assert.ok((await suggestion.textContent()).trim())
          await action('dismiss')
          assert.equal((await page.evaluate(()=>rpc('init'))).chats.length,0)
          await action('back')
          await action('accept')
          await page.locator('#mesa').waitFor({state:'detached'})
        }
        const recalled=await page.evaluate(async()=>{
          const {items}=await rpc('mesaTeamList',{pid})
          if(items.length!==1)return null
          return rpc('mesaTeamRecall',{pid,member:items[0].id,revision:items[0].revision})
        })
        assert.equal(recalled?.text,teamResult)
        const playback=await page.evaluate(async()=>(await rpc('mesaHistoryList',{pid})).items)
        assert.equal(playback.length,1)
        assert.equal(playback[0].status,'done')
        assert.ok(!JSON.stringify(playback).includes('Lisboa'))
        console.log('PASS Mesa 4.1 ·',fresh?'execução com modelo real':'memória após reabertura',expected)
        console.log('PASS',fresh?'Instalação pelo assistente':'Reabertura e conversa real',expected)
      }catch(e){
        console.error((await page.locator('body').innerText().catch(()=>'' )).slice(-950))
        throw e
      }finally{await app.close()}
      for(let i=0;i<30&&await listening();i++)await delay(400)
      assert.equal(await listening(),false,'O processo privado continuou ativo após o fecho.')
    }
  }finally{await fs.rm(tmp,{recursive:true,force:true,maxRetries:5,retryDelay:500})}
}

run().catch(e=>{console.error(e);process.exitCode=1})
