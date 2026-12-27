// CTC prefix beam search. Every extension requires acoustic support. A blank
// separates doubled letters, and alignments come from the best individual path.
const minus=-Infinity
const add=(a,b)=>a===minus?b:b===minus?a:Math.max(a,b)+Math.log1p(Math.exp(-Math.abs(a-b)))
const fold=s=>s.toLowerCase().normalize('NFC').replace(/[ʻʼ’‘'\x60]/gu,"'")
function biasTerms(items,scale){
  const prefixes=new Set(),words=new Set()
  for(const word of fold(items.join(' ').slice(0,3000)).split(/[^a-z']+/u)){
    if(word.length<3||word.length>36)continue
    words.add(word)
    for(let i=2;i<=word.length;i++)prefixes.add(word.slice(0,i))
  }
  const bonus=word=>scale*(words.has(word)?1.35:prefixes.has(word)?Math.min(.88,word.length*.13):0)
  return (text,ch)=>{
    const prev=fold(text.slice(-38)).match(/[a-z']+$/u)?.[0]||''
    if(!/[a-z']/i.test(fold(ch)))return words.has(prev)?0:-bonus(prev)
    return bonus(prev+fold(ch))-bonus(prev)
  }
}
export function decodeCTC(values,frames,tokens,terms=[],width=8,hints=[]){
  const blank=tokens.length,stride=blank+1
  if(!Number.isInteger(frames)||frames<=0||stride*frames>values.length)throw Error('Tanish modeli noto‘g‘ri natija berdi.')
  // A supplied spelling is more specific than a generic regional hint.
  const regional=terms.length?biasTerms(terms,.30):()=>0
  const explicit=hints.length?biasTerms(hints,1):()=>0
  const bonus=(text,ch)=>regional(text,ch)+explicit(text,ch)
  const item=(text,last)=>({text,last,b:minus,n:minus,vb:minus,vn:minus,pb:null,pn:null})
  let beam=[{...item('',blank),b:0,vb:0,score:0}]
  for(let f=0;f<frames;f++){
    const row=values.subarray(f*stride,(f+1)*stride)
    const peak=Math.max(...row)
    if(!Number.isFinite(peak))throw Error('Tanish modeli sonli xato qaytardi.')
    const top=[]
    for(let i=0;i<blank;i++)if(row[i]>=peak-7)top.push(i)
    top.sort((a,b)=>row[b]-row[a])
    top.length=Math.min(8,top.length)
    const pool=new Map()
    function get(s,id){
      if(!pool.has(s))pool.set(s,item(s,id))
      return pool.get(s)
    }
    for(const h of beam){
      const here=get(h.text,h.last)
      const fromBlank=h.vb>=h.vn, v=fromBlank?h.vb:h.vn, path=fromBlank?h.pb:h.pn
      here.b=add(here.b,h.score+row[blank])
      if(v+row[blank]>here.vb){here.vb=v+row[blank];here.pb=path}
      if(h.last!==blank){
        const repeat=row[h.last]
        here.n=add(here.n,h.n+repeat)
        if(h.vn+repeat>here.vn){here.vn=h.vn+repeat;here.pn=h.pn}
      }
      for(const k of top){
        const same=k===h.last
        const p=same?h.b:h.score
        if(p===minus)continue
        const ch=tokens[k],cost=row[k]+bonus(h.text,ch)
        const next=get(h.text+ch,k), best=(same?h.vb:v)+cost
        next.n=add(next.n,p+cost)
        if(best>next.vn){
          next.vn=best
          next.pn={prev:same?h.pb:path,frame:f,ch}
        }
      }
    }
    for(const entry of pool.values())entry.score=add(entry.b,entry.n)
    beam=[...pool.values()].sort((a,b)=>b.score-a.score).slice(0,width)
  }
  const h=beam[0],alignment=[]
  for(let p=h.vb>=h.vn?h.pb:h.pn;p;p=p.prev)alignment.push({ch:p.ch,frame:p.frame})
  return {text:h.text.trim(),alignment:alignment.reverse()}
}
// Break captions near punctuation, pauses or a six second line limit.
// Keep sub-word times internal. Frame timestamps are approximate.
export function captions(alignment,frames,seconds,offset=0){
  const words=[]
  let word
  for(const {ch,frame} of alignment){
    if(/\s/u.test(ch)){word=null;continue}
    const t=seconds*frame/frames
    if(!word){word={start:t,text:''};words.push(word)}
    word.text+=ch
    word.end=Math.min(seconds,t+seconds/frames)
  }
  const out=[]
  for(const w of words){
    let cue=out.at(-1)
    if(!cue||/[.?!]$/u.test(cue.text)||w.start-cue.end>.65||w.end-cue.start>6||cue.text.length+w.text.length>72){
      cue={text:'',start:w.start}
      out.push(cue)
    }
    cue.text+=(cue.text?' ':'')+w.text
    cue.end=w.end
  }
  return out.map(({text,start,end},i)=>({
    text,timestamp:[offset+Math.max(0,start-.10,((out[i-1]?.end??-Infinity)+start)/2),offset+Math.min(seconds,end+.20,((out[i+1]?.start??Infinity)+end)/2)]
  }))
}
