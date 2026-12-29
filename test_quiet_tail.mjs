import {test} from 'node:test'
import assert from 'node:assert/strict'
import {levelVoice} from './webapp/narration.mjs'
import {combine} from './webapp/studio.mjs'

const rate=24000, frame=480
function fixture({lead=4800,gap=24000,tail=.003,trail=0}={}){
  const start=lead+4800+gap, count=tail?2400:0
  const samples=new Float32Array(start+count+trail)
  const tone=(offset,n,amplitude,hz)=>{
    for(let i=0;i<n;i++) samples[offset+i]=amplitude*Math.sin(2*Math.PI*hz*i/rate)
  }
  tone(lead,4800,.7,350)
  tone(start,count,tail,2000)
  return {samples,start,count}
}
function kept({start,count},audio){
  const offset=audio.byteOffset/Float32Array.BYTES_PER_ELEMENT
  return Math.max(0, Math.min(start+count,offset+audio.length)-Math.max(start,offset))
}
const peak=a=>a.reduce((p,x)=>Math.max(p,Math.abs(x)),0)

// Test-only no-trim comparison: current high-pass, gain, limiter and fade math,
// with only the edge slicing disabled. This is not a production candidate.
function fullLengthControl(input){
  const a=input.slice(), energy=[]
  const hp=Math.exp(-2*Math.PI*45/rate)
  let peak=0,prev=0,y=0
  for(let i=0;i<a.length;i++){
    const x=a[i]
    y=hp*(y+x-prev);prev=x;a[i]=y
    peak=Math.max(peak,Math.abs(y))
  }
  for(let i=0;i<a.length;i+=frame){
    const end=Math.min(i+frame,a.length)
    let sum=0
    for(let j=i;j<end;j++)sum+=a[j]**2
    energy.push(Math.sqrt(sum/(end-i)))
  }
  const active=energy.filter(x=>x>=peak*.028).sort((a,b)=>a-b)
  const level=active[Math.floor(active.length*.7)]||peak
  const gain=Math.min(.14/level,1.12/peak,8),fade=Math.round(.005*rate)
  for(let i=0;i<a.length;i++){
    const v=a[i]*gain,abs=Math.abs(v)
    const limited=abs<.78?v:Math.sign(v)*(.78+.15*Math.tanh((abs-.78)/.15))
    a[i]=limited*Math.min(1,i/fade,(a.length-i-1)/fade)
  }
  return a
}

test('Synthetic quiet-tail diagnostic reports source-frame retention without treating loss as desirable',t=>{
  const cases=[
    ['separated weak',fixture()],
    ['separated louder',fixture({tail:.015})],
    ['adjacent weak',fixture({lead:0,gap:0,tail:.001})]
  ]
  const counts=[]
  for(const [name,f] of cases){
    const actual=levelVoice(f.samples.slice(),rate), control=fullLengthControl(f.samples)
    const offset=actual.byteOffset/4
    const retained=kept(f,actual)
    counts.push(retained)
    t.diagnostic(`${name}: current ${retained}/${f.count} source marker frames, no-trim ${kept(f,control)}/${f.count}; current output ${actual.length} frames`)
    assert.ok(retained>=0&&retained<=f.count)
    assert.equal(kept(f,control),f.count)
    assert.ok(peak(control.subarray(f.start,f.start+f.count))>0)
    assert.ok(peak(actual)<.93&&peak(control)<.93)
    // Away from fade boundaries both versions use the same waveform/level.
    const i=Math.max(offset+240,240)
    assert.ok(i-offset<actual.length-240)
    assert.equal(actual[i-offset],control[i])
  }
  // Positive control: clear marker retained, and the adjacent marker must not
  // regress below its measured baseline. Weak separated losses are printed,
  // not required for a test to pass after improvement.
  assert.equal(counts[1],2400)
  assert.ok(counts[2]>=1920)
})

test('Ordinary silent edges trim, while pure silence and nonfinite audio reject',()=>{
  const f=fixture({gap:0,tail:0,trail:4800})
  const a=levelVoice(f.samples.slice(),rate)
  assert.ok(a.length<f.samples.length)
  assert.ok(a.byteOffset/4<=4800&&a.byteOffset/4+a.length>=9600)
  assert.equal(a[0],0)
  assert.equal(a.at(-1),0)
  assert.throws(()=>levelVoice(new Float32Array(rate),rate),/Ovoz hosil bo/)
  assert.throws(()=>levelVoice(Float32Array.of(NaN,1),rate),/yaroqsiz/)
})

test('WAV combine uses planned leveler and exact pause, original bypasses it',async()=>{
  const old=globalThis.OfflineAudioContext
  class PCMDecodeStub {
    constructor(channels,length,sampleRate){assert.equal(sampleRate,rate)}
    async decodeAudioData(bytes){
      const a=new Float32Array(bytes)
      return {numberOfChannels:1,getChannelData:()=>a}
    }
  }
  globalThis.OfflineAudioContext=PCMDecodeStub
  try{
    // Input Blob contains synthetic Float32 PCM, decoded by the stub only.
    // Output is the actual combine-generated WAV, not a model/browser test.
    for(const f of [fixture(),fixture({tail:.015})]){
      const source=new Blob([f.samples])
      const processed=levelVoice(f.samples.slice(),rate)
      assert.equal(await combine([source]),source)
      const gap=6720, planned=await combine([source,source],[{pause:.28},{pause:.28}])
      const original=await combine([source,source])
      const check=async(blob,chunk,spacing)=>{
        const bytes=await blob.arrayBuffer(), view=new DataView(bytes)
        assert.equal(view.getUint32(24,true),rate)
        assert.equal(view.getUint32(40,true),(2*chunk.length+spacing)*2)
        assert.equal(bytes.byteLength,44+(2*chunk.length+spacing)*2)
        const sample=i=>view.getInt16(44+i*2,true)
        for(let i=0;i<spacing;i++)assert.equal(sample(chunk.length+i),0)
        for(let i=0;i<chunk.length;i++){
          const expected=Math.round(Math.max(-1,Math.min(1,chunk[i]))*32767)||0
          assert.equal(sample(i),expected)
          assert.equal(sample(chunk.length+spacing+i),expected)
        }
      }
      await check(planned,processed,gap)
      await check(original,f.samples,4800)
    }
  }finally{
    if(old===undefined)delete globalThis.OfflineAudioContext
    else globalThis.OfflineAudioContext=old
  }
})
