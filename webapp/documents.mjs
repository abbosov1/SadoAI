// Use the same verified PDF.js build as the owner's document reader.
const pdfBase='https://huggingface.co/spaces/abbosov/bigsummarizer/resolve/bdc29e130f42ba98959ee252af0ebb27bce61b9b/'
async function verified(module,expected){
  const response=await fetch(pdfBase+module)
  if(!response.ok)throw Error('PDF vositasi yuklanmadi. Tarmoqni tekshiring.')
  const data=await response.arrayBuffer()
  const actual=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),v=>v.toString(16).padStart(2,'0')).join('')
  if(actual!==expected)throw Error('PDF vositasi tekshiruvdan o‘tmadi.')
  return URL.createObjectURL(new Blob([data],{type:'text/javascript'}))
}
let pdf
async function getPDF(){
  const [lib,worker]=await Promise.all([
    verified('pdf.min.mjs','5f1177175790dcf5b5b0a888205f132bea690c35194e4613099d421a16423d0b'),
    verified('pdf.worker.min.mjs','f499515a0dc93d97787d693a75218a439675719283f56812067c036dcae1f8d5')
  ])
  const api=await import(lib)
  api.GlobalWorkerOptions.workerSrc=worker
  return api
}
const decode=data=>new TextDecoder('utf-8',{fatal:true}).decode(data)
async function wordDocument(data){
  // Read only word/document.xml, with a bound on the actual decompressed bytes.
  const v=new DataView(data),short=p=>v.getUint16(p,true),int=p=>v.getUint32(p,true)
  let p=data.byteLength-22
  while(p>=Math.max(0,data.byteLength-65557)&&int(p)!==0x06054b50)p--
  if(p<0||int(p)!==0x06054b50)throw Error('DOCX fayli buzilgan.')
  const count=short(p+10)
  p=int(p+16)
  for(let i=0;i<count&&i<10000;i++){
    if(int(p)!==0x02014b50)break
    const n=short(p+28),size=int(p+20),method=short(p+10)
    if(decode(data.slice(p+46,p+46+n))==='word/document.xml'){
      if(short(p+8)&1||![0,8].includes(method))throw Error('Himoyalangan hujjat ochilmaydi.')
      const header=int(p+42),start=header+30+short(header+26)+short(header+28)
      if(start+size>data.byteLength||int(header)!==0x04034b50)break
      let stream=new Blob([data.slice(start,start+size)]).stream()
      if(method===8)stream=stream.pipeThrough(new DecompressionStream('deflate-raw'))
      let total=0
      const reader=stream.getReader(),chunks=[]
      for(;;){
        const {done,value}=await reader.read()
        if(done)break
        total+=value.length
        if(total>12e6){await reader.cancel();throw Error('DOCX hajmi katta.')}
        chunks.push(value)
      }
      const xml=await new Blob(chunks).text()
      if(/<!DOCTYPE|<!ENTITY/i.test(xml))throw Error('Noto‘g‘ri DOCX.')
      const doc=new DOMParser().parseFromString(xml,'application/xml')
      if(doc.querySelector('parsererror'))break
      const tags=(e,k)=>[...e.getElementsByTagNameNS('*',k)]
      return tags(doc,'p').map(p=>[...p.getElementsByTagNameNS('*','*')].map(t=>t.localName==='t'?t.textContent:['tab','br','cr'].includes(t.localName)&&t.parentElement?.localName==='r'?' ':'').join('')).join('\n')
    }
    p+=46+n+short(p+30)+short(p+32)
  }
  throw Error('DOCX ichida matn topilmadi.')
}
export async function readDocument(file){
  if(!file?.size||file.size>15*1024*1024)throw Error('15 MB gacha hujjat tanlang.')
  const ext=file.name.split('.').pop().toLowerCase()
  const data=await file.arrayBuffer()
  let text=''
  if(ext==='pdf'){
    pdf??=await getPDF()
    const book=await pdf.getDocument({data:new Uint8Array(data),isEvalSupported:false,disableFontFace:true}).promise
    try{
      if(book.numPages>150)throw Error('150 sahifagacha PDF tanlang.')
      for(let i=1;i<=book.numPages;i++){
        const page=await book.getPage(i)
        text+=(await page.getTextContent()).items.map(x=>x.str||'').join(' ')+'\n'
        page.cleanup()
        if(text.length>240000)throw Error('Matnni bir nechta faylga ajrating.')
      }
    }finally{await book.destroy()}
  }else if(ext==='docx')text=await wordDocument(data)
  else if(['txt','md','srt'].includes(ext)){
    text=decode(data)
    if(ext==='srt')text=text.replace(/^\d+\s*\r?\n\d\d:.*-->.*$/gm,'')
  }else throw Error('PDF, DOCX, TXT, Markdown yoki SRT tanlang.')
  text=text.replace(/\s+/gu,' ').trim()
  if(!text)throw Error('Matn topilmadi. Skanerlangan PDF uchun avval OCR kerak.')
  if(text.length>240000)throw Error('240 000 belgigacha matn tanlang.')
  return text
}
export function chapters(text){
  const a=[]
  while(text.length>12000){
    const cut=text.lastIndexOf(' ',12000)
    if(cut<1)throw Error('Matnda juda uzun so‘z bor.')
    a.push(text.slice(0,cut));text=text.slice(cut+1)
  }
  if(text)a.push(text)
  return a
}
export function installReader(){
  const by=id=>document.getElementById(id),input=by('documentFile'),selector=by('chapter')
  let sections=[]
  selector.onchange=()=>{
    by('text').value=sections[+selector.value]||''
    by('text').dispatchEvent(new Event('input',{bubbles:true}))
  }
  input.onchange=async()=>{
    const file=input.files[0]
    if(!file)return
    selector.hidden=true;sections=[]
    const fields=[input,by('go'),by('lang'),by('text'),by('mic'),by('live'),by('transcribe'),by('translate')]
    const previous=fields.map(x=>x.disabled)
    fields.forEach(x=>x.disabled=true)
    by('readHint').textContent='Hujjat ochilmoqda…'
    try{
      const text=await readDocument(file)
      sections=chapters(text)
      selector.replaceChildren(...sections.map((s,i)=>new Option((i+1)+' / '+sections.length+' · '+s.length+' belgi',i)))
      selector.hidden=sections.length<=1
      selector.onchange()
      by('readHint').textContent=text.length+' belgi · '+sections.length+' qism. '+(sections.length>1?'Qismni tanlab, alohida ovoz yarating.':'')
    }catch(e){by('readHint').textContent=e.message}
    finally{fields.forEach((x,i)=>x.disabled=previous[i])}
  }
}
