import {test} from 'node:test'
import assert from 'node:assert/strict'
import {captions,decodeCTC} from './webapp/ctc.mjs'
import {readingPlan,spokenUz,levelVoice} from './webapp/narration.mjs'
import {spokenTerms,suggestions} from './webapp/words.mjs'

function logits(tokens,rows){
  return Float32Array.from(rows.flatMap(row=>[...tokens,'_'].map(ch=>row[ch]??-30)))
}
test('CTC sums repeated alignments, preserves double letters and ignores silence',()=>{
  const t=['a','b',' '],rows=[{a:0},{a:0},{_:0},{a:0},{' ':0},{b:0}]
  const r=decodeCTC(logits(t,rows),rows.length,t)
  assert.equal(r.text,'aa b')
  assert.equal(r.alignment.length,4)
  assert.equal(decodeCTC(logits(t,[{_:0}]),1,t,['aab']).text,'')
  assert.throws(()=>decodeCTC(new Float32Array([NaN,NaN]),1,['a']))
})
test('A region can resolve an acoustic tie but cannot insert unsupported words',()=>{
  const t=[...'gakldim'],r=[{g:-.3,k:0},{a:0},{l:0},{d:0},{i:0},{m:0}]
  assert.equal(decodeCTC(logits(t,r),r.length,t).text,'kaldim')
  const region=spokenTerms('khorezm')
  assert.equal(decodeCTC(logits(t,r),r.length,t,region).text,'galdim')
  r[0].g=-.8
  assert.equal(decodeCTC(logits(t,r),r.length,t,region).text,'kaldim')
  assert.equal(decodeCTC(logits(t,r),r.length,t,[],8,['galdim']).text,'galdim')
  r[0].g=-10
  assert.equal(decodeCTC(logits(t,r),r.length,t,region).text,'kaldim')
  assert.equal(suggestions('Galdim.', 'khorezm',''),'Keldim.')
  assert.equal(suggestions('Kevomman!', 'tashkent',''),'Kelyapman!')
  assert.ok(spokenTerms('fergana','').includes('kelutti'))
})
test('Caption boundaries stay within the recording at pauses and punctuation',()=>{
  const alignment=[...'Bir. Ikki? Uch'].map((ch,i)=>({ch,frame:i*2+(i>9?20:0)}))
  const result=captions(alignment,50,4,10)
  assert.deepEqual(result.map(x=>x.text),['Bir.','Ikki?','Uch'])
  for(const [i,c] of result.entries()){
    const [start,end]=c.timestamp
    assert.ok(start<end&&start>=(result[i-1]?.timestamp[1]??10)&&end<=14)
  }
})
test('Uzbek reading preserves dates, phone digits, local units and custom proper names',()=>{
  assert.match(spokenUz('2026-12-27'),/yigirma yettinchi dekabr/)
  assert.match(spokenUz('Soat 14:05 da 15 kg'),/oʻn toʻrt, nol beshda oʻn besh kilogramm/)
  assert.match(spokenUz('−12°C'),/minus oʻn ikki daraja selsiy/)
  assert.equal(spokenUz('SadoAI','sadoai=Sado ey ay'),'sado ey ay')
  assert.match(spokenUz('100 km va 2 m²'),/yuz kilometr va ikki kvadrat metr/)
  assert.equal(spokenUz('+998 90 123 45 67').split(' ').length,13)
  assert.doesNotThrow(()=>spokenUz('123 456 789 123 456'))
  assert.match(spokenUz('Ўзбекистон'),/oʻzbekiston/)
})
test('Narration has bounded phrases, longer paragraph pauses and question inflection',()=>{
  const parts=readingPlan('Bugun havo yaxshi. Siz ham borasizmi?\nErtaga qaytamiz.')
  assert.ok(parts[1].shift>parts[0].shift&&parts[1].pause>parts[0].pause)
  assert.ok(readingPlan('Sokin.','calm')[0].rate<readingPlan('Yangilik!','news')[0].rate)
  const text=('Bir ikki uch to‘rt besh olti yetti sakkiz to‘qqiz. ').repeat(52)
  const plan=readingPlan(text)
  assert.equal(plan.map(x=>x.text).join(' '),spokenUz(text))
  assert.ok(plan.every(x=>x.text.length<=180))
})
test('Level matching suppresses clicks, prevents clipping and retains quiet consonants',()=>{
  function signal(gain){
    return Float32Array.from({length:24000},(_,i)=>gain*Math.sin(i*Math.PI/50)+.002)
  }
  const rms=a=>Math.sqrt(a.reduce((s,x)=>s+x*x,0)/a.length)
  const a=levelVoice(signal(.05)), b=levelVoice(signal(.7))
  assert.ok(Math.abs(rms(a)-rms(b))<.005)
  assert.ok(a[0]===0&&a.at(-1)===0&&b.every(x=>Math.abs(x)<=.931))
  assert.throws(()=>levelVoice(new Float32Array(1200)))
  assert.throws(()=>levelVoice(new Float32Array([NaN])))
})

