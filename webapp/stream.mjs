import {audible,mono} from './audio.mjs'
// Read only the two browser-reported capture flags, not device metadata.
// Missing, inaccessible or non-boolean settings are unknown, never false.
export function captureReceipt(kind,stream){
  let settings
  try{settings=stream?.getAudioTracks()?.[0]?.getSettings?.()}catch{}
  function flag(key){
    try{const value=settings?.[key];return typeof value==='boolean'?value:null}catch{return null}
  }
  return {kind,noiseSuppression:flag('noiseSuppression'),echoCancellation:flag('echoCancellation')}
}
export function captureLabel(receipt,filter){
  const names={upload:'Yuklangan audio',builtin:'Ichki namuna',recorded:'Mikrofon yozuvi',live:'Mahalliy jonli mikrofon',service:'Brauzer diktovka xizmati'}
  const mic=receipt.kind==='recorded'||receipt.kind==='live'
  const state=v=>v===true?'yoqilgan':v===false?'o‘chirilgan':'noma’lum'
  return names[receipt.kind]+' · Ilova filtri: '+(filter===null?'qo‘llanilmaydi':state(filter))+
    (mic?' · Brauzer bildirgan shovqin kamaytirish: '+state(receipt.noiseSuppression)+' · Aks-sado bekor qilish: '+state(receipt.echoCancellation)+' · Qurilma/OS ishlovi noma’lum.':
    ' · Dastlabki audio ishlovi noma’lum.')
}
// Decode a file once at 16 kHz, then normalize and recognize bounded windows.
// Choose low-energy boundaries and carry each offset into the original timeline.
export function windows(a,rate=16000,span=60){
  const ranges=[]
  for(let start=0,end;start<a.length;start=end){
    end=Math.min(a.length,start+span*rate)
    if(end<a.length){
      let min=Infinity
      for(let i=end-3*rate,limit=end;i+800<=limit;i+=800){
        let energy=0
        for(let j=i;j<i+800;j++)energy+=a[j]*a[j]
        if(energy<=min){min=energy;end=i+400}
      }
    }
    ranges.push([start,end])
  }
  return ranges
}
export function appendResult(out,result,start,seconds){
  const items=result.chunks?.filter(c=>c.text?.trim())||[]
  if(!items.length&&result.text?.trim())items.push({text:result.text.trim(),timestamp:[0,seconds]})
  const cues=[]
  let previous=Math.round(start*1000)
  for(const [i,c] of items.entries()){
    const [a,b]=c.timestamp||[]
    const from=Number.isFinite(a)?Math.max(0,Math.min(a,seconds)):seconds*i/items.length
    const to=Number.isFinite(b)?Math.min(b,seconds):items[i+1]?.timestamp?.[0]??seconds
    const timestamp=[start+from,start+Math.max(from,Math.min(seconds,to))]
    // Use the SRT export's millisecond precision and non-overlap rule.
    const begin=Math.max(previous,Math.round(timestamp[0]*1000))
    const end=Math.round(timestamp[1]*1000)
    if(!(end>begin)){
      // A bad timestamp (e.g. Whisper padding clamped both endpoints to zero)
      // must not discard the valid cue times from other recognition windows.
      // Keep every word from this window in one approximate, bounded cue.
      out.push({timestamp:[start,start+seconds],text:items.map(x=>x.text.trim()).join(' ')})
      return
    }
    cues.push({timestamp,text:c.text.trim()})
    previous=end
  }
  out.push(...cues)
}
function requireResult(result){
  if(!result||(result.text!=null&&typeof result.text!=='string')||(result.chunks!=null&&!Array.isArray(result.chunks))||!(typeof result.text==='string'||Array.isArray(result.chunks)))throw Error('Model natijasi yaroqsiz.')
  return result
}
export async function transcribeFile(blob,recognize,signal,progress){
  if(!blob.size||blob.size>250*1024*1024)throw Error('250 MB gacha fayl tanlang.')
  const Offline=globalThis.OfflineAudioContext||globalThis.webkitOfflineAudioContext
  const ctx=new Offline(1,1,16000)
  let decoded
  try{decoded=await ctx.decodeAudioData(await blob.arrayBuffer())}
  catch{throw Error('Brauzer audio yo‘lagini ocha olmadi. WAV yoki MP3 faylini sinang.')}
  signal.throwIfAborted()
  if(decoded.duration>1800||decoded.numberOfChannels>8)throw Error('30 daqiqagacha audio yoki video tanlang.')
  const track=decoded.getChannelData(0)
  const intervals=windows(track),chunks=[]
  for(const [i,[start,end]] of intervals.entries()){
    signal.throwIfAborted()
    let arr
    try{arr=mono({numberOfChannels:decoded.numberOfChannels,length:end-start,sampleRate:16000,
      getChannelData:n=>decoded.getChannelData(n).subarray(start,end)})}
    catch(e){if(e.message.startsWith('Ovoz eshitilmadi'))continue;throw e}
    const info=intervals.length>1?(i+1)+' / '+intervals.length+' · ':''
    const res=await recognize(arr,msg=>progress(info+msg))
    appendResult(chunks,requireResult(res),start/16000,(end-start)/16000)
  }
  return {result:{chunks,text:chunks.map(c=>c.text).join(' ')},seconds:decoded.duration}
}

