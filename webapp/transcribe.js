import {localMode,localRequest,installNative} from './native.mjs'
import {suppressNoise} from './denoise.mjs'
import {save} from './tools.js'
import {measure,summary,writtenNumberReview} from './quality.mjs'
import {transcribeFile,dictate,liveLocal,captureReceipt,captureLabel} from './stream.mjs'
import {installReader} from './documents.mjs'
import {installGlossary,spokenTerms,learnContext} from './words.mjs'
import {subtitles} from './audio.mjs'
import {modelJob,task,release} from './engine.mjs'

const el=id=>document.getElementById(id),msg=v=>el('progress').textContent=v
const editor=el('script'),language=el('audioLang')
const codes={uz:'uzn_Latn',en:'eng_Latn',ru:'rus_Cyrl'}
let file=null, recorder, src, recording=false, original=null, sampleId=0
let selectedCapture=captureReceipt('builtin')
const rows=new Map()
const resultState=()=>el('recognizedBy').dataset.outcome
function setOutcome(outcome,label=''){
  el('recognizedBy').dataset.outcome=outcome
  el('recognizedBy').textContent=label
}
// Keep the previous draft available on failure, but never score it as the new run.
async function recognitionRun(signal,run){
  setOutcome('running',original?'Oldingi natija · '+original.model+' · yangi tahlil davom etmoqda':'Tahlil davom etmoqda')
  el('qualityScore').textContent=''
  el('captureReceipt').textContent=''
  // The editor preserves the earlier draft, but subtitles are no longer current.
  el('editSrt').hidden=el('subtitles').hidden=el('useEdits').hidden=true
  el('editedSrt').onclick=el('useCues').onclick=el('subtitles').onclick=null
  try{await run();signal.throwIfAborted()}
  catch(e){
    const cancelled=signal.aborted
    const label=cancelled?'Tahlil bekor qilindi':'Tahlil bajarilmadi'
    setOutcome(cancelled?'cancelled':'failed',label+(original?' · oldingi natija: '+original.model:''))
    throw e
  }
}

function resetTranslation(){
  el('translated').value=''
}
function resetTranscript(){
  el('adoptWords').hidden=true;el('previewWords').textContent=''
  original=null
  el('secondModel').hidden=el('comparePrev').hidden=el('useEdits').hidden=true
  el('previousModel').textContent=el('previousText').textContent=el('previousCaptureReceipt').textContent=el('captureReceipt').textContent=''
  setOutcome('idle')
  editor.value=''
  resetTranslation()
  el('gold').value=''
  el('qualityScore').textContent=''
  el('editSrt').hidden=true
  el('cues').replaceChildren()
  el('editedSrt').onclick=el('useCues').onclick=null
  el('subtitles').hidden=true
  el('subtitles').onclick=null
}
function offerCues(srt){
  const cues=srt.trim().split('\n\n').map(block=>{
    const [number,time,...words]=block.split('\n')
    const label=document.createElement('label'), field=document.createElement('textarea')
    label.textContent=number+' · '+time
    field.rows=2;field.value=words.join(' ');field.maxLength=6000
    label.append(field)
    el('cues').append(label)
    return {number,time,field}
  })
  el('editSrt').hidden=false
  function read(download){
    const text=cues.map(c=>c.field.value.replace(/\s+/gu,' ').trim())
    const empty=text.findIndex(x=>!x)
    if(empty>=0){
      cues[empty].field.focus()
      return msg('Subtitr bo‘lagini bo‘sh qoldirmang.')
    }
    if(download){
      save('sado-edited.srt',cues.map(({number,time},i)=>[number,time,text[i]].join('\n')).join('\n\n')+'\n')
    }else{
      editor.value=text.join(' ')
      editor.dispatchEvent(new Event('input'))
      msg('Matn yangilandi. Xatolar asl natija bo‘yicha hisoblanadi.')
    }
  }
  el('editedSrt').onclick=()=>read(true)
  el('useCues').onclick=()=>read(false)
}
function select(f,capture=captureReceipt(f?'upload':'builtin')){
  if(f && (!f.size||f.size>250*1024*1024)){
    el('clip').value=''
    msg('250 MB gacha bo‘lgan audio tanlang. Oldingi tanlov saqlandi.')
    return
  }
  const player=el('listen')
  player.pause()
  if(src)URL.revokeObjectURL(src)
  file=f
  selectedCapture=capture
  src=f?URL.createObjectURL(f):null
  player.src=src||language.value+'.wav'
  player.hidden=false
  resetTranscript()
  msg(f?'Audio tayyor.':'Tanlangan til namunasi tayyor.')
}
el('clip').onchange=e=>{if(e.target.files[0])select(e.target.files[0])}
el('sampleAudio').onclick=()=>{el('clip').value='';select(null)}
language.onchange=()=>{
  el('contextBox').hidden=language.value!=='uz'
  el('sizeLabel').hidden=language.value==='uz'
  resetTranslation()
  if(!file&&original){const draft=editor.value;resetTranscript();editor.value=draft}
  if(!file)el('listen').src=language.value+'.wav'
  if(codes[language.value]===el('to').value)
    el('to').value=language.value==='en'?'uzn_Latn':'eng_Latn'
  msg('Asl til o‘zgardi. Zarur bo‘lsa, audioni qayta tahlil qiling.')
}
function updateEdits(){
  el('secondModel').hidden=original?.lang!=='uz'||!original.fromFile||language.value!=='uz'
  el('useEdits').hidden=!['completed','completed-empty'].includes(resultState())||original?.lang!=='uz'||language.value!=='uz'||original.text===editor.value.trim()
}
el('useEdits').onclick=()=>{
  if(original?.lang!=='uz'||language.value!=='uz')return
  const field=el('context'), updated=learnContext(original.text,editor.value,field.value)
  if(updated===field.value.trim())return msg('Yangi so‘z topilmadi yoki atamalar maydoni to‘ldi.')
  field.value=updated
  field.dispatchEvent(new Event('input'))
  msg('Shu sahifadagi keyingi tanish uchun atamalar yangilandi. Ularni yuqorida tahrirlashingiz mumkin.')
}
editor.oninput=()=>{resetTranslation();updateEdits();el('qualityScore').textContent=''}
language.addEventListener('change',updateEdits)
el('to').onchange=resetTranslation

