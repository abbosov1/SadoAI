import * as ort from './ort.wasm.min.mjs';
import { phonemize, splitSentences } from './uz-frontend.mjs';

ort.env.wasm.numThreads=1;
ort.env.wasm.wasmPaths=new URL('./',import.meta.url).href;
const files={
  uz:['https://huggingface.co/ali10x/ovoz-tts-v1/resolve/6db443b3c1984bcdf5a8f026af08c02c19206851/ovoz-tts-v1.onnx','5dda4e4d24a0079c1c0fc4a0800e7ee87bffdfeb1cbb394a75830224f7806574'],
  ru:['https://huggingface.co/Xenova/mms-tts-rus/resolve/4eae20fc9e3442ec4ad1254d7f703a8cbbbab692/onnx/model_quantized.onnx','6b5f850706ef7460501934c79f68f9af467776fff599bb07b6d9a6d3caa3f1f2']
};
let model,vocab;
async function load(lang){
  const [url,hash]=files[lang];
  const response=await fetch(url,{signal:AbortSignal.timeout(180000)});
  if(!response.ok)throw Error('Model HTTP '+response.status);
  const buf=await response.arrayBuffer();
  const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',buf)),n=>n.toString(16).padStart(2,'0')).join('');
  if(digest!==hash)throw Error('Revision mismatch');
  if(lang==='ru')vocab=await (await fetch('./vocab.json')).json();
  return await ort.InferenceSession.create(new Uint8Array(buf),{executionProviders:['wasm']});
}
const int64=arr=>new ort.Tensor('int64',BigInt64Array.from(arr,BigInt),[1,arr.length]);
const float=n=>new ort.Tensor('float32',Float32Array.of(n),[1]);
function numberRu(s){
  const n=Number(s);
  const units=['ноль','один','два','три','четыре','пять','шесть','семь','восемь','девять','десять','одиннадцать','двенадцать','тринадцать','четырнадцать','пятнадцать','шестнадцать','семнадцать','восемнадцать','девятнадцать'];
  if(s.length>4||s.length>1&&s.startsWith('0'))return [...s].map(i=>units[Number(i)]).join(' ');
  if(n<20)return units[n];
  const tens=['','','двадцать','тридцать','сорок','пятьдесят','шестьдесят','семьдесят','восемьдесят','девяносто'];
  const hundreds=['','сто','двести','триста','четыреста','пятьсот','шестьсот','семьсот','восемьсот','девятьсот'];
  const k=Math.floor(n/1000);
  return [k===1?'одна тысяча':k===2?'две тысячи':k?units[k]+(k<5?' тысячи':' тысяч'):'',
    hundreds[Math.floor(n/100)%10],tens[Math.floor(n/10)%10],
    n%100<20?(n%100?units[n%100]:''):(n%10?units[n%10]:'')].filter(Boolean).join(' ');
}
function feed(lang,sentence,speed){
  if(lang==='uz'){
    const {ids,stress}=phonemize(sentence);
    if(ids.length>512||!ids.length)throw Error('length');
    return {tokens:int64(ids),stress:int64(stress),voice:new ort.Tensor('int64',BigInt64Array.of(0n),[1]),speed:float(speed),pitch_shift:float(0),pitch_range:float(1)};
  }
  const text=sentence.toLowerCase().replace(/ё/g,'е').replace(/\d+/g,numberRu)
    .replace(/[^а-я -]/g,' ').replace(/\s+/g,' ').trim();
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
    input.set(part,offset);offset+=part.length+gap;
    for(const x of part)peak=Math.max(peak,Math.abs(x));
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
self.onmessage=async ({data:{lang,text,speed}})=>{
  try{
    model??=await load(lang);
    postMessage({progress:true});
    const parts=[];
    for(const sentence of splitSentences(text)){
      if(!/[\p{L}\d]/u.test(sentence))continue;
      const inputs=feed(lang,sentence,speed);
      if(!inputs)continue;
      const output=await model.run(inputs,[lang==='uz'?'audio':'waveform']);
      parts.push((output.audio||output.waveform).data);
    }
    const audio=wav(parts,lang==='uz'?24000:16000,lang==='uz'?1:speed);
    postMessage({audio},[audio]);
  }catch(error){postMessage({error:error.message})}
};