// Streaming browser dictation is opt-in because the platform may use its own
// speech service. Local dictation below uses the same model as file input.
export function dictate(lang,signal,update,finish){
  return new Promise((resolve,reject)=>{
    const Speech=window.SpeechRecognition||window.webkitSpeechRecognition
    if(!Speech)return reject(Error('Bu brauzer tezkor diktovkani qo‘llamaydi. Mahalliy rejimni tanlang.'))
    const rec=new Speech()
    rec.lang={uz:'uz-UZ',ru:'ru-RU',en:'en-US'}[lang]
    rec.interimResults=true;rec.continuous=true
    let text=''
    const cancel=()=>rec.abort()
    finish.onclick=()=>rec.stop()
    const clean=()=>{finish.onclick=null;signal.removeEventListener('abort',cancel)}
    rec.onresult=e=>{
      text=Array.from(e.results,x=>x[0].transcript.trim()).filter(Boolean).join(' ')
      update(text)
    }
    rec.onerror=e=>{clean();reject(Error('Diktovka to‘xtadi ('+e.error+'). Mahalliy rejimni sinang.'))}
    rec.onend=()=>{clean();resolve(text)}
    signal.addEventListener('abort',cancel,{once:true})
    rec.start()
  })
}
export async function liveLocal(signal,recognize,update,finish,progress){
  const ctx=new AudioContext({sampleRate:16000})
  let stream,node,source,capture,ended=false,seconds=0,queue=Promise.resolve(),failure,queued=0
  let done
  const end=new Promise(resolve=>{done=resolve})
  const chunks=[]
  const stop=()=>{if(ended)return;ended=true;node?.port.postMessage('flush');stream?.getTracks().forEach(t=>t.stop());if(!node)done()}
  try{
    signal.throwIfAborted()
    await ctx.resume()
    await ctx.audioWorklet.addModule('./capture.mjs')
    stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,noiseSuppression:true,echoCancellation:true}})
    signal.throwIfAborted()
    capture=captureReceipt('live',stream)
    if(ctx.sampleRate!==16000)throw Error('16 kHz talab qilinadi. Fayl tanlang.')
    source=ctx.createMediaStreamSource(stream)
    node=new AudioWorkletNode(ctx,'sado-capture')
    node.port.onmessage=({data})=>{
      if(data===null){done();return}
      const start=seconds,duration=data.length/16000
      seconds+=duration
      if(seconds>=600)stop()
      if(!audible(data))return
      if(++queued>=12)stop()
      queue=queue.then(async()=>{
        signal.throwIfAborted()
        if(failure)return
        const result=await recognize(data,v=>progress('Jonli · '+Math.round(start)+' s · '+v))
        appendResult(chunks,requireResult(result),start,duration)
        update(chunks.map(c=>c.text).join(' '))
      }).catch(err=>{failure=err;stop()}).finally(()=>queued--)
    }
    node.onprocessorerror=()=>{failure=Error('Mikrofon uzildi.');stop();done()}
    source.connect(node);node.connect(ctx.destination)
    finish.onclick=stop
    stream.getAudioTracks()[0].onended=stop
    signal.addEventListener('abort',stop,{once:true})
    progress('Tinglayapman. Har 5 soniyada matn yangilanadi. Model tezligi qurilmaga bog‘liq.')
    await end
    progress('Oxirgi bo‘laklar tanilmoqda…')
    await queue
    if(failure)throw failure
    signal.throwIfAborted()
    return {seconds,capture,result:{chunks,text:chunks.map(c=>c.text).join(' ')}}
  }finally{
    signal.removeEventListener('abort',stop);finish.onclick=null
    stream?.getTracks().forEach(t=>t.stop());source?.disconnect();node?.disconnect()
    await ctx.close().catch(()=>{})
  }
}
