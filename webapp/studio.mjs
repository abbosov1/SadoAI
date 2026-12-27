import {levelVoice} from './narration.mjs'
// Bound memory on long books by joining PCM data as Blob slices.
export function passages(text,limit=200){
  const batches=[]
  let line=''
  for(const part of text.trim().split(/\s+/u)){
    if(part.length>limit)throw Error('Juda uzun so‘zni qisqartiring.')
    if(!part)continue
    if(line && (line.length+part.length+1>limit||line.length>limit*.68&&/[.!?…]$/u.test(line))){
      batches.push(line)
      line=''
    }
    line+=line?' '+part:part
  }
  if(line)batches.push(line)
  return batches
}
export function waveHeader(frames,rate){
  const a=new DataView(new ArrayBuffer(44))
  function tag(p,t){[...t].forEach((c,i)=>a.setUint8(p+i,c.charCodeAt(0)))}
  const u=(p,n)=>a.setUint32(p,n,true)
  tag(0,'RIFF');u(4,36+frames*2);tag(8,'WAVEfmt ');u(16,16)
  a.setUint16(20,1,true);a.setUint16(22,1,true);u(24,rate);u(28,rate*2)
  a.setUint16(32,2,true);a.setUint16(34,16,true);tag(36,'data');u(40,frames*2)
  return a.buffer
}
export function encodeWav(samples,rate=22050){
  const pcm=new Int16Array(samples.length)
  let peak=0
  for(const x of samples)peak=Math.max(peak,Math.abs(x))
  if(!Number.isFinite(peak)||peak<1e-4)throw Error('Ovoz aniqlanmadi.')
  for(let j=0;j<pcm.length;j++)pcm[j]=Math.round(samples[j]*30000/peak)
  return new Blob([waveHeader(samples.length,rate),pcm],{type:'audio/wav'})
}
export async function decodeMono(blob,rate=22050){
  const context=new (globalThis.OfflineAudioContext||globalThis.webkitOfflineAudioContext)(1,1,rate)
  const decoded=await context.decodeAudioData(await blob.arrayBuffer())
  const a=decoded.getChannelData(0).slice()
  if(decoded.numberOfChannels>1){
    for(let i=0;i<a.length;i++)a[i]/=decoded.numberOfChannels
    for(let j=1;j<decoded.numberOfChannels;j++){
      const b=decoded.getChannelData(j)
      for(let i=0;i<a.length;i++)a[i]+=b[i]/decoded.numberOfChannels
    }
  }
  return a
}
export async function combine(blobs,plan){
  if(!blobs.length)throw Error('Ovoz hosil bo‘lmadi.')
  if(!plan&&blobs.length===1)return blobs[0]
  let samples=0
  const parts=[]
  for(const [index,blob] of blobs.entries()){
    const raw=await decodeMono(blob,24000)
    const a=plan?levelVoice(raw):raw,pcm=new Int16Array(a.length)
    for(let j=0;j<a.length;j++)pcm[j]=Math.round(Math.max(-1,Math.min(1,a[j]))*32767)
    if(samples){
      const gap=plan?Math.round(plan[index-1].pause*24000):4800
      parts.push(new Int16Array(gap));samples+=gap
    }
    parts.push(pcm);samples+=a.length
    if(samples>24000*1800)throw Error('30 daqiqadan uzun ovozni qismlarga ajrating.')
  }
  return new Blob([waveHeader(samples,24000),...parts],{type:'audio/wav'})
}
