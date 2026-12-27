// OpenVoice V2 tone transfer, MIT. Never store speaker samples or embeddings.
import * as ort from './voice/ort.wasm.min.mjs'
ort.env.wasm.wasmPaths=new URL('./voice/',import.meta.url).href
ort.env.wasm.numThreads=1
const root='https://huggingface.co/Miyauel/openvoice-v2-onnx/resolve/c09fab220395c805cd5f4c785e2716a0d7243995/'
const msg=progress=>postMessage({progress})
async function load(name,digest){
  const url=root+'tone_'+name+'.onnx'
  let cache,res
  try{cache=await caches.open('sado-tone-v1');res=await cache.match(url)}catch{}
  const response=res||await fetch(url)
  if(!response.ok)throw Error('OpenVoice '+name+' HTTP '+response.status)
  const bytes=await response.arrayBuffer()
  const actual=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),x=>x.toString(16).padStart(2,'0')).join('')
  if(actual!==digest){await cache?.delete(url);throw Error('OpenVoice modeli to‘liq yuklanmadi.')}
  if(!res)try{await cache?.put(url,new Response(bytes))}catch{}
  return ort.InferenceSession.create(new Uint8Array(bytes),{executionProviders:['wasm']})
}
const size=1024,hop=256
const hann=Float64Array.from({length:size},(_,i)=>.5-.5*Math.cos(2*Math.PI*i/size))
const cos=Float64Array.from({length:512},(_,i)=>Math.cos(2*Math.PI*i/size))
const sin=Float64Array.from({length:512},(_,i)=>Math.sin(2*Math.PI*i/size))
function fft(re,im,inverse=false){
  for(let i=1,j=0;i<size;i++){
    let bit=size/2
    for(;j&bit;bit>>=1)j^=bit
    j^=bit
    if(i<j){
      const a=re[i],b=im[i]
      re[i]=re[j];im[i]=im[j]
      re[j]=a;im[j]=b
    }
  }
  for(let width=2;width<=size;width*=2){
    for(let start=0;start<size;start+=width){
      for(let i=start;i<start+width/2;i++){
        const j=i+width/2,k=(i-start)*size/width
        const c=cos[k],s=inverse?sin[k]:-sin[k]
        const x=re[j]*c-im[j]*s,y=re[j]*s+im[j]*c
        re[j]=re[i]-x;im[j]=im[i]-y
        re[i]+=x;im[i]+=y
      }
    }
  }
}
function spec(samples,transpose=false){
  const frames=Math.floor(samples.length/hop)
  if(frames<10||frames>2600)throw Error('Ovoz bo‘lagi uzunligini tekshiring.')
  const data=new Float32Array(513*frames)
  const re=new Float64Array(size),im=new Float64Array(size)
  for(let j=0;j<frames;j++){
    for(let i=0;i<size;i++){
      const n=Math.abs(j*hop-384+i)
      re[i]=samples[n<samples.length?n:2*samples.length-2-n]*hann[i]
    }
    im.fill(0);fft(re,im)
    for(let k=0;k<513;k++)data[transpose?k*frames+j:j*513+k]=Math.sqrt(re[k]*re[k]+im[k]*im[k]+1e-6)
  }
  return new ort.Tensor('float32',data,transpose?[1,513,frames]:[1,frames,513])
}
let encoder,converter
async function predict(session,inputs){
  const feed=Object.fromEntries(session.inputNames.map((key,i)=>[key,inputs[i]]))
  const result=await session.run(feed)
  return result[session.outputNames[0]]
}
async function voice(a){
  const x=spec(a)
  try{return await predict(encoder,[x])}finally{x.dispose()}
}
async function change({source,reference}){
  msg('Ovoz tembri · OpenVoice 1/2')
  encoder??=await load('encoder','48792fdb95ee11599bdf4d3651373a049f2663ee53596027527ffcc6ba3e030f')
  msg('Ovoz tembri · OpenVoice 2/2 · 128 MB')
  converter??=await load('converter','8d03607f8657844f42fed754a2b1488313acf3a33af071ce2413c53f79bf5f6f')
  msg('Ovoz tembri moslanmoqda…')
  const ref=await voice(reference),src=await voice(source),x=spec(source,true)
  const length=new ort.Tensor('int64',BigInt64Array.of(BigInt(x.dims[2])),[1])
  const tau=new ort.Tensor('float32',Float32Array.of(.15),[1])
  try{
    const y=await predict(converter,[x,length,src,ref,tau])
    const result=y.data.slice()
    y.dispose()
    return result
  }finally{for(const t of [src,ref,x,length,tau])t.dispose()}
}
self.onmessage=async({data})=>{
  try{const result=await change(data);postMessage({result},[result.buffer])}
  catch(err){postMessage({error:'OpenVoice · '+err.message})}
}
