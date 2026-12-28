  // WKWebView re-enters this test on reload. The host uses a test-only language override.
  if(uiChoice==='en'){
    set('#prompt','Nova conversa')
    a('settings')
    set('#uiLanguage','pt')
    a('submit')
    await wait(()=>$('#err')?.textContent.includes('draft'))
    if($('#prompt').value!=='Nova conversa')throw Error('Draft lost')
    a('close')
    await prefs({saveDrafts:true})
    for(const command of ['search','trash','folder','copy','move','test','build','pesquisar','testar','compilar']){
      set('#prompt',' /'+command+' example')
      await smartFlush()
      if((await rpc('smartResume')).drafts.length)throw Error('Restored a command '+command)
    }
    set('#prompt','A draft to keep')
    a('settings')
    set('#uiLanguage','pt')
    a('submit')
    await sleep(9000)
    throw Error('Language was not applied')
  }
  if(uiChoice!=='pt'||document.documentElement.lang!=='pt-PT'||$('#welcome h1').innerText!=='Como te posso ajudar?')throw Error('Portuguese not restored')
  a('settings')
  if($('#prompt').value!=='A draft to keep')throw Error('Saved draft lost')
  if($('#uiLanguage').value!=='pt')throw Error('Selection not retained')
  if((await rpc('init')).projects[0].name!=='Pessoal')throw Error('Default project label')
