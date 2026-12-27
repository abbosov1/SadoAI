import {test} from 'node:test'
import assert from 'node:assert/strict'
import {windows,appendResult,transcribeFile} from './webapp/stream.mjs'
import {subtitles} from './webapp/audio.mjs'
import {readDocument} from './webapp/documents.mjs'

function readSrt(srt){
  const ms=t=>t.split(/[:,]/).map(Number).reduce((a,b,i)=>a+b*[3600000,60000,1000,1][i],0)
  return srt.trim().split('\n\n').map((block,i)=>{
    const [n,line,...text]=block.split('\n')
    assert.equal(+n,i+1)
    return {time:line.split(' --> ').map(ms),text:text.join(' ')}
  })
}
test('A malformed timestamp collapses only its recognition window, not an entire recording',async()=>{
  // Inject decoded PCM and controlled model results at the public file entry
  // point. This tests export and segmentation, not speech recognition accuracy.
  const a=Float32Array.from({length:132*16000},(_,i)=>.07*Math.sin(i*.05))
  const ranges=windows(a)
  assert.equal(ranges.length,3)
  const bounds=ranges.map(([s,e])=>[Math.round(s/16),Math.round(e/16)])
  const good=[[{text:'Toshkent',timestamp:[1,3]},{text:'sakkizda',timestamp:[4,5]}],
    [{text:'Samarqand',timestamp:[1,3]},{text:'−5 foiz',timestamp:[4,5]}],
    [{text:'Yakun',timestamp:[1,3]},{text:'2026',timestamp:[4,5]}]]
  const mixed=[
    good[1],
    [{...good[1][0],timestamp:[0,0]},good[1][1]], // possible padding-clamp shape
    [{...good[1][0],timestamp:[-1,-.5]},good[1][1]], // outside the window
    [good[1][0],{...good[1][1],timestamp:[999,1000]}],
    [{...good[1][0],timestamp:[1.0001,1.0002]},good[1][1]], // both round to 1 s
    [good[1][0],{...good[1][1],timestamp:[2,2.5]}] // fully overlapped
  ]
  const original=globalThis.OfflineAudioContext
  globalThis.OfflineAudioContext=class {
    async decodeAudioData(){return {duration:132,numberOfChannels:1,getChannelData:()=>a}}
  }
  try{
    for(const [index,middle] of mixed.entries()){
      let i=0
      const {result,seconds}=await transcribeFile(new Blob(['fixture']),async()=>({chunks:[good[0],middle,good[2]][i++]}),new AbortController().signal,()=>{})
      assert.equal(i,3)
      const srt=subtitles(result,seconds),rows=readSrt(srt)
      assert.equal(rows.length,index?5:6,'window '+index+' cue count')
      const expected=good.map((group,i)=>group.map(c=>({text:c.text,time:c.timestamp.map(t=>Math.round(ranges[i][0]/16+t*1000))})))
      assert.deepEqual(rows.slice(0,2),expected[0])
      assert.deepEqual(rows.slice(-2),expected[2])
      if(index)assert.deepEqual(rows[2],{text:'Samarqand −5 foiz',time:bounds[1]})
      else assert.deepEqual(rows.slice(2,4),expected[1])
      assert.equal(rows.map(c=>c.text).join(' '),'Toshkent sakkizda Samarqand −5 foiz Yakun 2026')
      for(const [i,c] of rows.entries()){
        assert.ok(c.time[1]>c.time[0]&&c.time[1]<=seconds*1000)
        if(i)assert.ok(c.time[0]>=rows[i-1].time[1])
      }
      const file=Object.assign(new Blob([srt]),{name:'sado.srt'})
      assert.equal(await readDocument(file),result.text)
    }
  }finally{
    if(original===undefined)delete globalThis.OfflineAudioContext
    else globalThis.OfflineAudioContext=original
  }
})
test('Recognition-window fallback is also applied to live dictation offsets',()=>{
  const chunks=[]
  appendResult(chunks,{chunks:[{text:'Сначала',timestamp:[1,2]}]},0,5)
  appendResult(chunks,{chunks:[{text:'сто',timestamp:[0,0]},{text:'двадцать',timestamp:[2,3]}]},5,5)
  appendResult(chunks,{text:'done'},10,5)
  assert.deepEqual(readSrt(subtitles({chunks},15)),[
    {text:'Сначала',time:[1000,2000]},{text:'сто двадцать',time:[5000,10000]},{text:'done',time:[10000,15000]}
  ])
})
test('Empty windows stay empty and valid overlap normalization is unchanged',()=>{
  const chunks=[]
  appendResult(chunks,{text:' '},0,5)
  assert.deepEqual(chunks,[])
  appendResult(chunks,{chunks:[{text:'Start',timestamp:[.1,2]},{text:'End',timestamp:[1.5,4]}]},5,5)
  assert.deepEqual(chunks,[
    {text:'Start',timestamp:[5.1,7]},{text:'End',timestamp:[6.5,9]}
  ])
  assert.deepEqual(readSrt(subtitles({chunks},10)),[
    {text:'Start',time:[5100,7000]},{text:'End',time:[7000,9000]}
  ])
})
