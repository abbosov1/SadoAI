import {save} from './tools.js'
import {measure,summary} from './quality.mjs'
import {transcribeFile,dictate,liveLocal} from './stream.mjs'
import {installReader} from './documents.mjs'
import {installGlossary,spokenTerms} from './words.mjs'
import {subtitles} from './audio.mjs'
import {modelJob,task} from './engine.mjs'

const el=id=>document.getElementById(id),msg=v=>el('progress').textContent=v
const editor=el('script'),language=el('audioLang')
const codes={uz:'uzn_Latn',en:'eng_Latn',ru:'rus_Cyrl'}
let file=null, recorder, src, recording=false, original=null, sampleId=0
const rows=new Map()

function resetTranslation(){
  el('translated').value=''
}
function resetTranscript(){
  el('adoptWords').hidden=true;el('previewWords').textContent=''
  original=null
  el('recognizedBy').textContent=''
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
function select(f){
  if(f && (!f.size||f.size>250*1024*1024)){
    el('clip').value=''
    msg('250 MB gacha bo‘lgan audio tanlang. Oldingi tanlov saqlandi.')
    return
  }
  const player=el('listen')
  player.pause()
  if(src)URL.revokeObjectURL(src)
  file=f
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
editor.oninput=()=>{resetTranslation();el('qualityScore').textContent=''}
el('to').onchange=resetTranslation

el('mic').onclick=async()=>{
  if(recording){if(recorder?.state==='recording')recorder.stop();return}
  const inputs=['go','clip','audioLang','sampleAudio','transcribe','translate','live','documentFile']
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
    const rec=recorder=new MediaRecorder(stream),chunks=[]
    rec.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)}
    rec.onerror=()=>{failed=true;cleanup();msg('Yozish to‘xtadi. Audio fayl tanlang.')}
    rec.onstop=()=>{
      if(failed)return
      cleanup()
      el('clip').value=''
      select(new Blob(chunks,{type:rec.mimeType}))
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
  el('regionHint').textContent=el('uzModel').value!=='whisper'
    ?'Ovoz STT sheva shakllari va joy nomlarini tanish paytida hisobga oladi. Shevani o‘zingiz tanlaysiz.'
    :'Whisper’da sheva tanlovi faqat tahrir takliflarini o‘zgartiradi. Ism va atamalar modelga uzatiladi.'
}
el('transcribe').onclick=()=>task(async signal=>{
  const lang=language.value
  let data=file
  if(!data){
    const response=await fetch(lang+'.wav',{signal})
    if(!response.ok)throw Error('Namuna ochilmadi. Audio fayl tanlang.')
    data=await response.blob()
  }
  msg('Audio ochilmoqda…')
  const {result,seconds}=await transcribeFile(data,recognizer(signal),signal,msg)
  accept(result,seconds)
},el('stopUz'),msg)

function recognizer(signal){
  const lang=language.value,uz=lang==='uz',base=!uz&&el('asrSize').value==='base'
  const denoise=el('denoise').checked,context=el('context').value.trim()
  if(uz&&el('uzModel').value!=='whisper'){
    const large=el('uzModel').value==='large'
    const terms=spokenTerms(el('region').value,el('terms').value)
    return (arr,show)=>modelJob(large?'giga-600':'ovoz-stt',large?'./ovoz-asr.mjs?size=600':'./ovoz-asr.mjs',{arr,denoise,context,terms},signal,show,[arr.buffer])
  }
  return (arr,show)=>modelJob(uz?'uz-asr':base?'base':'tiny',uz?'./uz-asr.js':'./language.mjs',
    {arr,lang,base,denoise,context},signal,show,[arr.buffer])
}
function accept(result,seconds){
  const lang=language.value,uz=lang==='uz',base=!uz&&el('asrSize').value==='base'
  const denoise=el('denoise').checked
  const text=result?.text?.trim()
  if(!text)throw Error('Nutq topilmadi. Yozuvni tekshiring.')
  const srt=subtitles(result,seconds)
  resetTranscript()
  const ovoz=uz&&el('uzModel').value!=='whisper'
  const dialect=el('region').value
  const source=ovoz?(el('uzModel').value==='large'?'giga-600m':'ovoz-220m')+(dialect?'-'+dialect:'')+(el('terms').value.trim()?'-terms':''):uz?'uz-small':base?'base':'tiny'
  original={text,lang,id:++sampleId,model:source+(denoise?'-filter':'')+(uz&&el('context').value.trim()?'-context':'')}
  offerCues(srt)
  editor.value=text
  el('recognizedBy').textContent='Asl natija · '+original.model+' · '+result.chunks.length+' ta bo‘lak'
  if(uz&&(dialect||el('terms').value.trim()||el('context').value.trim())){
    el('reviewText').onclick()
    if(!el('adoptWords').hidden)el('glossary').open=true
  }
  el('subtitles').hidden=false
  el('subtitles').onclick=()=>save('sado.srt',srt)
  msg('Tayyor. SRT va baholashda asl natija saqlanadi. Ismlar, sonlar va vaqtni tekshiring.')
}

el('live').onclick=()=>task(async signal=>{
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
      msg('Diktovka tayyor. Brauzer xizmati vaqt belgilarini bermaydi.')
    }else{
      const {result,seconds}=await liveLocal(signal,recognizer(signal),update,finish,msg)
      accept(result,seconds)
    }
    update('')
  }finally{finish.hidden=true}
},el('stopUz'),msg)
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
    [g.lang,g.model,g.condition,g.normalized?'tenglashtirilgan':'asl',g.count+' ta audio',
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
    const normalized=el('normalize').checked
    const stats=measure(el('gold').value,original?.text??editor.value,normalized)
    const {total,edits,substitutions,deletions,insertions}=stats
    if(original){
      rows.set(original.id,{...stats,lang:original.lang,model:original.model,condition:el('condition').value,normalized})
      report()
    }
    el('qualityScore').textContent=(original?'Asl transkripsiya':'Qo‘lda yozilgan matn')+
      ' · WER '+(edits*100/total).toFixed(2)+'% · '+edits+' / '+total+' so‘z. Almashtirilgan '+
      substitutions+', tushib qolgan '+deletions+', ortiqcha '+insertions+'.'
  }catch(e){el('qualityScore').textContent=e.message}
}
report()
