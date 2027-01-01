import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'

test('Actual ASR file handler, window pipeline, worker orchestration and WER accounting with synthetic stubs',async()=>{
  const elements=new Map()
  function element(){
    return {value:'',textContent:'',dataset:{},hidden:false,disabled:false,checked:false,
      addEventListener(){},dispatchEvent(){},pause(){},replaceChildren(){},append(){},focus(){},
      click(){return this.onclick?.()}}
  }
  const el=id=>{if(!elements.has(id))elements.set(id,element());return elements.get(id)}
  globalThis.document={getElementById:el,querySelectorAll:()=>[],createElement:element}
  globalThis.window={addEventListener(){},removeEventListener(){}}
  globalThis.matchMedia=()=>({matches:false})
  el('audioLang').value='uz';el('uzModel').value='ovoz';el('normalize').checked=true
  el('condition').value='quiet'
  let replies=[],saved=[]
  globalThis.__werFixture={save:(name,contents)=>saved.push({name,contents})}
  globalThis.OfflineAudioContext=class {
    async decodeAudioData(){
      const wave=new Float32Array(16000).map((_,i)=>.2*Math.sin(i*.22))
      return {duration:1,numberOfChannels:1,getChannelData:()=>wave}
    }
  }
  globalThis.Worker=class {
    postMessage(){
      const reply=replies.shift()
      assert.ok(reply,'expected a planned worker reply')
      if(reply==='pending')return
      queueMicrotask(()=>this.onmessage?.({data:reply}))
    }
    terminate(){}
  }
  // Load exact handler source with real engine/stream/audio/quality, replacing
  // only unrelated native/reader/glossary, export and browser-download modules.
  let src=await readFile(new URL('./webapp/transcribe.js',import.meta.url),'utf8')
  src=src.replace(/^import .* from '\.\/native\.mjs'$/m,'const localMode=false, localRequest=()=>{}, installNative=()=>{}')
    .replace(/^import .* from '\.\/tools\.js'$/m,'const {save}=globalThis.__werFixture')
    .replace(/^import .* from '\.\/documents\.mjs'$/m,'const installReader=()=>{}')
    .replace(/^import .* from '\.\/words\.mjs'$/m,"const installGlossary=()=>{}, spokenTerms=()=>[], learnContext=()=>''")
    .replace(/from '\.\/(.*?)'/g,(_,path)=>"from '"+new URL('./webapp/'+path,import.meta.url).href+"'")
  await import('data:text/javascript;base64,'+Buffer.from(src).toString('base64'))
  const text='Ertaga soat sakkizda Samarqandga boraman'
  const state=()=>el('recognizedBy').dataset.outcome
  const select=()=>el('clip').onchange({target:{files:[new Blob(['synthetic'])]}})
  const run=reply=>{replies.push(reply);return el('transcribe').onclick()}
  const score=(reference=text)=>{el('gold').value=reference;el('qualityRun').onclick();return el('qualityScore').textContent}
  const csv=()=>{el('qualityCSV').onclick();return saved.at(-1).contents}
  const speech={result:{text,chunks:[{text,timestamp:[0,1]}]}}
  const empty={result:{text:'',chunks:[]}}
  select();await run(speech)
  assert.equal(state(),'completed')
  assert.equal(el('subtitles').hidden,false)
  assert.match(score(),/WER 0.00%/)
  assert.match(csv(),/quiet,true,1,5,0,0,0,0,0.000000/)
  const firstCSV=csv()
  assert.match(el('aggregate').textContent,/1 ta baholangan tanish urinishi/)
  assert.match(score(),/WER 0.00%/)
  assert.equal(csv(),firstCSV) // Same result: the previous score is replaced.
  await run({error:'technical failure after speech'})
  assert.equal(state(),'failed')
  assert.match(el('recognizedBy').textContent,/oldingi natija/)
  assert.equal(el('script').value,text)
  assert.equal(el('subtitles').hidden,true)
  assert.equal(el('subtitles').onclick,null)
  assert.match(score(),/yakunlanmagan/)
  assert.equal(csv(),firstCSV)
  const previousPending=run('pending')
  assert.equal(state(),'running')
  for(let i=0;replies.length&&i<1000;i++)await new Promise(resolve=>setImmediate(resolve))
  assert.equal(replies.length,0)
  el('stopUz').onclick();await previousPending
  assert.equal(state(),'cancelled')
  assert.equal(el('script').value,text)
  assert.equal(el('subtitles').hidden,true)
  assert.match(score(),/yakunlanmagan/)
  assert.equal(csv(),firstCSV)
  // Same-file rerun keeps reference and visibly marks previous result.
  await run(empty)
  assert.equal(state(),'completed-empty')
  assert.equal(el('script').value,'')
  assert.equal(el('gold').value,text)
  assert.equal(el('comparePrev').hidden,false)
  assert.equal(el('previousText').textContent,text)
  assert.equal(el('subtitles').hidden,true);assert.equal(el('subtitles').onclick,null)
  assert.equal(el('editSrt').hidden,true)
  const zeroRef=score('')
  assert.match(zeroRef,/WER hisoblanmaydi/)
  assert.match(csv(),/quiet,true,1,5,0,0,0,0,0.000000/)
  el('script').value=text;el('script').oninput()
  assert.match(score(),/WER 100.00%/)
  const paired=csv()
  assert.match(el('aggregate').textContent,/2 ta baholangan tanish urinishi/)
  assert.match(paired,/quiet,true,2,10,5,0,5,0,0.500000/)
  // Failure and cancellation do not add previous prediction to model totals.
  await run({error:'synthetic model failure'})
  assert.equal(state(),'failed')
  assert.match(el('recognizedBy').textContent,/oldingi natija/)
  assert.match(score(),/yakunlanmagan/)
  assert.equal(csv(),paired)
  const pending=run('pending')
  assert.equal(state(),'running')
  assert.match(score(),/yakunlanmagan/)
  // Wait for async blob decoding and worker registration.
  for(let i=0;replies.length&&i<1000;i++)await new Promise(resolve=>setImmediate(resolve))
  assert.equal(replies.length,0)
  el('stopUz').onclick()
  await pending
  assert.equal(state(),'cancelled')
  assert.match(score(),/yakunlanmagan/)
  assert.equal(csv(),paired)
  // Malformed protocol is a technical error, not a completed miss.
  await run({result:{}})
  assert.equal(state(),'failed')
  assert.equal(csv(),paired)
  select()
  assert.equal(state(),'idle')
  assert.equal(el('recognizedBy').textContent,'')
  await run(empty)
  assert.equal(state(),'completed-empty')
  assert.match(score(),/WER 100.00%/)
  assert.match(csv(),/quiet,true,3,15,10,0,10,0,0.666667/)
  el('resetStats').onclick()
  assert.equal(el('qualityCSV').disabled,true)
  assert.equal(el('aggregate').textContent,'')
  assert.equal(replies.length,0)
  delete globalThis.__werFixture
})