import {learnContext} from './webapp/words.mjs'
test('edited vocabulary keeps names and apostrophes without duplicates or numbers',()=>{
  assert.equal(learnContext("Salom, O'zbekman!",'Salom O‘zbekman, Xiva XIVA 123.','Qo‘qon'),'Qo‘qon, Xiva')
  assert.equal(learnContext('Samarkanga','Samarqandga keldik'),'Samarqandga, keldik')
  assert.equal(learnContext('','uzunroq','a'.repeat(158)),'a'.repeat(158))
})

test('Repeated three-digit separators are grouped only in explicit currency contexts',()=>{
  for(const [input,spaced] of [
    ['Narxi 12,345,678 UZS.','Narxi 12\u202f345\u202f678 UZS.'],
    ['Narxi 12.345.678 UZS.','Narxi 12 345 678 UZS.'],
    ['Narxi 12.345.678 so‘m.','Narxi 12 345 678 so‘m.'],
    ['Narxi −12,345,678 UZS.','Narxi −12 345 678 UZS.'],
    ['Narxi 1,234,567,890 USD.','Narxi 1 234 567 890 USD.'],
    ['Narxi 12.345.678 yevro.','Narxi 12 345 678 yevro.'],
    ['Narxi (12,345,678 EUR).','Narxi (12 345 678 EUR).']
  ])assert.deepEqual(readingPlan(input),readingPlan(spaced),input)
  assert.equal(spokenUz('Narxi 12,345,678 UZS.'),'narxi oʻn ikki million uch yuz qirq besh ming olti yuz yetmish sakkiz soʻm.')
})
test('Ambiguous, malformed, identifier, version, IP and existing reading cases stay frozen',()=>{
  const prior=[
  [
    "Sana 14.02.2027.",
    "sana oʻn toʻrtinchi fevral ikki ming yigirma yettinchi yil."
  ],
  [
    "Foiz 5,05%.",
    "foiz besh butun yuzdan besh foiz."
  ],
  [
    "Harorat −5,5 °C.",
    "harorat minus besh butun oʻndan besh daraja selsiy."
  ],
  [
    "Narxi 12,345 UZS.",
    "narxi oʻn ikki butun mingdan uch yuz qirq besh soʻm."
  ],
  [
    "Narxi 12.345 UZS.",
    "narxi oʻn ikki butun mingdan uch yuz qirq besh soʻm."
  ],
  [
    "Narxi 12,345.678 UZS.",
    "narxi oʻn ikki butun mingdan uch yuz qirq besh,olti yuz yetmish sakkiz soʻm."
  ],
  [
    "Narxi 12,34,567 UZS.",
    "narxi oʻn ikki butun yuzdan oʻttiz toʻrt,besh yuz oltmish yetti soʻm."
  ],
  [
    "Narxi 12,345,678.90 UZS.",
    "narxi oʻn ikki butun mingdan uch yuz qirq besh,olti yuz yetmish sakkiz butun yuzdan toʻqson soʻm."
  ],
  [
    "Narxi 001,234,567 UZS.",
    "narxi bir butun mingdan ikki yuz oʻttiz toʻrt,besh yuz oltmish yetti soʻm."
  ],
  [
    "IP 192.168.001.001 UZS.",
    "ip yuz toʻqson ikki.yuz oltmish sakkiz.bir.bir soʻm."
  ],
  [
    "IP 192.168.100.100.",
    "ip yuz toʻqson ikki.yuz oltmish sakkiz.yuz.yuz."
  ],
  [
    "v12.345.678 UZS.",
    "v12.uch yuz qirq besh.olti yuz yetmish sakkiz soʻm."
  ],
  [
    "ID-12,345,678 UZS.",
    "id-oʻn ikki butun mingdan uch yuz qirq besh,olti yuz yetmish sakkiz soʻm."
  ],
  [
    "ID_12,345,678 UZS.",
    "id_12,uch yuz qirq besh butun mingdan olti yuz yetmish sakkiz soʻm."
  ],
  [
    "12,345,678 UZS-A",
    "oʻn ikki butun mingdan uch yuz qirq besh,olti yuz yetmish sakkiz soʻm-a"
  ],
  [
    "12,345,678 UZSD",
    "oʻn ikki butun mingdan uch yuz qirq besh,olti yuz yetmish sakkiz uzsd"
  ],
  [
    "12,345,678 UZS.2027",
    "oʻn ikki butun mingdan uch yuz qirq besh,olti yuz yetmish sakkiz soʻm.ikki ming yigirma yetti"
  ],
  [
    "12,345,678",
    "oʻn ikki butun mingdan uch yuz qirq besh,olti yuz yetmish sakkiz"
  ],
  [
    "123,456,789,123 UZS.",
    "yuz yigirma uch butun mingdan toʻrt yuz ellik olti,yetti yuz sakson toʻqqiz butun mingdan yuz yigirma uch soʻm."
  ],
  [
    "1.234.567.890.123 UZS.",
    "bir.ikki yuz oʻttiz toʻrt.besh yuz oltmish yetti.sakkiz yuz toʻqson.yuz yigirma uch soʻm."
  ],
  [
    "Narxi 12 345 678 UZS.",
    "narxi oʻn ikki million uch yuz qirq besh ming olti yuz yetmish sakkiz soʻm."
  ],
  [
    "Sana 2027-01-02.",
    "sana ikkinchi yanvar ikki ming yigirma yettinchi yil."
  ]
]
  for(const [input,expected] of prior)assert.equal(readingPlan(input).map(p=>p.text).join(' '),expected,input)
})