el('mic').onclick=async()=>{
  if(recording){if(recorder?.state==='recording')recorder.stop();return}
  const inputs=['go','clip','audioLang','sampleAudio','transcribe','secondModel','translate','live','documentFile']
  const mic=el('mic')
  let stream,timer,failed=false
  function cleanup(){
    clearTimeout(timer)
    stream?.getTracks().forEach(t=>t.stop())
    recorder=null;recording=false;mic.disabled=false
    inputs.forEach(id=>el(id).disabled=false)
    mic.textContent='Mikrofon'
  }
  try{
    recording=true;mic.disabled=true
    inputs.forEach(id=>el(id).disabled=true)
    stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true}})
    if(document.hidden){cleanup();return}
    const capture=captureReceipt('recorded',stream)
    const rec=recorder=new MediaRecorder(stream),chunks=[]
    rec.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)}
    rec.onerror=()=>{failed=true;cleanup();msg('Yozish to‘xtadi. Audio fayl tanlang.')}
    rec.onstop=()=>{
      if(failed)return
      cleanup()
      el('clip').value=''
      select(new Blob(chunks,{type:rec.mimeType}),capture)
    }
    rec.start();mic.disabled=false;mic.textContent='To‘xtatish'
    timer=setTimeout(()=>{if(rec.state==='recording')rec.stop()},30000)
    msg('Yozilmoqda · 30 soniyagacha')
  }catch{cleanup();msg('Mikrofon ochilmadi. Ruxsatni tekshiring yoki audio tanlang.')}
}
window.addEventListener('pagehide',()=>{
  if(recorder?.state==='recording')recorder.stop()
  recorder?.stream.getTracks().forEach(t=>t.stop())
})

el('uzModel').onchange=()=>{
  const model=el('uzModel').value
  el('regionHint').textContent=model==='native'
    ?'Whisper Turbo · Xorazm tanlansa alohida Xorazm modeli yuklanadi. Toshkent va Farg‘onada umumiy o‘zbekcha model ishlaydi. Birinchi yuklash bir necha GB.'
    :model==='large'?'GigaAM 600M · 592 MB. Sheva va atamalarni hisobga oladi. Xotira kam bo‘lsa, Ovoz STT’ni tanlang.'
    :model!=='whisper'?'Ovoz STT sheva shakllari va joy nomlarini tanish paytida hisobga oladi. Shevani o‘zingiz tanlaysiz.'
    :'Whisper’da sheva tanlovi faqat tahrir takliflarini o‘zgartiradi. Ism va atamalar modelga uzatiladi.'
}
// Only suggest the larger initial download on a capable desktop. The visitor
// can still switch before any model is fetched.
if(!localMode&&navigator.deviceMemory>=8&&navigator.hardwareConcurrency>=6&&
    matchMedia('(min-width:900px)').matches&&!navigator.connection?.saveData){
  el('uzModel').value='large'
  el('uzModel').dispatchEvent(new Event('change'))
}
installNative()
el('secondModel').onclick=()=>{
  if(!original?.fromFile||language.value!=='uz')return
  el('uzModel').value=original.alternate
  el('uzModel').dispatchEvent(new Event('change'))
  el('transcribe').click()
}
el('transcribe').onclick=()=>task(signal=>recognitionRun(signal,async()=>{
  const lang=language.value
  let data=file
  if(!data){
    const response=await fetch(lang+'.wav',{signal})
    if(!response.ok)throw Error('Namuna ochilmadi. Audio fayl tanlang.')
    data=await response.blob()
  }
  msg('Audio ochilmoqda…')
  const capture=selectedCapture,filter=el('denoise').checked
  const {result,seconds}=await transcribeFile(data,recognizer(signal),signal,msg)
  signal.throwIfAborted()
  accept(result,seconds,true,capture,filter)
}),el('stopUz'),msg)

