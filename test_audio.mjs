import {suppressNoise} from './webapp/denoise.mjs'
import {test} from 'node:test'
import assert from 'node:assert/strict'
import {mono,subtitles,splitText} from './webapp/audio.mjs'
import {prepareRu,prepareUz} from './webapp/voice/prepare.mjs'
import {normalizeText,phonemize} from './webapp/voice/uz-frontend.mjs'
import {measure,summary} from './webapp/quality.mjs'

function buffer(...channels){
  return {length:channels[0].length,sampleRate:16000,numberOfChannels:channels.length,
    getChannelData:i=>channels[i]}
}
test('Quiet stereo, opposite phase and DC offsets',()=>{
  const voice=Float32Array.from({length:800},(_,i)=>.001*Math.sin(i/8))
  const result=mono(buffer(voice,voice.map(x=>-x+.01)))
  assert.ok(Math.max(...result)>.005)
  assert.ok(Math.abs(result.reduce((x,y)=>x+y,0))<.001)
  assert.ok(Math.max(...mono(buffer(voice.map(x=>x*1500))))<=.94)
})
test('Rejects silence, a transient click, invalid PCM and long input',()=>{
  const click=new Float32Array(16000)
  click[0]=1
  for(const data of [click,new Float32Array(1600).fill(.1),Float32Array.of(NaN)]){
    assert.throws(()=>mono(buffer(data)))
  }
  assert.throws(()=>mono({...buffer(click),length:181*16000}))
})
test('SRT intervals are ordered, clamped and never silently lose words',()=>{
  const chunks=[{text:'Bir',timestamp:[-1,null]},{text:'Ikki',timestamp:[1.5,3]}]
  const result=subtitles({chunks},2)
  assert.match(result,/00:00:00,000 --> 00:00:01,500\nBir/)
  assert.match(result,/00:00:01,500 --> 00:00:02,000\nIkki/)
  chunks[1].timestamp=[3,4]
  assert.match(subtitles({chunks,text:'Bir Ikki'},2),/00:00:02,000\nBir Ikki/)
  assert.throws(()=>subtitles({chunks:[]},1))
})
test('Uzbek dates, negative decimals, apostrophes and Russian plurals',()=>{
  const words=normalizeText(prepareUz('26.12.2026 kuni −4.5%'))
  assert.match(words,/dekabr/)
  assert.match(words,/minus .*butun .*foiz/)
  assert.deepEqual(phonemize('O‘zbekiston').ids,phonemize("O'zbekiston").ids)
  assert.doesNotThrow(()=>normalizeText(prepareUz('1234567890123456')))
  assert.equal(prepareRu('−1,02%'),'минус одна целая две сотых процента')
  assert.equal(prepareRu('−21% и 12%'),'минус двадцать один процент и двенадцать процентов')
})
test('Segmentation retains the entire input',()=>{
  const text='Salom. Bugun Toshkentda havo juda yaxshi!'
  const parts=splitText(text,12)
  assert.equal(parts.join(' '),text)
  assert.ok(parts.every(x=>x.length<=12))
  assert.throws(()=>splitText('abcdefghijklmnop',10))
})
test('WER groups remain separate and use all reference words',()=>{
  const a={lang:'uz',condition:'noise',normalized:true,...measure('a','b')}
  const b={...a,...measure('a b c','a b c')}
  const groups=summary([a,b,{...b,condition:'clean'},{...a,normalized:false},{...a,model:'base'}])
  assert.equal(groups.length,4)
  assert.equal(groups[0].edits/groups[0].total,.25)
})

test('Stationary noise reduction retains duration and the voiced region',()=>{
  let seed=417
  const raw=Float32Array.from({length:32000},(_,i)=>{
    seed=seed*16807%2147483647
    return .04*(seed/2147483647-.5)+(i>8000&&i<25000 ? .4*Math.sin(i*.3):0)
  })
  const out=suppressNoise(raw)
  const rms=x=>Math.sqrt(x.reduce((a,b)=>a+b*b,0)/x.length)
  assert.equal(out.length,raw.length)
  assert.ok(out.every(Number.isFinite))
  assert.ok(rms(out.slice(0,7000))<rms(raw.slice(0,7000))*.8)
  assert.ok(rms(out.slice(9000,23000))>.25)
  assert.ok(rms(out.slice(9000,23000).map((x,i)=>x-raw[i+9000]))<.03)
  assert.deepEqual(suppressNoise(new Float32Array(8000)),new Float32Array(8000))
})
