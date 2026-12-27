// Only the loopback Studio server injects this marker. Public demos make
// no discovery requests to a visitor's localhost.
export const localMode=location.hostname==='127.0.0.1'&&document.querySelector('meta[name=sado-native]')?.content==='1'
export async function localRequest(task,body,signal,metadata={}){
  if(!localMode)throw Error('Mahalliy studiyani ishga tushiring.')
  const response=await fetch('/native/'+task,{
    method:'POST',mode:'same-origin',credentials:'omit',cache:'no-store',signal,
    headers:{'Content-Type':'application/octet-stream','X-Sado-Studio':'1',
      'X-Sado-Options':encodeURIComponent(JSON.stringify(metadata))},
    body
  })
  if(!response.ok)throw Error((await response.text()).slice(0,200)||'Mahalliy model javob bermadi.')
  return task==='speak'?response.arrayBuffer():response.json()
}
export function installNative(){
  if(!localMode)return
  const box=document.getElementById('workspace')
  const info=document.createElement('p')
  info.className='local-info'
  info.textContent='Mahalliy studiya · qurilma tekshirilmoqda…'
  box.after(info)
  const select=document.getElementById('uzModel')
  const model=new Option('Mahalliy · Whisper Turbo','native')
  select.prepend(model)
  select.value='native'
  select.dispatchEvent(new Event('change'))
  localRequest('status','',new AbortController().signal).then(data=>{
    info.textContent='Mahalliy studiya · '+data.device+' · Whisper Turbo va OmniVoice. Birinchi foydalanishda model yuklanadi.'
  }).catch(error=>{info.textContent=error.message})
}