import {readFileSync} from 'node:fs'
import {passages} from './webapp/studio.mjs'

test('Actual preview and default synthesis handler dispatch the same grouped-currency plan; original stays raw',async()=>{
  const old={document:globalThis.document,Option:globalThis.Option,harness:globalThis.__currencyHarness}
  const elements=new Map(),calls=[],combined=[]
  const make=()=>({value:'',textContent:'',hidden:false,checked:false,append(){},
    replaceChildren(...items){if(items[0]?.value!==undefined)this.value=items[0].value}})
  const get=id=>{if(!elements.has(id))elements.set(id,make());return elements.get(id)}
  for(const [k,v] of Object.entries({lang:'uz',delivery:'natural',speed:'1',steps:'20'}))get(k).value=v
  globalThis.document={getElementById:get,createElement:make}
  globalThis.Option=class{constructor(label,value){this.label=label;this.value=value}}
  globalThis.__currencyHarness={calls,combined,passages}
  const asModule=s=>'data:text/javascript;charset=utf-8,'+encodeURIComponent(s)
  const realNarration=new URL('./webapp/narration.mjs',import.meta.url).href
  const stubNative=asModule("export const localMode=false,localRequest=()=>{throw Error('unexpected native call')}")
  const stubStudio=asModule("export const passages=globalThis.__currencyHarness.passages,decodeMono=()=>{throw Error('unexpected audio decode')},encodeWav=()=>{throw Error('unexpected audio encode')},combine=async(blobs,plan)=>{globalThis.__currencyHarness.combined.push(plan);return new Blob([new Uint8Array(64)])}")
  const stubEngine=asModule("export const task=fn=>fn(new AbortController().signal),release=()=>{},modelJob=async(tag,path,args)=>{globalThis.__currencyHarness.calls.push({tag,path,args});return new Uint8Array(64)}")
  const stubTools=asModule("export const save=()=>{}")
  try{
    const source=readFileSync(new URL('./webapp/synthesis.mjs',import.meta.url),'utf8')
      .replace("'./native.mjs'",JSON.stringify(stubNative))
      .replace("'./narration.mjs'",JSON.stringify(realNarration))
      .replace("'./studio.mjs'",JSON.stringify(stubStudio))
      .replace("'./engine.mjs'",JSON.stringify(stubEngine))
      .replace("'./tools.js'",JSON.stringify(stubTools))
    await import(asModule(source))
    const raw='Narxi 12,345,678 UZS.'
    const expected=readingPlan('Narxi 12 345 678 UZS.')
    assert.equal(get('voice').value,'uz')
    get('text').value=raw
    get('sayPreview').onclick()
    assert.equal(get('spokenPreview').textContent,expected.map(p=>p.text).join(' '))
    await get('go').onclick()
    assert.deepEqual(combined[0],expected)
    assert.deepEqual(calls.map(c=>c.args.text),expected.map(p=>p.text))
    assert.ok(calls.every(c=>c.tag==='tts-uz'&&c.path==='./voice/speech.mjs'&&c.args.voice==='uz'))
    assert.deepEqual(calls.map(c=>[c.args.speed,c.args.shift,c.args.range]),expected.map(p=>[p.rate,p.shift,p.range]))
    get('delivery').value='original'
    get('sayPreview').onclick()
    assert.equal(get('spokenPreview').textContent,'Oldingi rejim talaffuz lug‘atini ishlatmaydi.')
    await get('go').onclick()
    assert.equal(combined[1],null)
    assert.equal(calls.at(-1).args.text,raw)
    get('text').oninput()
  }finally{
    for(const [key,value] of Object.entries({document:old.document,Option:old.Option,__currencyHarness:old.harness})){
      if(value===undefined)delete globalThis[key]
      else globalThis[key]=value
    }
  }
})
