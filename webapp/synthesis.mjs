import {localMode,localRequest} from './native.mjs'
import {readingPlan} from './narration.mjs'
import {passages,decodeMono,combine,encodeWav} from './studio.mjs'
import {task,release,modelJob} from './engine.mjs'
import {save} from './tools.js'

const $=id=>document.getElementById(id);
const node=(tag,value,cls)=>{const el=document.createElement(tag);el.textContent=value;if(cls)el.className=cls;return el};
const samples=[
 ['uz','O‘zbekcha','Chatterbox','Toshkentdan Samarqandga soat 8 da jo‘naymiz.'],
 ['ru','Русский','F5','Поезд в Самарканд отправляется в восемь часов.'],
 ['en','English','Kokoro',"The train to Samarkand leaves at eight o'clock."]];
for(const [lang,label,engine,text] of samples){
 const card=node('article',''),audio=document.createElement('audio'),a=node('a','WAV ↓');
 audio.src=lang+'.wav';audio.controls=true;audio.preload='metadata';a.href=audio.src;a.download=lang+'.wav';
 card.append(node('small',engine+' / 24 kHz'),node('h2',label),node('p',text),audio,a);
 $('samples').append(card);
}
const voices={uz:[['uz','OvozAI · Ovoz v1']],ru:[['ru','Meta · MMS Russian']],en:[['af_heart','Kokoro · Heart'],['am_michael','Kokoro · Michael'],['bf_emma','Kokoro · Emma']]};
if(localMode)voices.uz.unshift(['nilufar_uz','Nilufar · OmniVoice'],['jasur_uz','Jasur · OmniVoice'])
const isStudio=id=>localMode&&['nilufar_uz','jasur_uz'].includes(id)
for(const language of ['uz','ru']){
  voices[language].push(['woman','Ayol · Heart / OpenVoice'],['man','Erkak · Michael / OpenVoice'])
}
for(const entries of Object.values(voices))entries.push(['personal','Ovoz klonlash · OpenVoice'])
const examples={uz:$('text').value,ru:'Добро пожаловать в Самарканд!',en:'Welcome to Samarkand!'};
const hints={uz:'Lotin yoki kirill yozuvida kiriting. Birinchi yuklash taxminan 34 MB.',ru:'Введите текст на русском языке. Первая загрузка около 51 МБ.',en:'Enter English text. First download is about 100 MB.'};

let url,currentLang='uz',serial=0
const ratings=new Map()
const status=message=>$('status').textContent=message
function clearResult(){
  if(url)URL.revokeObjectURL(url)
  url=null
  $('out').replaceChildren()
  $('listening').hidden=true
  $('spokenPreview').textContent=''
  status('')
}
function language(){
  const lang=$('lang').value
  examples[currentLang]=$('text').value
  currentLang=lang
  $('readingOptions').hidden=lang!=='uz'
  $('text').value=examples[lang]
  $('voice').replaceChildren(...voices[lang].map(([id,label])=>new Option(label,id)))
  $('hint').textContent=hints[lang]
  selectTone()
  clearResult()
}
$('lang').onchange=language
function selectTone(){
  const mode=$('voice').value
  $('nativeOptions').hidden=!isStudio(mode)
  $('hint').textContent=isStudio(mode)?'OmniVoice · 24 kHz · dastlabki sintez sekinroq. Yengil variant uchun OvozAI’ni tanlang.':hints[$('lang').value]
  $('toneBox').hidden=!['personal','man','woman'].includes(mode)
  $('ownVoice').hidden=mode!=='personal'
  $('consent').checked=false
  $('reference').value=''
  clearResult()
}
$('voice').onchange=selectTone
$('reference').onchange=()=>{$('consent').checked=false;clearResult()}
$('forget').onclick=selectTone
for(const field of ['text','speed','voice','delivery','pronounce','steps'])$(field).oninput=clearResult
language()
function planFor(text){
  return $('lang').value==='uz'&&$('delivery').value!=='original'
    ?readingPlan(text,$('delivery').value,$('pronounce').value):null
}
$('sayPreview').onclick=()=>{
  try{
    const plan=planFor($('text').value.trim())
    $('spokenPreview').textContent=plan?plan.map(s=>s.text).join(' '):'Oldingi rejim talaffuz lug‘atini ishlatmaydi.'
  }catch(e){$('spokenPreview').textContent=e.message}
}

for(const key of ['natural','clarity']){
  $(key).replaceChildren(new Option('Tanlang',''),...['1 · Juda past','2 · Past','3 · O‘rtacha','4 · Yaxshi','5 · A’lo'].map((s,i)=>new Option(s,i+1)))
}
$('ratings').onclick=()=>save('sado-listening.csv',['sample,language,voice,speed,clarity,naturalness,style',
  ...[...ratings.values()].map(r=>r.join(','))].join('\r\n'))

