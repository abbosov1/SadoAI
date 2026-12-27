import {test} from 'node:test'
import assert from 'node:assert/strict'
import {passages,encodeWav} from './webapp/studio.mjs'
import {windows,appendResult} from './webapp/stream.mjs'
import {chapters} from './webapp/documents.mjs'
import {suggestions} from './webapp/words.mjs'
import {subtitles} from './webapp/audio.mjs'
test('A document keeps every word across chapters and synthesis batches',()=>{
  const text='Salom, dunyo! '.repeat(3500).trim(),sections=chapters(text)
  assert.equal(sections.join(' '),text)
  const spoken=sections.flatMap(x=>passages(x))
  assert.ok(spoken.every(p=>p.length<=200))
  assert.equal(spoken.join(' '),text)
})
test('Regional suggestions are opt-in, bounded and preserve punctuation',()=>{
  assert.equal(suggestions('Man, san!', 'tashkent',''),'Men, sen!')
  assert.equal(suggestions('Galdim!', 'khorezm',''),'Keldim!')
  assert.equal(suggestions('Kelutti.', 'fergana',''),'Kelyapti.')
  assert.equal(suggestions('Man, san!', '',''),'Man, san!')
  assert.equal(suggestions('oʻzim', '',"o'zim=shaxsan"),'shaxsan')
})
test('Long audio partitions cover the full input without overlaps and SRT offsets stay absolute',()=>{
  const a=new Float32Array(16000*242+1220)
  const ranges=windows(a)
  assert.equal(ranges[0][0],0)
  assert.equal(ranges.at(-1)[1],a.length)
  assert.ok(ranges.every(([s,e],i)=>e-s<=960000&&(!i||ranges[i-1][1]===s)))
  const chunks=[]
  appendResult(chunks,{text:'One'},0,10)
  appendResult(chunks,{chunks:[{text:'Two',timestamp:[1.25,4.6]}]},240,5)
  assert.match(subtitles({chunks},245),/00:04:01,250 --> 00:04:04,600/)
})
test('Converted PCM has a valid WAV header and silent outputs are discarded',async()=>{
  const wav=encodeWav(Float32Array.of(.02,-.3,.6))
  assert.equal(wav.size,50)
  const a=new DataView(await wav.arrayBuffer())
  assert.equal(a.getUint32(24,true),22050)
  assert.equal(a.getUint32(40,true),6)
  assert.throws(()=>encodeWav(Float32Array.of(0,0)))
})
test('Opt-in name review preserves suffixes, skips ties and respects explicit corrections',()=>{
  const names='Toshkent, Samarqandga'
  assert.equal(suggestions('Toshkentan Samankankya.', '', '',names),'Toshkentdan Samarqandga.')
  assert.equal(suggestions('Samankankya.', '', ''),'Samankankya.')
  assert.equal(suggestions('Nodir', '', '', 'Nodur Nodim'),'Nodir')
  assert.equal(suggestions('Toshkentan', '', 'Toshkentan=Boshqa',names),'Boshqa')
})
