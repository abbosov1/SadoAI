import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {captureReceipt,captureLabel,liveLocal} from './webapp/stream.mjs'

test('capture receipt reads only two booleans and never exposes device metadata',()=>{
  let count=0
  const stream={getAudioTracks:()=>[{getSettings:()=>({
    get noiseSuppression(){count++;return false},echoCancellation:true,
    get deviceId(){throw Error('must not read')},get groupId(){throw Error('must not read')}
  })}]}
  assert.deepEqual(captureReceipt('recorded',stream),{kind:'recorded',noiseSuppression:false,echoCancellation:true})
  assert.equal(count,1)
  for(const stream of [undefined,{}, {getAudioTracks:()=>[]},
    {getAudioTracks(){throw Error('unavailable')}},
    {getAudioTracks:()=>[{getSettings(){throw Error('unsupported')}}]}]){
    assert.deepEqual(captureReceipt('live',stream),{kind:'live',noiseSuppression:null,echoCancellation:null})
  }
  assert.deepEqual(captureReceipt('live',{getAudioTracks:()=>[{getSettings:()=>({
    noiseSuppression:'false',get echoCancellation(){throw Error('unknown')}
  })}]}),{kind:'live',noiseSuppression:null,echoCancellation:null})
  assert.match(captureLabel(captureReceipt('recorded',stream),false),/Ilova filtri: o‘chirilgan.*shovqin kamaytirish: o‘chirilgan.*Aks-sado bekor qilish: yoqilgan.*OS ishlovi noma’lum/)
  assert.match(captureLabel(captureReceipt('upload'),true),/Yuklangan audio.*yoqilgan.*ishlovi noma’lum/)
})
// Execute the exact controller with injected DOM, streams, file decoder and model.
function controller(){
  const elements=new Map(), el=id=>{
    if(!elements.has(id))elements.set(id,{value:'',textContent:'',dataset:{},files:[],hidden:false,checked:false,
      pause(){},replaceChildren(){},addEventListener(){},dispatchEvent(){}})
    return elements.get(id)
  }
  el('audioLang').value='en';el('asrSize').value='tiny'
  let flags={noiseSuppression:true,echoCancellation:false},stops=0,permissionCalls=0,requests=[],rejectDecode=false,cancelDecode=false,ac
  const track={getSettings:()=>({...flags,deviceId:'secret'}),stop(){stops++;flags={}}}
  const stream={getTracks:()=>[track],getAudioTracks:()=>[track]}
  const nav={mediaDevices:{async getUserMedia(options){permissionCalls++;requests.push(options);return stream}}}
  class Recorder{
    constructor(){this.mimeType='audio/wav';this.stream=stream}
    start(){this.state='recording'}
    stop(){this.state='inactive';this.ondataavailable({data:new Blob(['test'])});this.onstop()}
  }
  const run=(fn)=>{ac=new AbortController();return fn(ac.signal).catch(()=>{})}
  const src=readFileSync(new URL('./webapp/transcribe.js',import.meta.url),'utf8').replace(/^import .*$/gm,'')
  const args={document:{getElementById:el,hidden:false},navigator:nav,window:{addEventListener(){}},
    URL:{createObjectURL:()=> 'blob:test',revokeObjectURL(){}},MediaRecorder:Recorder,setTimeout:()=>1,clearTimeout(){},
    localMode:false,installNative(){},installReader(){},installGlossary(){},release(){},
    fetch:async()=>({ok:true,blob:async()=>new Blob(['sample'])}),task:run,
    transcribeFile:async()=>{if(rejectDecode)throw Error('decode');if(cancelDecode)ac.abort();return {result:{text:'',chunks:[]},seconds:1}},
    liveLocal:async()=>({result:{text:'',chunks:[]},seconds:1,capture:captureReceipt('live',{getAudioTracks:()=>[{getSettings:()=>({noiseSuppression:false,echoCancellation:true})}]})}),
    captureReceipt,captureLabel,summary:()=>[],save(){},subtitles:()=>null}
  new Function(...Object.keys(args),src)(...Object.values(args))
  return {el,requests,get stops(){return stops},get permissionCalls(){return permissionCalls},fail(){rejectDecode=true},cancel(){cancelDecode=true}}
}
test('actual controller preserves recorded flags after stop, repeat, replacement and failed result',async()=>{
  const c=controller(),e=c.el
  await e('mic').onclick();await e('mic').onclick()
  assert.equal(c.permissionCalls,1);assert.equal(c.stops,1)
  assert.deepEqual(c.requests,[{audio:{channelCount:1,echoCancellation:true,noiseSuppression:true}}])
  await e('transcribe').onclick()
  assert.match(e('captureReceipt').textContent,/Mikrofon yozuvi.*Ilova filtri: o‘chirilgan.*shovqin kamaytirish: yoqilgan.*Aks-sado bekor qilish: o‘chirilgan/)
  e('denoise').checked=true;await e('transcribe').onclick()
  assert.match(e('previousCaptureReceipt').textContent,/Ilova filtri: o‘chirilgan/)
  assert.match(e('captureReceipt').textContent,/Ilova filtri: yoqilgan/)
  e('clip').onchange({target:{files:[new Blob(['upload'])]}})
  assert.equal(e('captureReceipt').textContent,'');assert.equal(e('previousCaptureReceipt').textContent,'')
  await e('transcribe').onclick();assert.match(e('captureReceipt').textContent,/Yuklangan audio/)
  e('sampleAudio').onclick();await e('transcribe').onclick();assert.match(e('captureReceipt').textContent,/Ichki namuna/)
  await e('live').onclick();assert.match(e('captureReceipt').textContent,/Mahalliy jonli mikrofon.*shovqin kamaytirish: o‘chirilgan/)
  c.cancel();await e('transcribe').onclick();assert.equal(e('captureReceipt').textContent,'');assert.equal(e('recognizedBy').dataset.outcome,'cancelled')
  c.fail();await e('transcribe').onclick();assert.equal(e('captureReceipt').textContent,'');assert.equal(e('recognizedBy').dataset.outcome,'failed')
  assert.equal(c.permissionCalls,1)
})

