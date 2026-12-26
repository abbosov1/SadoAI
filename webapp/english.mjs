let tts
self.onmessage=async({data:{text,voice,speed}})=>{
  try{
    const {KokoroTTS}=await import('./kokoro.web.js')
    tts??=await KokoroTTS.from_pretrained('onnx-community/Kokoro-82M-v1.0-ONNX',{dtype:'q8',device:'wasm'})
    postMessage({progress:true})
    const audio=await (await tts.generate(text,{voice,speed})).toBlob().arrayBuffer()
    postMessage({audio},[audio])
  }catch(e){postMessage({error:'Kokoro · '+String(e.message||e).slice(0,140)})}
}
