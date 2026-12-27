// Optional writing assistance. Neither these suggestions nor manual corrections
// are treated as model predictions. No personal glossary is sent or persisted.
const regional={
  tashkent:{kevotti:'kelyapti',ketvotti:'ketyapti',qivotti:'qilyapti',man:'men',san:'sen','bo‘pti':'bo‘libdi'},
  fergana:{kevotibdi:'kelyapti',kelutti:'kelyapti',borutti:'boryapti',qilutti:'qilyapti',qanaqa:'qanday'},
  khorezm:{galdi:'keldi',galaman:'kelaman',galdiya:'keldi',geldingmi:'keldingmi',san:'sen',man:'men',galdim:'keldim',getdi:'ketdi'}
}
// Spoken forms are evidence for the decoder. Written equivalents are used
// separately for a review that the listener may accept or reject.
const stems={ke:'kel',ket:'ket',bor:'bor',qi:'qil',ayt:'ayt','ko‘r':'ko‘r','o‘qi':'o‘qi',yoz:'yoz',ishla:'ishla',ol:'ol',ber:'ber',tur:'tur'}
for(const [stem,root] of Object.entries(stems)){
  for(const [end,standard] of [['mman','man'],['man','man'],['ssan','san'],['tti','ti'],['mmiz','miz'],['ssiz','siz'],['ttila','tilar']]){
    regional.tashkent[stem+'vo'+end]=root+'yap'+standard
  }
}
for(const root of ['kel','bor','ket','qil','ayt','ol','ber','tur','yoz','ko‘r']){
  regional.fergana[root+'utti']=root+'yapti'
}
for(const [spoken,formal] of [['gal','kel'],['get','ket'],['go‘r','ko‘r']]){
  for(const ending of ['dim','ding','di','dik','dilar','aman','asan','adi','amiz','asiz','ish','moq','gan','dingmi','dimi'])
    regional.khorezm[spoken+ending]=formal+ending
}
const places={
  tashkent:'Toshkent Chilonzor Sergeli Yunusobod Olmazor Bektemir Yashnobod Chorsu',
  fergana:'Farg‘ona Marg‘ilon Qo‘qon Rishton Quva Buvayda Oltiariq',
  khorezm:'Xorazm Urganch Xiva Hazorasp Shovot Gurlan Xonqa'
}
export function spokenTerms(region='',entries=''){
  const custom=entries.split('\n').slice(0,60).map(row=>row.split('=')[0].trim()).filter(x=>x.length<=64)
  const known=Object.hasOwn(regional,region)?Object.keys(regional[region]):[]
  return [places[region]||'',...known,...custom].filter(Boolean)
}
const key=s=>s.toLowerCase().normalize('NFC').replace(/[‘’ʻʼ'’\x60]/gu,"'")
// Only names supplied by this visitor can be candidates. Keep exact spellings
// and skip ambiguous matches. Limit work to short words with a common prefix.
function distance(a,b){
  let prev=Array.from({length:b.length+1},(_,i)=>i)
  for(let i=1;i<=a.length;i++){
    const row=[i]
    for(let j=1;j<=b.length;j++){
      row.push(Math.min(row[j-1]+1,prev[j]+1,prev[j-1]+Number(a[i-1]!==b[j-1])))
    }
    prev=row
  }
  return prev[b.length]
}
function nameMatcher(context){
  const candidates=new Map(),memo=new Map(),provided=new Set()
  for(const name of context.slice(0,160).split(/[,;\s]+/u)){
    if(name.length<5||name.length>32||!/^[\p{L}‘’ʻʼ'\x60]+$/u.test(name))continue
    provided.add(key(name))
    for(const end of ['','ga','dan','da','ni','ning'])candidates.set(key(name)+end,name+end)
  }
  return word=>{
    if(!candidates.size||word.length<5||word.length>35||candidates.has(word))return
    if(memo.has(word))return memo.get(word)
    let best=Infinity,option
    for(const [candidate,result] of candidates){
      if(word.slice(0,3)!==candidate.slice(0,3)||Math.abs(candidate.length-word.length)>2)continue
      const edits=distance(word,candidate)
      const d=edits+(provided.has(candidate)?0:0.25)
      if(edits>Math.floor(Math.min(word.length,candidate.length)*.37))continue
      if(d===best)option=undefined
      if(d<best){best=d;option=result}
    }
    memo.set(word,option)
    return option
  }
}
export function suggestions(text,region,entries,context=''){
  const match=nameMatcher(context)
  const words=new Map(Object.entries(regional[region]||{}).map(([k,v])=>[key(k),v]))
  for(const row of entries.split('\n').slice(0,60)){
    const [a,b]=row.split('=').map(s=>s.trim())
    if(a&&b&&a.length<=64&&b.length<=80)words.set(key(a),b)
  }
  return text.replace(/[\p{L}\p{M}‘’ʻʼ'\x60]+/gu,w=>{
    const v=words.get(key(w))||match(key(w))
    if(!v)return w
    return w[0]===w[0].toUpperCase()?v[0].toUpperCase()+v.slice(1):v
  })
}
export function installGlossary(){
  const el=id=>document.getElementById(id)
  el('reviewText').onclick=()=>{
    const old=el('script').value
    const uz=el('audioLang').value==='uz'
    const updated=suggestions(old,uz?el('region').value:'',el('terms').value,uz?el('context').value:'')
    el('previewWords').textContent=old===updated?'Mos so‘z topilmadi. Shaxsiy lug‘atga juftlik qo‘shing.':updated
    el('adoptWords').hidden=old===updated
    el('adoptWords').onclick=()=>{
      if(el('script').value!==old)return
      el('script').value=updated;el('script').dispatchEvent(new Event('input'))
      el('progress').textContent='Tahrir qabul qilindi. Asl transkripsiya o‘zgarmadi.'
    }
  }
  for(const id of ['terms','context','region','script','audioLang','clip'])el(id).addEventListener('input',()=>{
    el('previewWords').textContent='';el('adoptWords').hidden=true
  })
}

// Explicit, session-only vocabulary hints. Never include unrelated numeric data.
export function learnContext(before, after, current=''){
  const words=text=>text.match(/[\p{L}]+(?:[‘’ʻʼ'\x60][\p{L}]+)*[‘’ʻʼ'\x60]?/gu)||[]
  const known=new Set([...words(before),...words(current)].map(key))
  let value=current.trim()
  for(const word of words(after)){
    if(known.has(key(word))||word.length<3||word.length>32)continue
    const next=value?value+', '+word:word
    if(next.length>160)continue
    known.add(key(word))
    value=next
  }
  return value
}