function recognizer(signal){
  const lang=language.value,uz=lang==='uz',base=!uz&&el('asrSize').value==='base'
  const denoise=el('denoise').checked,context=el('context').value.trim()
  if(uz&&localMode&&el('uzModel').value==='native'){
    release()
    const region=el('region').value||'general'
    return async (arr,show)=>{
      show('Mahalliy Whisper Turbo · birinchi yuklash bir necha daqiqa olishi mumkin…')
      const result=await localRequest('hear',denoise?suppressNoise(arr):arr,signal,{region,context})
      if(result.fallback)document.querySelector('.local-info').textContent='GPU xotirasi yetmadi. Davomi CPU’da ishlaydi.'
      return result
    }
  }
  if(uz&&el('uzModel').value!=='whisper'){
    const large=el('uzModel').value==='large'
    const terms=spokenTerms(el('region').value),hints=spokenTerms('',el('terms').value)
    return (arr,show)=>modelJob(large?'giga-600':'ovoz-stt',large?'./ovoz-asr.mjs?size=600':'./ovoz-asr.mjs',{arr,denoise,context,terms,hints},signal,show,[arr.buffer])
  }
  return (arr,show)=>modelJob(uz?'uz-asr':base?'base':'tiny',uz?'./uz-asr.js':'./language.mjs',
    {arr,lang,base,denoise,context},signal,show,[arr.buffer])
}
function accept(result,seconds,fromFile=false,capture=captureReceipt('live'),filter=el('denoise').checked){
  const lang=language.value,uz=lang==='uz',base=!uz&&el('asrSize').value==='base'
  const denoise=el('denoise').checked
  if(typeof result?.text!=='string'||!Array.isArray(result.chunks))throw Error('Model natijasi yaroqsiz.')
  const text=result.text.trim()
  const srt=text?subtitles(result,seconds):null
  const same=fromFile&&original?.fromFile&&original.lang===lang
  const previous=same?original:null, draft=editor.value, reference=el('gold').value
  resetTranscript()
  if(previous){
    el('gold').value=reference
    el('comparePrev').hidden=false
    el('comparePrev').open=true
    el('previousModel').textContent=previous.model
    el('previousCaptureReceipt').textContent=captureLabel(previous.capture,previous.filter)
    el('previousText').textContent=(previous.text||'(Nutq topilmadi)')+(draft!==previous.text&&draft.trim()?'\n\nTahriringiz · '+draft:'')
  }
  const ovoz=uz&&el('uzModel').value!=='whisper'
  const dialect=el('region').value
  const native=uz&&el('uzModel').value==='native'
  const source=native?(dialect==='khorezm'?'turbo-khorezm':'turbo-uz'):ovoz?(el('uzModel').value==='large'?'giga-600m':'ovoz-220m')+(dialect?'-'+dialect:'')+(el('terms').value.trim()?'-terms':''):uz?'uz-small':base?'base':'tiny'
  original={text,lang,fromFile,capture,filter,id:++sampleId,model:source+(denoise?'-filter':'')+(uz&&el('context').value.trim()?'-context':'')}
  el('captureReceipt').textContent=captureLabel(capture,filter)
  if(srt)offerCues(srt)
  editor.value=text
  original.alternate=el('uzModel').value==='ovoz'?'large':'ovoz'
  el('secondModel').textContent=original.alternate==='large'
    ?'GigaAM bilan solishtirish · 592 MB':'Ovoz STT bilan solishtirish · 235 MB'
  setOutcome(text?'completed':'completed-empty','Asl natija · '+original.model+' · '+result.chunks.length+' ta bo‘lak'+(text?'':' · nutq topilmadi'))
  updateEdits()
  if(text&&uz&&(dialect||el('terms').value.trim()||el('context').value.trim())){
    el('reviewText').onclick()
    if(!el('adoptWords').hidden)el('glossary').open=true
  }
  if(srt){
    el('subtitles').hidden=false
    el('subtitles').onclick=()=>save('sado.srt',srt)
  }
  msg(text?'Tayyor. SRT va baholashda asl natija saqlanadi. Ismlar, sonlar va vaqtni tekshiring.':'Tahlil tugadi, nutq topilmadi. Agar yozuvda nutq bo‘lsa, to‘g‘ri matn bilan WER baholang. SRT mavjud emas.')
}

