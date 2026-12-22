import {save} from './tools.js'
const el=id=>document.getElementById(id),msg=v=>el('progress').textContent=v
let speech,translation,file,rec,stopId,src

// Levenshtein distance with two rows and an explicit browser workload limit.
function qualityPanel(){
 const editor=document.getElementById('script')
 const group=document.createElement('details')
 group.id='quality'
 group.innerHTML=`<summary>Aniqlikni tekshirish · WER</summary>
 <p>To‘g‘ri matnni kiriting. Tahrirdan oldingi natija bilan tekshiring. Kichik qiymat yaxshiroq.</p>
 <label>To‘g‘ri matn<textarea id="gold" maxlength="2200" rows="3"></textarea></label>
 <label><input type="checkbox" id="normalize" checked> Katta-kichik harf, tinish belgilari va ortiqcha bo‘shliqlarni tenglashtirish</label>
 <div class="hintRow"><button type="button" class="compact" id="qualityRun">Xatoni hisoblash</button><button type="button" class="compact" id="qualityClear">Tozalash</button></div>
 <output id="qualityScore" aria-live="polite"></output>`
 editor.after(group)
 const gold=group.querySelector('#gold'),norm=group.querySelector('#normalize'),out=group.querySelector('output')
 function units(text){
  let s=text.normalize('NFC').trim()
  if(norm.checked)s=s.toLowerCase().replace(/[’‘ʻʼ'`]/gu,'').replace(/[^\p{L}\p{N}\p{M}]+/gu,' ').trim()
  return s.split(/\s+/u).filter(Boolean)
 }
 const clear=()=>out.textContent=''
 for(const elem of [editor,gold,norm])elem.addEventListener('input',clear)
 group.querySelector('#qualityClear').onclick=()=>{gold.value='';clear()}
 group.querySelector('#qualityRun').onclick=()=>{
  const a=units(gold.value),b=units(editor.value)
  if(!a.length||!b.length){out.textContent='To‘g‘ri matn va natija kerak.';return}
  if(a.length*b.length>6e6){out.textContent='Matnni bo‘laklarga ajrating.';return}
  let last=Uint32Array.from({length:b.length+1},(_,j)=>j),row=new Uint32Array(last.length)
  for(let i=1;i<=a.length;i++){
   row[0]=i
   for(let j=1;j<=b.length;j++)row[j]=Math.min(last[j]+1,row[j-1]+1,last[j-1]+Number(a[i-1]!==b[j-1]))
   ;[row,last]=[last,row]
  }
  const d=last[b.length]
  out.textContent=`WER · ${(d*100/a.length).toFixed(2)}% · ${d} ta tahrir / ${a.length} ta so‘z. Bu natija faqat ushbu namunaga tegishli.`
 }
}
qualityPanel()

const pad=i=>String(i).padStart(2,'0'),stamp=t=>new Date(Math.max(0,Math.round(t*1000))).toISOString().slice(11,23).replace('.',',')
function select(f){
 file=f
 if(src)URL.revokeObjectURL(src)
 el('listen').src=src=URL.createObjectURL(f);el('listen').hidden=false;el('subtitles').hidden=true
 el('qualityScore').textContent=''
 el('script').value='';el('translated').value='';msg('Audio tayyor.')
}
el('clip').onchange=e=>{let f=e.target.files[0];if(f)select(f)}
el('mic').onclick=async()=>{
 if(rec?.state==='recording'){rec.stop();return}
 let stream
 try{
  stream=await navigator.mediaDevices.getUserMedia({audio:true})
  rec=new MediaRecorder(stream);const chunks=[]
  rec.ondataavailable=e=>chunks.push(e.data)
  rec.onstop=()=>{stream.getTracks().forEach(t=>t.stop());clearTimeout(stopId);el('mic').textContent='Mikrofon';select(new Blob(chunks,{type:rec.mimeType}))}
  rec.start();el('mic').textContent='To‘xtatish';stopId=setTimeout(()=>{if(rec?.state==='recording')rec.stop()},30000);msg('Yozilmoqda · 30 soniyagacha')
 }catch{stream?.getTracks().forEach(t=>t.stop());msg('Mikrofonga ruxsat berilmadi. Fayl tanlashingiz mumkin.')}
}
window.addEventListener('pagehide',()=>{if(rec?.state==='recording')rec.stop()})
async function pipeline(task,model,revision){
 const {env,pipeline}=await import('./transformers.min.js')
 env.allowLocalModels=false;env.backends.onnx.wasm.numThreads=1
 env.backends.onnx.wasm.wasmPaths=new URL('./',location.href).href
 return pipeline(task,model,{revision,dtype:'q8',device:'wasm',progress_callback:x=>{if(x.status==='progress'&&Number.isFinite(x.progress))msg('Model yuklanmoqda · '+x.file.split('/').at(-1)+' · '+Math.round(x.progress)+'%')}})
}
function audible(arr){
 for(const x of arr)if(Math.abs(x)>.003)return true
 return false
}

let worker
function uzTranscribe(arr){
 worker??=new Worker(new URL('./uz-asr.js',import.meta.url),{type:'module'})
 return new Promise((resolve,reject)=>{
  const stop=el('stopUz')
  const fail=reason=>{
   worker?.terminate();worker=null
   reject(new Error(reason))
  }
  stop.hidden=false;stop.onclick=()=>fail('Tanib olish bekor qilindi.')
  worker.onerror=e=>fail(e.message||'Whisper ishga tushmadi.')
  worker.onmessage=({data})=>{
   if(data.progress)msg(data.progress)
   else if(data.error)fail(data.error)
   else resolve(data.result)
  }
  worker.postMessage(arr,[arr.buffer])
 }).finally(()=>{el('stopUz').hidden=true;el('stopUz').onclick=null})
}
async function recognize(arr,lang){
 if(!audible(arr))throw Error('Ovoz eshitilmadi.')
 if(lang==='uz')return uzTranscribe(arr)
 speech??=await pipeline('automatic-speech-recognition','Xenova/whisper-tiny','5332fcc35e32a33b86612b9a57a89be7906102b1')
 msg('Nutq tanilmoqda…')
 const margin=12000,padded=new Float32Array(arr.length+2*margin)
 padded.set(arr,margin)
 const result=await speech(padded,{language:lang,task:'transcribe',return_timestamps:true,chunk_length_s:28,stride_length_s:4,no_repeat_ngram_size:4,max_new_tokens:Math.min(200,Math.max(52,Math.ceil(arr.length/2000)+10))})
 for(const chunk of result.chunks||[])chunk.timestamp=chunk.timestamp.map(t=>t==null?t:Math.max(0,t-margin/16000))
 return result
}

function lock(v){for(const id of ['mic','clip','transcribe','translate','audioLang','to'])el(id).disabled=v}
el('transcribe').onclick=async()=>{
 if(rec?.state==='recording')return msg('Avval mikrofonni to‘xtating.')
 lock(true);el('subtitles').hidden=true
 try{
  const lang=el('audioLang').value
  const data=file||await (await fetch(lang+'.wav')).blob()
  if(data.size>40*1024*1024)throw Error('40 MB gacha fayl tanlang')
  msg('Audio ochilmoqda…')
  const ctx=new AudioContext({sampleRate:16000})
  let buf
  try{buf=await ctx.decodeAudioData(await data.arrayBuffer())}finally{await ctx.close()}
  if(buf.duration>180)throw Error('180 soniyagacha audio tanlang.')
  const arr=new Float32Array(buf.length)
  for(let c=0;c<buf.numberOfChannels;c++){const a=buf.getChannelData(c);for(let i=0;i<a.length;i++)arr[i]+=a[i]/buf.numberOfChannels}
  msg('Whisper yuklanmoqda…')
  const result=await recognize(arr,lang)
  const chunks=result.chunks?.length?result.chunks:[{timestamp:[0,buf.duration],text:result.text}]
  el('qualityScore').textContent=''
  el('script').value=result.text.trim();el('translated').value=''
  if(!result.text.trim())throw Error('Nutq topilmadi. Yozuvni tekshiring.')
  const srt=chunks.map(({timestamp:[a,b],text},i)=>[i+1,stamp(Math.min(a??0,buf.duration))+' --> '+stamp(Math.min(b??buf.duration,buf.duration)),text.trim()].join('\n')).join('\n\n')
  el('subtitles').hidden=false;el('subtitles').onclick=()=>save('sado.srt',srt+'\n')
  msg('Tayyor. Ismlar, sonlar va vaqtni tekshiring. SRT asl transkripsiyadan tuzildi.')
 }catch(e){msg(e.message.slice(0,160))}finally{lock(false)}
}
el('translate').onclick=async()=>{
 const text=el('script').value.trim(),src_lang={uz:'uzn_Latn',en:'eng_Latn',ru:'rus_Cyrl'}[el('audioLang').value],tgt_lang=el('to').value
 if(!text)return msg('Transkripsiya oling yoki matn kiriting.')
 if(src_lang===tgt_lang)return msg('Tarjima uchun boshqa til tanlang.')
 if(text.length>1200)return msg('Tarjima uchun 1 200 belgigacha matn tanlang.')
 lock(true);msg('NLLB tayyorlanmoqda…')
 try{
  translation??=await pipeline('translation','Xenova/nllb-200-distilled-600M','261c31d1a5732c67cdd16d80e8d6088507c7ccea')
  const sentences=text.match(/[\s\S]{1,240}(?:[.!?]|\s|$)|[\s\S]{1,240}/g),out=[]
  for(const s of sentences){
   msg('Tarjima · '+(out.length+1)+' / '+sentences.length)
   const v=await translation(s,{src_lang,tgt_lang,max_new_tokens:160})
   out.push(v[0].translation_text)
  }
  el('translated').value=out.join(' ');msg('Tarjima tayyor. Asl matn bilan tekshiring.')
 }catch(e){msg('Tarjima modeli ochilmadi. Lokal ML Studio orqali ham tarjima qilish mumkin. '+e.message.slice(0,100))}finally{lock(false)}
}
el('textfile').onclick=()=>save('sado.txt',el('script').value+'\n\n'+el('translated').value)
