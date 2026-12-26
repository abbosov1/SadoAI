import {suppressNoise} from './denoise.mjs'
import {splitText} from './audio.mjs'
const msg=progress=>postMessage({progress})
let speech,translation
async function pipeline(task,model,revision){
 const {env,pipeline}=await import('./transformers.min.js')
 env.allowLocalModels=false;env.backends.onnx.wasm.numThreads=1
 env.backends.onnx.wasm.wasmPaths=new URL('./',location.href).href
 return pipeline(task,model,{revision,dtype:'q8',device:'wasm',progress_callback:x=>{if(x.status==='progress'&&Number.isFinite(x.progress))msg('Model yuklanmoqda · '+x.file.split('/').at(-1)+' · '+Math.round(x.progress)+'%')}})
}

async function recognize(arr,lang,base){
 speech??=base?await pipeline('automatic-speech-recognition','Xenova/whisper-base','64da57285918e20ea79ea5c88eed7197933abaa8')
 :await pipeline('automatic-speech-recognition','Xenova/whisper-tiny','5332fcc35e32a33b86612b9a57a89be7906102b1')
 msg('Nutq tanilmoqda…')
 const margin=12000,padded=new Float32Array(arr.length+2*margin)
 padded.set(arr,margin)
 const result=await speech(padded,{language:lang,task:'transcribe',return_timestamps:true,chunk_length_s:28,stride_length_s:4,no_repeat_ngram_size:4,max_new_tokens:Math.min(200,Math.max(52,Math.ceil(arr.length/2000)+10))})
 for(const chunk of result.chunks||[])chunk.timestamp=chunk.timestamp?.map(t=>t==null?t:Math.max(0,t-margin/16000))
 return result
}


async function translate({text,src_lang,tgt_lang}){
  translation??=await pipeline('translation','Xenova/nllb-200-distilled-600M','261c31d1a5732c67cdd16d80e8d6088507c7ccea')
  const sentences=splitText(text),out=[]
  for(const part of sentences){
    msg('Tarjima · '+(out.length+1)+' / '+sentences.length)
    const results=await translation(part,{src_lang,tgt_lang,max_new_tokens:192})
    const value=results?.[0]?.translation_text?.trim()
    if(!value)throw Error('Tarjima olinmadi. Qisqaroq jumla bilan qayta sinang.')
    out.push(value)
  }
  return out.join(' ')
}
self.onmessage=async({data})=>{
  try{
    const result=data.text?await translate(data):await recognize(data.denoise?suppressNoise(data.arr):data.arr,data.lang,data.base)
    postMessage({result})
  }catch(e){postMessage({error:'Model xatosi. '+String(e.message||e).slice(0,140)})}
}