$('go').onclick=()=>task(async signal=>{
  const text=$('text').value.trim(), voice=$('voice').value, speed=Number($('speed').value), lang=$('lang').value
  clearResult()
  if(!text || text.length>12000 || !/[\p{L}\d]/u.test(text))throw Error('12 000 belgigacha matn kiriting.')
  if(lang==='ru'&&!/[а-яё0-9]/i.test(text))throw Error('Введите текст кириллицей.')
  if(lang==='en'&&!/[a-z0-9]/i.test(text))throw Error('Enter text in English.')
  const clone=voice==='personal'
  const transfer=clone||voice==='man'||voice==='woman'
  if(transfer&&text.length>240)throw Error('Tembrni moslash uchun 240 belgigacha matn kiriting.')
  let reference
  if(clone){
    if(!$('consent').checked)throw Error('Avval ovoz egasining roziligini tasdiqlang.')
    const file=$('reference').files[0]
    if(!file?.size||file.size>8*1024*1024)throw Error('8 MB gacha ovoz namunasini tanlang.')
    reference=await decodeMono(file)
    if(reference.length<3*22050||reference.length>12*22050||!reference.some(x=>Math.abs(x)>.01))
      throw Error('3–12 soniya aniq nutq yozilgan fayl kerak.')
  }
  status('Model tayyorlanmoqda… '+$('hint').textContent)
  const path=lang==='en'?'./english.mjs':'./voice/speech.mjs'
  const plan=planFor(text),style=lang==='uz'?$('delivery').value:'default'
  const parts=plan?plan.map(s=>s.text):passages(text,180),blobs=[]
  const preset=lang==='en'&&clone?'af_heart':voice
  if(isStudio(voice))release()
  for(const [i,part] of parts.entries()){
    const show=msg=>status((parts.length>1?(i+1)+' / '+parts.length+' · ':'')+msg)
    show('Ovoz yaratilmoqda…')
    const data=isStudio(voice)?await localRequest('speak',part,signal,{voice,speed:speed*(plan?.[i].rate||1),steps:Number($('steps').value)}):await modelJob('tts-'+lang,path,{lang,text:part,speed:speed*(plan?.[i].rate||1),voice:preset,shift:plan?.[i].shift,range:plan?.[i].range},signal,show)
    blobs.push(new Blob([data],{type:'audio/wav'}))
  }
  if(isStudio(voice)){
    const device=await localRequest('status','',signal)
    if(device.fallback)document.querySelector('.local-info').textContent='GPU xotirasi yetmadi. Davomi CPU’da ishlaydi.'
  }
  let blob=await combine(blobs,plan)
  if(transfer){
    if(!clone){
      const name=voice==='man'?'am_michael':'af_heart'
      const prompt='An early train leaves at sunrise. We travel through the quiet city and watch the sky change color.'
      const demo=await modelJob('tts-en','./english.mjs',{text:prompt,voice:name,speed:1},signal,status)
      reference=await decodeMono(new Blob([demo]))
    }
    const source=await decodeMono(blob)
    if(source.length>22050*29)throw Error('Tembrni moslash uchun matnni qisqartiring yoki tezlikni oshiring.')
    try{
      const audio=await modelJob('tone','./tone.mjs',{source,reference},signal,status,[source.buffer,reference.buffer])
      blob=encodeWav(audio)
    }finally{release()}
  }
  signal.throwIfAborted()
  if(blob.size<44)throw Error('Ovoz hosil bo‘lmadi.')
  url=URL.createObjectURL(blob)
  const player=document.createElement('audio'),a=node('a','WAV faylini yuklab olish ↓')
  player.controls=true;player.src=url;a.href=url;a.download='sadoai-'+lang+(transfer?'-synthetic':'')+'.wav'
  $('out').append(player,a);status(transfer?'Sun’iy ovoz tayyor.':'Audio tayyor.')
  if(clone){
    $('reference').value=''
    $('consent').checked=false
    const label=$('reference').closest('.dropzone')?.querySelector('.fileLabel')
    if(label)label.textContent='Fayl tanlang yoki shu yerga tashlang'
  }
  serial++
  $('listening').hidden=false
  $('clarity').value=$('natural').value=$('ratingStatus').textContent=''
  $('rateVoice').onclick=()=>{
    if(!$('clarity').value||!$('natural').value){
      $('ratingStatus').textContent='Ikkala bahoni ham tanlang.'
      return
    }
    ratings.set(serial,[serial,lang,voice,speed,$('clarity').value,$('natural').value,style])
    $('ratings').disabled=false
    $('ratingStatus').textContent='Baholangan audio · '+ratings.size
  }
},$('stopVoice'),status)