el('live').onclick=()=>task(signal=>recognitionRun(signal,async()=>{
  const finish=el('finishLive'),draft=el('dictation')
  const update=text=>draft.textContent=text
  update('')
  finish.hidden=false;finish.disabled=false
  msg('Mikrofon tayyorlanmoqda…')
  try{
    if(el('liveMode').value==='service'){
      const text=await dictate(language.value,signal,update,finish)
      signal.throwIfAborted()
      if(!text.trim())throw Error('Nutq topilmadi.')
      resetTranscript()
      editor.value=text
      setOutcome('manual')
      el('captureReceipt').textContent=captureLabel(captureReceipt('service'),null)
      msg('Diktovka tayyor. Brauzer xizmati vaqt belgilarini bermaydi.')
    }else{
      const filter=el('denoise').checked
      const {result,seconds,capture}=await liveLocal(signal,recognizer(signal),update,finish,msg)
      signal.throwIfAborted()
      accept(result,seconds,false,capture,filter)
    }
    update('')
  }finally{finish.hidden=true}
}),el('stopUz'),msg)
installReader()
installGlossary()

el('translate').onclick=()=>task(async signal=>{
  const text=editor.value.trim(),src_lang=codes[language.value],tgt_lang=el('to').value
  if(!text)throw Error('Transkripsiya oling yoki matn kiriting.')
  if(src_lang===tgt_lang)throw Error('Tarjima uchun boshqa til tanlang.')
  if(text.length>1200)throw Error('Tarjima uchun 1 200 belgigacha matn tanlang.')
  resetTranslation()
  msg('NLLB tayyorlanmoqda…')
  el('translated').value=await modelJob('translation','./language.mjs',{text,src_lang,tgt_lang},signal,msg)
  msg('Tarjima tayyor. Asl matn bilan tekshiring.')
},el('stopUz'),msg)
el('textfile').onclick=()=>{
  if(!editor.value.trim())return msg('Avval matn kiriting.')
  save('sado.txt',[editor.value,el('translated').value].filter(Boolean).join('\n\n'))
}

function report(){
  const groups=summary([...rows.values()])
  el('aggregate').textContent=groups.map(g=>
    [g.lang,g.model,g.condition,g.normalized?'tenglashtirilgan':'asl',g.count+' ta baholangan tanish urinishi',
      'WER '+(100*g.edits/g.total).toFixed(2)+'%'].join(' · ')).join('\n')
  el('qualityCSV').disabled=!groups.length
  el('qualityCSV').onclick=()=>save('sado-wer.csv',['lang,model,condition,normalized,clips,words,errors,substitutions,deletions,insertions,wer',
    ...groups.map(g=>[g.lang,g.model,g.condition,g.normalized,g.count,g.total,g.edits,g.substitutions,g.deletions,g.insertions,(g.edits/g.total).toFixed(6)].join(','))].join('\r\n'))
}
const clearQuality=()=>el('qualityScore').textContent=''
for(const id of ['gold','normalize','condition'])el(id).oninput=clearQuality
el('qualityClear').onclick=()=>{el('gold').value='';clearQuality()}
el('resetStats').onclick=()=>{rows.clear();report();clearQuality()}
el('qualityRun').onclick=()=>{
  try{
    if(['running','failed','cancelled'].includes(resultState()))throw Error('Joriy tahlil yakunlanmagan. Oldingi natija yangi bahoga qo‘shilmaydi.')
    const normalized=el('normalize').checked
    if(resultState()==='completed-empty'&&!el('gold').value.trim())throw Error('Bo‘sh transkripsiya · etalon matn yo‘q; WER hisoblanmaydi (sukut alohida tekshiriladi).')
    const stats=measure(el('gold').value,original?.text??editor.value,normalized)
    const {total,edits,substitutions,deletions,insertions}=stats
    if(original){
      rows.set(original.id,{...stats,lang:original.lang,model:original.model,condition:el('condition').value,normalized})
      report()
    }
    el('qualityScore').textContent=(original?'Asl transkripsiya':'Qo‘lda yozilgan matn')+
      ' · WER '+(edits*100/total).toFixed(2)+'% · '+edits+' / '+total+' so‘z. Almashtirilgan '+
      substitutions+', tushib qolgan '+deletions+', ortiqcha '+insertions+'.'
    const numberCheck=writtenNumberReview(el('gold').value,original?.text??editor.value)
    if(numberCheck.differ)el('qualityScore').textContent+=' · Raqamlar yozuvi farq qiladi. Son, ishora, foiz va vaqtni audio bilan tekshiring (so‘z bilan yozilgan sonlar avtomatik tenglashtirilmaydi).'
  }catch(e){el('qualityScore').textContent=e.message}
}
report()
