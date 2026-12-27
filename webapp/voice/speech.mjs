import * as ort from './ort.wasm.min.mjs';
import { phonemize, normalizeText } from './uz-frontend.mjs';

ort.env.wasm.numThreads=1;
ort.env.wasm.wasmPaths=new URL('./',import.meta.url).href;
const files={
  uz:['https://huggingface.co/ali10x/ovoz-tts-v1/resolve/6db443b3c1984bcdf5a8f026af08c02c19206851/ovoz-tts-v1.onnx','5dda4e4d24a0079c1c0fc4a0800e7ee87bffdfeb1cbb394a75830224f7806574'],
  ru:['https://huggingface.co/Xenova/mms-tts-rus/resolve/4eae20fc9e3442ec4ad1254d7f703a8cbbbab692/onnx/model_quantized.onnx','6b5f850706ef7460501934c79f68f9af467776fff599bb07b6d9a6d3caa3f1f2']
};
let model,vocab;
async function load(lang){
  const [url,hash]=files[lang];
  let cache,hit
  try{cache=await caches.open('sado-tts-v1');hit=await cache.match(url)}catch{}
  const response=hit||await fetch(url);
  if(!response.ok)throw Error('Model HTTP '+response.status);
  const buf=await response.arrayBuffer();
  const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',buf)),n=>n.toString(16).padStart(2,'0')).join('');
  if(digest!==hash){
    try{await cache?.delete(url)}catch{}
    throw Error('Model fayli to‘liq yuklanmadi. Qaytadan urinib ko‘ring.')
  }
  if(!hit)try{await cache?.put(url,new Response(buf))}catch{}
  if(lang==='ru')vocab=await (await fetch('./vocab.json')).json();
  return await ort.InferenceSession.create(new Uint8Array(buf),{executionProviders:['wasm']});
}
const int64=arr=>new ort.Tensor('int64',BigInt64Array.from(arr,BigInt),[1,arr.length]);
const float=n=>new ort.Tensor('float32',Float32Array.of(n),[1]);
import {prepareUz,prepareRu} from './prepare.mjs'
import {splitText} from '../audio.mjs'
function feed(lang,sentence,speed,shift,range){
  if(lang==='uz'){
    const {ids,stress}=phonemize(sentence);
    if(ids.length>512||!ids.length)throw Error('length');
    return {tokens:int64(ids),stress:int64(stress),voice:new ort.Tensor('int64',BigInt64Array.of(0n),[1]),speed:float(speed),pitch_shift:float(shift),pitch_range:float(range)};
  }
  const text=prepareRu(sentence);
  if(!text)return null;
  if(text.length>300)throw Error('length');
  const ids=[0];
  for(const ch of text)ids.push(vocab[ch],0);
  return {input_ids:int64(ids),attention_mask:int64(ids.map(()=>1))};
}
function wav(parts,rate,speed){
  const gap=Math.round(rate*.18);
  const length=parts.reduce((sum,p)=>sum+p.length,0)+gap*(parts.length-1);
  if(!parts.length||length<100||length>rate*90)throw Error('Invalid audio');
  const input=new Float32Array(length);
  let offset=0,peak=0;
  for(const part of parts){
    // Small fades suppress clicks at waveform boundaries without clipping syllables.
    const fade=Math.min(Math.round(rate*.005),Math.floor(part.length/2))
    for(let i=0;i<part.length;i++){
      const x=part[i]*Math.min(1,i/Math.max(fade,1),(part.length-1-i)/Math.max(fade,1))
      input[offset+i]=x
      peak=Math.max(peak,Math.abs(x))
    }
    offset+=part.length+gap;
  }
  if(!Number.isFinite(peak)||peak<0.001)throw Error('No signal');
  const frames=Math.floor(length/speed),buf=new ArrayBuffer(44+2*frames);
  const out=new DataView(buf);
  function label(at,str){for(let i=0;i<str.length;i++)out.setUint8(at+i,str.charCodeAt(i))}
  const put=(i,x)=>out.setUint32(i,x,true);
  label(0,'RIFF');put(4,36+2*frames);label(8,'WAVEfmt ');put(16,16);
  out.setUint16(20,1,true);out.setUint16(22,1,true);put(24,rate);put(28,rate*2);
  out.setUint16(32,2,true);out.setUint16(34,16,true);label(36,'data');put(40,2*frames);
  for(let i=0;i<frames;i++){
    const j=i*speed,k=Math.floor(j),x=input[k]+((input[k+1]??input[k])-input[k])*(j-k);
    out.setInt16(44+2*i,Math.round(x*31200/peak),true);
  }
  return buf;
}
self.onmessage=async ({data:{lang,text,speed,shift=0,range=1}})=>{
  try{
    model??=await load(lang);
    postMessage({progress:true});
    const parts=[];
    const normalized=lang==='uz'?normalizeText(prepareUz(text)):text
    const sentences=lang==='uz'?splitText(normalized,210):splitText(text,120).flatMap(s=>splitText(prepareRu(s),220))
    for(const [index,sentence] of sentences.entries()){
      postMessage({progress:'Ovoz yaratilmoqda · '+(index+1)+' / '+sentences.length})
      if(!/[\p{L}\d]/u.test(sentence))continue;
      const inputs=feed(lang,sentence,speed,Math.max(-.09,Math.min(.09,shift)),Math.max(.75,Math.min(1.35,range)));
      if(!inputs)continue;
      try{
        const output=await model.run(inputs,[lang==='uz'?'audio':'waveform'])
        const tensor=output.audio||output.waveform
        try{parts.push(tensor.data.slice())}finally{tensor.dispose()}
      }finally{for(const input of Object.values(inputs))input.dispose()}
    }
    const audio=wav(parts,lang==='uz'?24000:16000,lang==='uz'?1:speed);
    postMessage({audio},[audio]);
  }catch(error){postMessage({error:error.message})}
};
