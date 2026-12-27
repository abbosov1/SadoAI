// Keep at most one model worker in memory. Cancelling terminates its downloads
// and WASM execution as well as removing pending message handlers.
let current=null, busy=false
export function release(){
  current?.worker.terminate()
  current=null
}

export async function task(run, stop, status){
  if(busy){status('Avval joriy amalni tugating.');return}
  busy=true
  const abort=new AbortController()
  const controls=[...document.querySelectorAll('#tts input,#tts select,#tts textarea,#tts button,#asr select,#asr input,#asr textarea,#asr button')]
  const previous=controls.map(el=>el.disabled)
  for(const el of controls)el.disabled=true
  stop.hidden=false;stop.disabled=false
  const cancel=()=>abort.abort()
  stop.onclick=cancel
  window.addEventListener('pagehide',cancel,{once:true})
  const timeout=setTimeout(cancel,3600000)
  try{
    await run(abort.signal)
  }catch(e){
    status(abort.signal.aborted?'Amal bekor qilindi yoki vaqt tugadi.':String(e?.message||e).slice(0,220))
  }finally{
    clearTimeout(timeout)
    window.removeEventListener('pagehide',cancel)
    stop.hidden=true;stop.onclick=null
    controls.forEach((el,i)=>{el.disabled=previous[i]})
    busy=false
  }
}

export function modelJob(key, path, data, signal, status, transfer=[]){
  signal.throwIfAborted()
  if(current?.key!==key){
    release()
    current={key,worker:new Worker(new URL(path,import.meta.url),{type:'module'})}
  }
  const {worker}=current
  return new Promise((resolve,reject)=>{
    function finish(error,value){
      worker.onmessage=worker.onerror=worker.onmessageerror=null
      signal.removeEventListener('abort',cancel)
      if(error){release();reject(error)}else resolve(value)
    }
    function cancel(){finish(new Error('Bekor qilindi.'))}
    signal.addEventListener('abort',cancel,{once:true})
    worker.onerror=worker.onmessageerror=()=>finish(Error('Model ochilmadi. Internet yoki qurilma xotirasini tekshiring.'))
    worker.onmessage=({data})=>{
      if(data.progress)status(typeof data.progress==='string'?data.progress:'Ovoz yaratilmoqda…')
      else if(data.error)finish(Error(data.error==='length'?'Matnni qisqaroq jumlalarga ajrating.':data.error))
      else finish(null,data.result??data.audio)
    }
    try{worker.postMessage(data,transfer)}catch(e){finish(e)}
  })
}
window.addEventListener('pagehide',release)
