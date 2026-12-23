(()=>{
 const sendTest=s=>window.webkit.messageHandlers.test.postMessage(s)
 const timers=new Map()
 let i=0
 window.testWake=id=>{timers.get(id)();timers.delete(id)}
 const sleep=ms=>new Promise(resolve=>{timers.set(++i,resolve);sendTest({timer:i,ms})})
 const wait=async(f,ms=12000)=>{
   const start=Date.now()
   while(!f()){if(Date.now()-start>ms)throw Error('Tempo esgotado '+String(f)+' '+document.body.innerText.slice(-900));await sleep(80)}
 }
 const click=s=>{const el=document.querySelector(s);if(el?.disabled||!el)throw Error('Desativado '+s);el.click()}
 const a=(key)=>click('[data-a="'+key+'"]')
 const set=(sel,t)=>{const el=document.querySelector(sel);el.value=t;el.dispatchEvent(new Event('input',{bubbles:true}))}
 const shot=async label=>{await sleep(240);sendTest('SHOT '+label);sendTest('SCREENSHOT');await sleep(950)}
 window.addEventListener('error',e=>sendTest('error '+e.message+' '+e.lineno))
 const run=async()=>{
  await wait(()=>document.querySelector('#model').textContent.includes('4B'))
  await shot('welcome')
  //SCENARIO
 }
 run().then(()=>sendTest('PASS')).catch(e=>sendTest('FAIL '+e.message+' '+e.stack)).finally(()=>sendTest('QUIT'))
})()
