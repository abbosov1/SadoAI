class Capture extends AudioWorkletProcessor{
  constructor(){
    super()
    this.buffer=new Float32Array(sampleRate*5)
    this.used=0
    this.port.onmessage=()=>{
      this.send()
      this.ended=true
      this.port.postMessage(null)
    }
  }
  send(){
    const a=this.buffer.slice(0,this.used)
    if(a.length>sampleRate*.2)this.port.postMessage(a,[a.buffer])
    this.used=0
  }
  process(inputs){
    if(this.ended)return false
    const channel=inputs[0]?.[0]
    if(channel)for(const x of channel){
      this.buffer[this.used++]=x
      if(this.used===this.buffer.length)this.send()
    }
    return true
  }
}
registerProcessor('sado-capture',Capture)
