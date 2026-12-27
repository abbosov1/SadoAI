// Optional writing assistance. Neither these suggestions nor manual corrections
// are treated as model predictions. No personal glossary is sent or persisted.
const regional={
  tashkent:{kevotti:'kelyapti',ketvotti:'ketyapti',qivotti:'qilyapti',man:'men',san:'sen','bo‘pti':'bo‘libdi'},
  fergana:{kevotibdi:'kelyapti',kelutti:'kelyapti',borutti:'boryapti',qilutti:'qilyapti',qanaqa:'qanday'},
  khorezm:{galdi:'keldi',galaman:'kelaman',galdiya:'keldi',geldingmi:'keldingmi',san:'sen',man:'men',galdim:'keldim',getdi:'ketdi'}
}
const key=s=>s.toLowerCase().normalize('NFC').replace(/[‘’ʻʼ'’\x60]/gu,"'")
export function suggestions(text,region,entries){
  const words=new Map(Object.entries(regional[region]||{}).map(([k,v])=>[key(k),v]))
  for(const row of entries.split('\n').slice(0,60)){
    const [a,b]=row.split('=').map(s=>s.trim())
    if(a&&b&&a.length<=64&&b.length<=80)words.set(key(a),b)
  }
  return text.replace(/[\p{L}\p{M}‘’ʻʼ'\x60]+/gu,w=>{
    const v=words.get(key(w))
    if(!v)return w
    return w[0]===w[0].toUpperCase()?v[0].toUpperCase()+v.slice(1):v
  })
}
export function installGlossary(){
  const el=id=>document.getElementById(id)
  el('reviewText').onclick=()=>{
    const old=el('script').value
    const updated=suggestions(old,el('region').value,el('terms').value)
    el('previewWords').textContent=old===updated?'Mos so‘z topilmadi. Shaxsiy lug‘atga juftlik qo‘shing.':updated
    el('adoptWords').hidden=old===updated
    el('adoptWords').onclick=()=>{
      if(el('script').value!==old)return
      el('script').value=updated;el('script').dispatchEvent(new Event('input'))
      el('progress').textContent='Tahrir qabul qilindi. Asl transkripsiya o‘zgarmadi.'
    }
  }
  for(const id of ['terms','region','script','audioLang','clip'])el(id).addEventListener('input',()=>{
    el('previewWords').textContent='';el('adoptWords').hidden=true
  })
}
