  // Live English reply followed by a declined search. The query stays on this device.
  set('#prompt','What is the capital of Portugal? Answer in one full sentence.')
  a('send');await wait(()=>busy)
  await wait(()=>!busy,120000)
  const answer=turns.at(-1)?.text||''
  if(!/Lisbon/i.test(answer)||!/\b(the|is|of)\b/i.test(answer))throw Error(answer)
  a('new');await wait(()=>!cid)
  a('tools');a('pickWeb')
  set('#prompt','Nova conversa')
  a('send')
  await wait(()=>modal.open&&busy?.proposal?.kind==='web_search')
  const proposal=modal.innerText
  if(!/search/i.test(proposal)||!proposal.includes('Nova conversa')||/pesquisa|Autorizar/i.test(proposal))
    throw Error('Search confirmation '+proposal)
  a('decline')
  await wait(()=>!busy)
  if(turns.at(-1).meta.sources||!turns.at(-1).text.includes('declined'))throw Error('Declined search')
