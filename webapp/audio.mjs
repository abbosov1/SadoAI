// Decode in an offline context to avoid microphone/output permission prompts.
// Return a bounded, DC-free 16 kHz signal. Fall back to the loudest channel
// when phase inversion would erase speech in the mono mix.
export function mono(buffer) {
  const {sampleRate, numberOfChannels:channels, length}=buffer
  if(sampleRate!==16000 || !length || channels<1 || channels>8 || length>180*16000)
    throw Error('180 soniyagacha audio tanlang.')
  const out=new Float32Array(length)
  let loudest=0, chosen, mean=0
  for(let c=0;c<channels;c++){
    const x=buffer.getChannelData(c)
    let sum=0, squares=0
    for(let i=0;i<length;i++){
      if(!Number.isFinite(x[i])) throw Error('Audio buzilgan.')
      sum+=x[i]; squares+=x[i]*x[i]
      out[i]+=x[i]/channels
    }
    const dc=sum/length, power=squares/length-dc*dc
    if(power>loudest){loudest=power; chosen=x; mean=dc}
  }
  if(loudest<1e-10) throw Error('Ovoz eshitilmadi. Mikrofonga yaqinroq gapiring.')
  let dc=out.reduce((a,b)=>a+b,0)/length, power=0
  for(let i=0;i<length;i++){out[i]-=dc;power+=out[i]*out[i]}
  if(power/length<loudest*.05){
    for(let i=0;i<length;i++)out[i]=chosen[i]-mean
  }
  let peak=0
  for(const x of out) peak=Math.max(peak,Math.abs(x))
  const gain=Math.min(12,.93/Math.max(.00001,peak))
  for(let i=0;i<length;i++)out[i]*=gain
  if(!audible(out))throw Error('Ovoz eshitilmadi. Yozuvni tekshiring.')
  return out
}

export function audible(samples){
  // Require sustained energy so a single click cannot trigger a model download.
  let count=0
  for(const x of samples)if(Math.abs(x)>.003 && ++count>=80)return true
  return false
}

export async function decodeAudio(blob){
  if(!blob?.size || blob.size>40*1024*1024)throw Error('Bo‘sh bo‘lmagan, 40 MB gacha fayl tanlang.')
  let buffer
  try{
    const Offline=globalThis.OfflineAudioContext || globalThis.webkitOfflineAudioContext
    const context=new Offline(1,1,16000)
    buffer=await context.decodeAudioData(await blob.arrayBuffer())
  }catch{ throw Error('Ovoz yo‘lagi ochilmadi. WAV yoki MP3 faylini sinang.') }
  return mono(buffer)
}

function time(ms){
  return new Date(ms).toISOString().slice(11,23).replace('.',',')
}

export function subtitles(result,seconds){
  const duration=Math.round(seconds*1000)
  if(!(duration>0 && duration<=1800000))throw Error('Audio davomiyligini tekshiring.')
  const clean=text=>String(text||'').replace(/\s+/gu,' ').trim()
  const rows=(result.chunks||[]).filter(r=>clean(r.text))
  const blocks=[]
  let previous=0
  for(const [i,row] of rows.entries()){
    const [a,b]=row.timestamp||[]
    const start=Math.max(previous,Number.isFinite(a)?Math.round(a*1000):previous)
    const next=rows[i+1]?.timestamp?.[0]
    const stop=Number.isFinite(b)?b:Number.isFinite(next)?next:seconds
    const end=Math.min(duration,Math.round(stop*1000))
    if(start>=end || (i+1<rows.length && end>=duration)){
      // Invalid intervals should never drop recognized words from the export.
      blocks.length=0
      break
    }
    blocks.push([i+1,time(start)+' --> '+time(end),clean(row.text)].join('\n'))
    previous=end
  }
  if(!blocks.length){
    const text=clean(result.text)||rows.map(r=>clean(r.text)).join(' ')
    if(!text)throw Error('Nutq topilmadi.')
    blocks.push(['1',time(0)+' --> '+time(duration),text].join('\n'))
  }
  return blocks.join('\n\n')+'\n'
}

export function splitText(text,limit=220){
  const parts=[]
  for(const phrase of text.trim().split(/(?<=[.!?…])\s+|\n+/u)){
    let line=''
    for(const word of phrase.split(/\s+/u).filter(Boolean)){
      if(word.length>limit)throw Error('Juda uzun so‘zni qisqartiring.')
      const next=line?line+' '+word:word
      if(next.length>limit){parts.push(line);line=word}
      else line=next
    }
    if(line)parts.push(line)
  }
  return parts
}
