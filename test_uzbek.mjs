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