test('actual local live loop reports before stop and cancellation rejects without receipt',async()=>{
  const src=readFileSync(new URL('./webapp/stream.mjs',import.meta.url),'utf8').replace(/^import .*$/gm,'').replace(/export (async )?function/g,(_,a)=>(a||'')+'function')
  for(const cancel of [false,true]){
    let stopped=false,reads=0,requests=0,node,finish={},ac=new AbortController()
    const track={getSettings(){assert.equal(stopped,false);reads++;return {noiseSuppression:false,echoCancellation:true}},stop(){stopped=true}}
    const stream={getTracks:()=>[track],getAudioTracks:()=>[track]}
    class Context{
      sampleRate=16000;audioWorklet={addModule:async()=>{}}
      async resume(){} async close(){} createMediaStreamSource(){return {connect(){},disconnect(){}}}
    }
    class Node{
      constructor(){node=this;this.port={postMessage:()=>this.port.onmessage({data:null})}}
      connect(){} disconnect(){}
    }
    const navigator={mediaDevices:{async getUserMedia(opts){requests++;assert.deepEqual(opts,{audio:{channelCount:1,noiseSuppression:true,echoCancellation:true}});return stream}}}
    const live=new Function('AudioContext','AudioWorkletNode','navigator','audible',src+';return liveLocal')(Context,Node,navigator,()=>false)
    const result=live(ac.signal,()=>{throw Error('unexpected inference')},()=>{},finish,()=>{})
    for(let i=0;i<20&&!finish.onclick;i++)await Promise.resolve()
    assert.equal(typeof finish.onclick,'function')
    if(cancel){ac.abort();await assert.rejects(result,{name:'AbortError'})}
    else{finish.onclick();assert.deepEqual((await result).capture,{kind:'live',noiseSuppression:false,echoCancellation:true})}
    assert.equal(reads,1);assert.equal(requests,1);assert.equal(stopped,true);assert.equal(finish.onclick,null)
  }
})
