import {suppressNoise} from './denoise.mjs'
import {audible} from './audio.mjs'
const msg=progress=>postMessage({progress})
self.onmessage=async ({data})=>{
 try{postMessage({result:await uzTranscribe(data.denoise?suppressNoise(data.arr):data.arr,data.context)})}
 catch(e){postMessage({error:e.message||String(e)})}
}

// The Uzbek checkpoint uses the same 80-bin Whisper frontend as tiny.
let uzModel
async function uzLoad(){
 const base='https://huggingface.co/Saidakbar01/whisper-small-uz-onnx-int8/resolve/d8ab3225988d96624770de6912962c4a57f66339/'
 const ort=await import('./voice/ort.wasm.min.mjs')
 ort.env.wasm.wasmPaths=new URL('./voice/',location.href).href
 ort.env.wasm.numThreads=1
 const {WhisperFeatureExtractor}=await import('./transformers.min.js')
 const extractor=new WhisperFeatureExtractor({chunk_length:30,feature_size:80,hop_length:160,n_fft:400,n_samples:480000,nb_max_frames:3000,padding_side:'right',padding_value:0,sampling_rate:16000})
 async function load(name,hash){
  const url=base+name
  let cache
  try{cache=await caches.open('sado-uz-whisper-v1')}catch{}
  let cached
  try{cached=await cache?.match(url)}catch{}
  const res=cached||await fetch(url)
  if(!res.ok)throw Error(name+' · '+res.status)
  const bytes=await res.arrayBuffer()
  const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),x=>x.toString(16).padStart(2,'0')).join('')
  if(digest!==hash){await cache?.delete(url);throw Error('Model fayli to‘liq yuklanmadi. Qaytadan urinib ko‘ring.')}
  try{if(!cached)await cache?.put(url,new Response(bytes))}catch{}
  return bytes
 }
 const session=async (name,hash)=>ort.InferenceSession.create(new Uint8Array(await load(name+'_model_quantized.onnx',hash)),{executionProviders:['wasm']})
 const decoder=new TextDecoder()
 const vocab=JSON.parse(decoder.decode(await load('vocab.json','8f680bba319e01a653d2e8a5dbc17a9157179e0576e6ce74ce0c06356c6e24f9')))
 const byId=[]
 for(const [piece,id] of Object.entries(vocab))byId[id]=piece
 // Reverse byte-level BPE before decoding complete UTF-8 sequences.
 const bytes=new Uint8Array(512)
 for(let b=0,next=256;b<256;b++){
  const direct=b>=33&&b<=126||b>=161&&b<=172||b>=174
  bytes[direct?b:next++]=b
 }
 msg('O‘zbekcha Whisper · 1/2 · 92 MB')
 const enc=await session('encoder','4acb3be1f81c8a065e41a4c930c49ae0631d214c479192372f635c5e00be5c0a')
 msg('O‘zbekcha Whisper · 2/2 · 195 MB')
 let dec
 try{dec=await session('decoder','466a3932afa45b6fe4ce9c206df5379b9a2d287dd77b147f3e3fb270d75545c4')}
 catch(e){await enc.release();throw e}
 // Encode a short user-provided context using byte-level vocabulary pieces.
 // Prefix tokens guide generation but are never included in output or metrics.
 const encoded=[]
 for(let i=0;i<bytes.length;i++)if(bytes[i]||i===256)encoded[bytes[i]]=String.fromCharCode(i)
 function hints(value){
   const input=Array.from(new TextEncoder().encode(' '+value.trim()),b=>encoded[b]).join('')
   const prompt=[]
   for(let start=0;start<input.length&&prompt.length<48;){
     let end=Math.min(input.length,start+32)
     while(end>start&&vocab[input.slice(start,end)]===undefined)end--
     if(end===start)break
     prompt.push(vocab[input.slice(start,end)])
     start=end
   }
   return prompt.length?[50361,...prompt]:[]
 }
 return async (samples,context)=>{
  const {input_features:f}=await extractor(samples)
  msg('Nutq tahlil qilinmoqda. Brauzerda bir necha daqiqa ketishi mumkin.')
  const state=(await enc.run({input_features:new ort.Tensor('float32',f.data,f.dims)}))[enc.outputNames[0]]
  // Start of transcript, Uzbek, transcribe, no token timestamps.
  try{
  const ids=[...(context?hints(context):[]),50258,50337,50359,50363]
  const prefix=ids.length
  for(let i=0;i<Math.min(120,Math.ceil(samples.length/2000)+12);i++){
   const input_ids=new ort.Tensor('int64',BigInt64Array.from(ids,BigInt),[1,ids.length])
   const {logits}=await dec.run({input_ids,encoder_hidden_states:state},['logits'])
   const row=logits.data.subarray(-logits.dims.at(-1))
   let best=0
   for(let j=1;j<=50257;j++)if(row[j]>row[best])best=j
   logits.dispose()
   if(best===50257)break
   ids.push(best)
   msg('O‘zbekcha nutq · '+(i+1)+' ta token o‘qildi')
   if(ids.length>=prefix+8&&ids.slice(-4).join()===ids.slice(-8,-4).join()){ids.splice(-4);break}
  }
  const str=ids.slice(prefix).map(i=>byId[i]).join('')
  return decoder.decode(Uint8Array.from(str,ch=>bytes[ch.charCodeAt(0)])).trim()
  }finally{state.dispose()}
 }
}
async function uzTranscribe(arr,context){
 uzModel??=await uzLoad()
 const chunks=[]
 for(let start=0,end;start<arr.length;start=end){
  end=arr.length
  // Split longer audio at a low-energy 100 ms window in seconds 10–15.
  if(end-start>16*16000){
   let min=Infinity
   for(let i=start+160000;i<start+240000;i+=1600){
    let energy=0
    for(let j=i;j<i+1600;j++)energy+=arr[j]*arr[j]
    if(energy<=min){min=energy;end=i+800}
   }
  }
  const samples=arr.subarray(start,end)
  if(!audible(samples))continue
  msg('O‘zbekcha nutq tanilmoqda · '+Math.ceil(end/16000)+' / '+Math.ceil(arr.length/16000)+' s')
  // Give a clipped first word room before the speech starts. Timings always
  // refer to the original signal, not to the padded model input.
  const clip=new Float32Array(samples.length+32000)
  clip.set(samples,16000)
  const text=await uzModel(clip,context)
  if(text)chunks.push({timestamp:[start/16000,end/16000],text})
 }
 return {chunks,text:chunks.map(c=>c.text).join(' ')}
}
