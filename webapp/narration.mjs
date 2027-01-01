import {prepareUz} from './voice/prepare.mjs'
import {normalizeText,phonemize} from './voice/uz-frontend.mjs'

const acronyms={AQSH:'Amerika Qo‘shma Shtatlari',BMT:'be em te',PDF:'pi di ef',IT:'ay ti',AI:'ey ay',API:'ey pi ay',USB:'yu es bi',SMS:'es em es',HTML:'eych ti em el',UZS:'so‘m',USD:'dollar',EUR:'yevro',GB:'gigabayt',MB:'megabayt',TB:'terabayt'}
const units={'km/soat':'kilometr soatiga','km/h':'kilometr soatiga','m/s':'metr sekundiga','m²':'kvadrat metr','m³':'kub metr','km²':'kvadrat kilometr','km':'kilometr','mm':'millimetr','kg':'kilogramm','sm':'santimetr','ml':'millilitr','mg':'milligramm','kVt':'kilovatt','m':'metr','g':'gramm','l':'litr'}
const digits=['nol','bir','ikki','uch','toʻrt','besh','olti','yetti','sakkiz','toʻqqiz']
export function spokenUz(raw,dictionary=''){
  const key=s=>s.toLowerCase().normalize('NFC').replace(/[’‘ʻʼ\x60]/gu,"'")
  const names=new Map()
  for(const line of dictionary.slice(0,1600).split('\n').slice(0,30)){
    const [a,b]=line.split('=').map(x=>x.trim())
    if(a&&b&&b.length<=60)names.set(key(a),b)
  }
  let text=raw.normalize('NFC').replace(/[\u202f\u00a0]/gu,' ')
    // Currency suffix disambiguates repeated three-digit groups before decimal expansion.
    // Recognize the same currency suffixes in Uzbek Latin and Cyrillic.
    // Leave single/mixed separators, identifiers, and IPv4-like dot tokens unchanged.
    .replace(/(^|[\s(])([-−]?)([1-9]\d{0,2}([,.])\d{3}(?:\4\d{3}){1,2})(?= +(?:UZS|USD|EUR|so[’‘ʻʼ'\x60]m|dollar|yevro|[сС][ўЎ][мМ]|[дД][оО][лЛ][лЛ][аА][рР]|[еЕ][вВ][рР][оО])(?=$|[\s,;:!?)]|\.(?=\s|$)))/gu,
      (raw,lead,sign,amount,sep)=>{
        const groups=amount.split(sep),joined=groups.join('')
        if(joined.length>=12||sep==='.'&&groups.length===4&&groups.every(x=>+x<=255))return raw
        return lead+sign+joined
      })
    .replace(/[\p{L}’‘ʻʼ'\x60]+/gu,w=>names.get(key(w))??(Object.hasOwn(acronyms,w)?acronyms[w]:w))
    .replace(/\+998(?:[ -]?\d){9}(?!\d)/gu,s=>'plyus '+Array.from(s.replace(/\D/g,''),n=>digits[n]).join(' '))
    .replace(/\b(\d{4})-(\d{2})-(\d{2})\b/g,(s,y,m,d)=>{
      const parsed=new Date(Date.UTC(+y,+m-1,+d))
      return parsed.getUTCMonth()===+m-1&&parsed.getUTCDate()===+d?d+'.'+m+'.'+y:s
    })
    .replace(/\b([01]?\d|2[0-3]):0([1-9])(?=\b|da|dan|ga)/g,'$1, nol $2')
    .replace(/([0-9])\s*°\s*[CС](?!\p{L})/gu,'$1 daraja selsiy')
    .replace(/(\d)\s*(km\/soat|km\/h|m\/s|km²|m²|m³|km|mm|kg|sm|ml|mg|kVt|m|g|l)(?!\p{L})/gu,(_,n,u)=>n+' '+units[u])
    .replace(/(\d)\s*[–—]\s*(?=\d)/gu,'$1 dan ')
    .replace(/(\d)\s*([+×=])\s*(?=\d)/gu,(_,n,op)=>n+' '+({'+':'plyus','×':'karra','=':'teng'})[op]+' ')
    .replace(/\b(\d{1,3}(?: \d{3})+)\b/gu,(_,s)=>s.replaceAll(' ',''))
    .replace(/\b\d{12,}\b/g,s=>Array.from(s,n=>digits[n]).join(' '))
  return normalizeText(prepareUz(text))
}
const styles={
  natural:{range:1.05,shift:0,rate:1,pause:1},
  calm:{range:.93,shift:-.018,rate:.94,pause:1.24},
  story:{range:1.17,shift:.012,rate:.98,pause:1.12},
  news:{range:1.01,shift:-.008,rate:1.04,pause:.87}
}
export function readingPlan(raw,style='natural',dictionary=''){
  const {rate,shift,range,pause}=Object.hasOwn(styles,style)?styles[style]:styles.natural
  const out=[]
  for(const line of raw.trim().split(/\n+/u)){
    const clean=spokenUz(line,dictionary)
    for(const phrase of clean.split(/(?<=[.!?…])\s+/u)){
      let words=phrase.split(/\s+/u).filter(Boolean)
      while(words.length){
        let n=0,len=0,comma=0
        for(;n<words.length&&len+words[n].length<=180;n++){
          len+=words[n].length+1
          if(/[,;:—]$/u.test(words[n])&&len>=65)comma=n+1
        }
        if(!n)throw Error('Juda uzun so‘zni qisqartiring.')
        if(n<words.length&&comma)n=comma
        const text=words.splice(0,n).join(' ')
        if(!/[\p{L}\p{N}]/u.test(text))continue
        const question=/\?$/u.test(text),strong=/!$/u.test(text),end=/[.!?…]$/u.test(text)
        if(phonemize(text).ids.length>512)throw Error('Matnni qisqaroq jumlalarga ajrating.')
        out.push({text,range:range+(question ? .07 : strong ? .04 : 0),shift:shift+(question ? .018 : strong ? .009 : 0),
          rate:rate*(question ? .98 : 1),pause:pause*(end?(/…$/u.test(text) ? .45 : .28):/[,;:]$/u.test(text) ? .16 : .08)})
        if(out.length>220)throw Error('Jumlalar juda ko‘p. Hujjatni kichikroq qismlarda o‘qing.')
      }
    }
    if(out.length)out.at(-1).pause=Math.max(out.at(-1).pause,.40*pause)
  }
  if(!out.length)throw Error('O‘qiladigan matn kiriting.')
  return out
}

// Level by voiced 20 ms windows so silence doesn't determine the gain.
// Preserve quiet consonants at both edges and smooth the last few milliseconds.
export function levelVoice(a,rate=24000){
  const frame=Math.round(rate*.02),energy=[]
  let peak=0
  const hp=Math.exp(-2*Math.PI*45/rate)
  let prev=0,y=0
  for(let i=0;i<a.length;i++){
    const x=a[i]
    if(!Number.isFinite(x))throw Error('Ovoz namunasi yaroqsiz.')
    y=hp*(y+x-prev);prev=x;a[i]=y
    peak=Math.max(peak,Math.abs(y))
  }
  if(peak<.0001)throw Error('Ovoz hosil bo‘lmadi.')
  for(let i=0;i<a.length;i+=frame){
    let sum=0
    const end=Math.min(i+frame,a.length)
    for(let j=i;j<end;j++)sum+=a[j]**2
    energy.push(Math.sqrt(sum/(end-i)))
  }
  const active=energy.filter(x=>x>=peak*.028).sort((a,b)=>a-b)
  const level=active[Math.floor(active.length*.7)]||peak
  const gain=Math.min(.14/level,1.12/peak,8)
  const start=Math.max(0,(energy.findIndex(x=>x>=peak*.003)-2)*frame)
  const end=Math.min(a.length,(energy.findLastIndex(x=>x>=peak*.003)+4)*frame)
  const audio=a.subarray(start,end)
  const fade=Math.round(.005*rate)
  for(let i=0;i<audio.length;i++){
    const v=audio[i]*gain,abs=Math.abs(v)
    const limited=abs<.78?v:Math.sign(v)*(.78+.15*Math.tanh((abs-.78)/.15))
    audio[i]=limited*Math.min(1,i/fade,(audio.length-i-1)/fade)
  }
  return audio
}
