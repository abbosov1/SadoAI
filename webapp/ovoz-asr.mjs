import * as ort from './voice/ort.wasm.min.mjs'
import {suppressNoise} from './denoise.mjs'
import {audible} from './audio.mjs'
import {decodeCTC,captions} from './ctc.mjs'
import {windows} from './stream.mjs'

const root='https://huggingface.co/ali10x/ovoz-stt-v1-220m/resolve/2296a867195b541cb369fcd71593b19cf5879f29/onnx/'
const checksums={
  'tokens.json':'5d1556216349acc3740be43200329f1cb18a9b0a157263b5bfd6db82ec8e7e0c',
  'features.onnx':'fe71ae019464c489959362abd8212cb99b2f4fb64fd013c25ce01c1ac56bec45',
  'ctc.int8.onnx':'5b655fbea48b2bd7179baa28cca8bff76572d347d38b2ea194e595fda5d537f4'
}
const msg=progress=>postMessage({progress})
ort.env.wasm.numThreads=1
ort.env.wasm.wasmPaths=new URL('./voice/',import.meta.url).href
async function asset(name){
  const url=root+name
  let cache,cached
  try{cache=await caches.open('sado-ovoz-asr-v1');cached=await cache.match(url)}catch{}
  for(let i=0;i<2;i++){
    const response=cached||await fetch(url,{cache:i?'reload':'default'})
    if(!response.ok)throw Error('Ovoz STT HTTP '+response.status+'. Tarmoqni tekshiring yoki Whisper’ni tanlang.')
    const data=await response.arrayBuffer()
    const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),v=>v.toString(16).padStart(2,'0')).join('')
    if(digest===checksums[name]){
      if(!cached)try{await cache?.put(url,new Response(data))}catch{}
      return new Uint8Array(data)
    }
    cached=null
    try{await cache?.delete(url)}catch{}
  }
  throw Error('Model fayli to‘liq yuklanmadi. Internetni tekshiring.')
}
async function load(){
  msg('Ovoz STT · 220M · birinchi yuklash 235 MB')
  const tokens=JSON.parse(new TextDecoder().decode(await asset('tokens.json')))
  const create=async name=>ort.InferenceSession.create(await asset(name),{executionProviders:['wasm']})
  const features=await create('features.onnx')
  let model
  try{model=await create('ctc.int8.onnx')}catch(e){await features.release();throw e}
  return async (samples,terms,start)=>{
    const seconds=samples.length/16000
    // Pad only clips shorter than the feature extractor's minimum input.
    const pcm=samples.length>=8000?samples:new Float32Array(8000)
    if(pcm!==samples)pcm.set(samples)
    const audio=new ort.Tensor('float32',pcm,[1,pcm.length])
    let input,output
    try{
      input=await features.run({audio})
      output=await model.run({features:input.features,feature_lengths:input.length})
      const frames=Number(output.encoded_lengths.data[0])
      const {alignment}=decodeCTC(output.log_probs.data,frames,tokens,terms)
      return captions(alignment,frames,seconds,start)
    }finally{
      audio.dispose()
      for(const obj of [input,output])for(const value of Object.values(obj||{}))value.dispose()
    }
  }
}
let run
self.onmessage=async ({data})=>{
  try{
    run??=await load()
    const a=data.denoise?suppressNoise(data.arr):data.arr
    const terms=[data.context,...(data.terms||[])].filter(Boolean)
    const chunks=[]
    for(const [start,end] of windows(a,16000,22)){
      const clip=a.subarray(start,end)
      if(!audible(clip))continue
      msg('Ovoz STT · '+Math.ceil(end/16000)+' / '+Math.ceil(a.length/16000)+' s')
      chunks.push(...await run(clip,terms,start/16000))
    }
    postMessage({result:{chunks,text:chunks.map(x=>x.text).join(' ')}})
  }catch(e){postMessage({error:e.message||String(e)})}
}
