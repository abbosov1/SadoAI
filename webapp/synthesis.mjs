import {task,modelJob} from './engine.mjs'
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
  status('')
}
function language(){
  const lang=$('lang').value
  examples[currentLang]=$('text').value
  currentLang=lang
  $('text').value=examples[lang]
  $('voice').replaceChildren(...voices[lang].map(([id,label])=>new Option(label,id)))
  $('hint').textContent=hints[lang]
  clearResult()
}
$('lang').onchange=language
for(const field of ['text','speed','voice'])$(field).oninput=clearResult
language()

for(const key of ['natural','clarity']){
  $(key).replaceChildren(new Option('Tanlang',''),...['1 · Juda past','2 · Past','3 · O‘rtacha','4 · Yaxshi','5 · A’lo'].map((s,i)=>new Option(s,i+1)))
}
$('ratings').onclick=()=>save('sado-listening.csv',['sample,language,voice,speed,clarity,naturalness',
  ...[...ratings.values()].map(r=>r.join(','))].join('\r\n'))

$('go').onclick=()=>task(async signal=>{
  const text=$('text').value.trim(), voice=$('voice').value, speed=Number($('speed').value), lang=$('lang').value
  clearResult()
  if(!text || text.length>220 || !/[\p{L}\d]/u.test(text))throw Error('220 belgigacha matn kiriting.')
  if(lang==='ru'&&!/[а-яё0-9]/i.test(text))throw Error('Введите текст кириллицей.')
  if(lang==='en'&&!/[a-z0-9]/i.test(text))throw Error('Enter text in English.')
  status('Model tayyorlanmoqda… '+hints[lang])
  const path=lang==='en'?'./english.mjs':'./voice/speech.mjs'
  const data=await modelJob('tts-'+lang,path,{lang,text,speed,voice},signal,status)
  const blob=new Blob([data],{type:'audio/wav'})
  if(blob.size<44)throw Error('Ovoz hosil bo‘lmadi.')
  url=URL.createObjectURL(blob)
  const player=document.createElement('audio'),a=node('a','WAV faylini yuklab olish ↓')
  player.controls=true;player.src=url;a.href=url;a.download='sadoai-'+lang+'.wav'
  $('out').append(player,a);status('Audio tayyor.')
  serial++
  $('listening').hidden=false
  $('clarity').value=$('natural').value=$('ratingStatus').textContent=''
  $('rateVoice').onclick=()=>{
    if(!$('clarity').value||!$('natural').value){
      $('ratingStatus').textContent='Ikkala bahoni ham tanlang.'
      return
    }
    ratings.set(serial,[serial,lang,voice,speed,$('clarity').value,$('natural').value])
    $('ratings').disabled=false
    $('ratingStatus').textContent='Baholangan audio · '+ratings.size
  }
},$('stopVoice'),status)
