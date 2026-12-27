// Progressive enhancements. No input, file or result is sent to a server here.
(()=>{
const get=s=>document.querySelector(s), page=document.body.dataset.app
const dialog=get('#quickGuide')
get('#showGuide').onclick=()=>dialog.showModal()
dialog.onclick=e=>{if(e.target===dialog){const b=dialog.getBoundingClientRect();if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)dialog.close()}}
let timeout
function toast(t){
 const el=get('.toast');el.textContent=t;clearTimeout(timeout);timeout=setTimeout(()=>el.textContent='',3300)
}
const closestFile=t=>t.closest('input[type=file]')||t.closest('label')?.querySelector('input[type=file]')||t.closest('.panel,article,section')?.querySelector('input[type=file]')
for(const type of ['dragover','dragleave','drop'])document.addEventListener(type,e=>{
 if(!e.dataTransfer.types.includes('Files'))return
 e.preventDefault()
 const f=closestFile(e.target)
 if(!f||f.disabled){if(type==='drop')toast('Faylni yuklash maydoniga olib keling.');return}
 const area=f.hidden?f.closest('label'):f
 area?.classList.toggle('drag',type==='dragover')
 if(type!=='drop')return
 const files=Array.from(e.dataTransfer.files)
 if(files.length>1&&!f.multiple)return toast('Bitta fayl tanlang.')
 const types=f.accept.toLowerCase().split(',').map(x=>x.trim()).filter(Boolean)
 if(types.length&&files.some(file=>!types.some(t=>t.startsWith('.')?file.name.toLowerCase().endsWith(t):t.endsWith('/*')?file.type.startsWith(t.slice(0,-1)):t===file.type)))return toast('Fayl formatini tekshiring. '+f.accept)
 f.files=e.dataTransfer.files
 f.dispatchEvent(new Event('change',{bubbles:true}))
})
function action(title,cb){
 const b=document.createElement('button');b.className='compact';b.type='button';b.textContent=title;b.onclick=cb;return b
}
function bar(anchor,before=false){
 const row=document.createElement('div');row.className='hintRow'
 if(before)anchor.before(row);else anchor.after(row)
 return row
}
function copy(text){
 if(!text.trim())return toast('Avval natijani oling.')
 if(!navigator.clipboard)return toast('Matnni tanlab Ctrl+C tugmalarini bosing.')
 navigator.clipboard.writeText(text).then(()=>toast('Nusxalandi.')).catch(()=>toast('Matnni tanlab Ctrl+C tugmalarini bosing.'))
}
function count(field,max,submit){
 if(!field)return
 const row=bar(field.closest('label')||field),n=document.createElement('small')
 row.append(n)
 const change=()=>n.textContent=field.value.length.toLocaleString('ru')+(max?' / '+max:'')+' belgi'
 change();field.addEventListener('input',change)
 document.addEventListener('click',()=>requestAnimationFrame(change))
 field.addEventListener('keydown',e=>{
  if((e.ctrlKey||e.metaKey)&&e.key==='Enter'&&get(submit)){e.preventDefault();get(submit).click()}
 })
 if(submit)row.append(action('Tozalash',()=>{field.value='';field.dispatchEvent(new Event('input',{bubbles:true}));field.focus()}))
}
document.addEventListener('keydown',e=>{
 if(e.defaultPrevented||e.ctrlKey||e.altKey||e.metaKey||e.target.closest('textarea,select,input,[contenteditable]'))return
 if(e.key==='?'&&!dialog.open){e.preventDefault();dialog.showModal()}
 if(e.key==='/'&&!dialog.open&&get('#q')){e.preventDefault();get('#q').focus();get('#q').select()}
})
function enhance(){
for(const f of document.querySelectorAll('input[type=file]:not([hidden])')){
  const box=document.createElement('span')
  box.className='dropzone'
  const label=document.createElement('span')
  label.className='fileLabel'
  const icon=document.createElementNS('http://www.w3.org/2000/svg','svg')
  icon.setAttribute('viewBox','0 0 24 24');icon.setAttribute('aria-hidden','true')
  icon.innerHTML='<path d="M12 15V3m-5 5 5-5 5 5M4 14v5a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5" stroke="currentColor" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
  f.before(box);box.append(icon,label,f)
  const show=()=>label.textContent=f.files.length>1?f.files.length+' ta fayl':f.files[0]?.name||'Fayl tanlang yoki shu yerga tashlang'
  show();f.addEventListener('change',show)
  document.addEventListener('click',()=>{if(!f.files.length)show()})
  f.form?.addEventListener('reset',()=>setTimeout(show))
 }

 if(page==='shopping'){
  const q=get('#q');q.type='search'
  const f=get('#filters')
  const reset=action('Filtrlarni tiklash',()=>{for(const el of f.querySelectorAll('select'))el.selectedIndex=0;get('#form').requestSubmit();q.focus()})
  f.append(reset)
  if(!get('#photo'))return
  get('#photo').closest('label').classList.add('chip-link')
  get('#photo').closest('label').style.textDecoration='none'
  get('#photo').closest('label').tabIndex=0
  get('#photo').closest('label').onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();get('#photo').click()}}
 }
 if(page==='speech'){
  count(get('#text'),12000,'#go')
  const listen=bar(get('#translated'))
  listen.append(action('Tarjimani nusxalash',()=>copy(get('#translated').value)),action('Ovozga o‘tkazish',()=>{
   const v=get('#translated').value.trim()
   if(!v)return toast('Avval matnni tarjima qiling.')
   if(v.length>12000)return toast('Ovoz uchun 12 000 belgigacha tarjima tanlang.')
   get('#lang').value={uzn_Latn:'uz',eng_Latn:'en',rus_Cyrl:'ru'}[get('#to').value]
   get('#lang').dispatchEvent(new Event('change'));get('#text').value=v;get('#text').dispatchEvent(new Event('input'));get('#text').focus();get('#tts').scrollIntoView()
  }))
  const sync=()=>document.querySelectorAll('.chips a').forEach(a=>a.classList.toggle('current',a.hash===(location.hash||'#tts')))
  sync();addEventListener('hashchange',sync)
 }
 if(page==='documents'){
  const s=get('#summary')
  bar(s).append(action('Xulosani nusxalash',()=>copy(s.innerText)))
  get('#q').type='search'
 }
 if(page==='reviews'){
  if(get('#comments')){count(get('#comments'),null,'#analyse');return}
  const t=get('#text')
  count(t,t.maxLength>0?t.maxLength:null,'#go')
  const r=bar(t,true)
  for(const [label,text] of [['Ijobiy','Buyurtmam tez yetib keldi, juda xursandman!'],['Salbiy','Xizmat juda yomon, buyurtmam kechikdi.'],['Aralash','Narxi arzon, lekin sifati yaxshi emas.']]){
   r.append(action(label,()=>{t.value=text;t.dispatchEvent(new Event('input',{bubbles:true}));get('#go').click()}))
  }
 }
 if(page==='jobs'){
  count(get('#cv'),6000,'#match')
  bar(get('#summary')).append(action('Eng mos natijani nusxalash',()=>copy(get('#matches .result')?.innerText||get('#matches article')?.innerText||'')))
 }
 if(page==='traffic'){
  const s=get('#frame')
  const change=d=>{d===1?s.stepUp():s.stepDown();s.dispatchEvent(new Event('input',{bubbles:true}))}
  const row=bar(s.closest('label')||s)
  row.append(action('← Oldingi kadr',()=>change(-1)),action('Keyingi kadr →',()=>change(1)))
  new MutationObserver(()=>row.hidden=get('#slider').hidden).observe(get('#slider'),{attributes:true})
 }
 if(page==='energy'){
  const s=get('#date')
  if(s.type==='date'){
   const move=d=>{if(s.disabled)return toast('Avval tarixiy sinovga qayting.');if(d===1)s.stepUp();else s.stepDown();s.dispatchEvent(new Event('change',{bubbles:true}));s.dispatchEvent(new Event('input',{bubbles:true}))}
   bar(s.closest('.fields')||s).append(action('← Oldingi kun',()=>move(-1)),action('Keyingi kun →',()=>move(1)))
  }
 }
 if(page==='housing'&&get('#home')){
  const f=get('#home')
  const r=bar(f)
  r.append(action('Natijani nusxalash',()=>copy(get('#out').innerText)),action('Boshlang‘ich qiymatlar',()=>{f.reset();f.dispatchEvent(new Event('input',{bubbles:true}));f.dispatchEvent(new Event('change',{bubbles:true}))}))
  f.append(r)
 }
 if(page==='fraud'||page==='churn'){
  const s=get('#limit'),r=bar(s.closest('label')||s)
  for(const q of page==='fraud'?[.1,.25,.5,.75]:[.3,.5,.6,.75]){
   const val=Number(s.max)>1?q*100:q
   if((s.min&&val<Number(s.min))||(s.max&&val>Number(s.max)))continue
   r.append(action((q*100)+'%',()=>{s.value=val;s.dispatchEvent(new Event('input',{bubbles:true}));s.dispatchEvent(new Event('change',{bubbles:true}))}))
  }

 }
}
const work=get('#work')
if(!work||!work.querySelector(':scope > p'))enhance()
else {
 const observer=new MutationObserver(()=>{
  if(work.querySelector('.panel')){observer.disconnect();enhance()}
 })
 observer.observe(work,{subtree:true,childList:true})
}
})()
