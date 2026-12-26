// Optional stationary noise suppression. 32 ms sine windows at 16 kHz,
// 50% overlap. Analysis times and output length stay on the original clock.
const size=512, hop=size/2
const windowFn=Float64Array.from({length:size},(_,i)=>Math.sin(Math.PI*(i+.5)/size))
const cos=Float64Array.from({length:hop},(_,i)=>Math.cos(2*Math.PI*i/size))
const sin=Float64Array.from({length:hop},(_,i)=>Math.sin(2*Math.PI*i/size))
function fft(re,im,inverse=false){
  for(let i=1,j=0;i<size;i++){
    let bit=hop
    for(;j&bit;bit>>=1)j^=bit
    j^=bit
    if(i<j){
      const a=re[i],b=im[i]
      re[i]=re[j];im[i]=im[j]
      re[j]=a;im[j]=b
    }
  }
  for(let width=2;width<=size;width*=2){
    for(let start=0;start<size;start+=width){
      for(let i=start;i<start+width/2;i++){
        const j=i+width/2,k=(i-start)*size/width
        const c=cos[k],s=inverse?sin[k]:-sin[k]
        const x=re[j]*c-im[j]*s,y=re[j]*s+im[j]*c
        re[j]=re[i]-x;im[j]=im[i]-y
        re[i]+=x;im[i]+=y
      }
    }
  }
}

export function suppressNoise(samples){
  if(samples.length<10*size)return samples
  const real=new Float64Array(size),imag=new Float64Array(size)
  function frame(start){
    for(let i=0;i<size;i++)real[i]=(samples[start+i]||0)*windowFn[i]
    imag.fill(0)
    fft(real,imag)
  }
  function power(i){return real[i]*real[i]+imag[i]*imag[i]}
  // Estimate the background spectrum from the quietest complete frames.
  // Sample at most 240 positions, skipping zero padding.
  const frames=[]
  const step=Math.max(hop,Math.ceil((samples.length-size)/240))
  for(let t=0;t<=samples.length-size;t+=step){
    let energy=0
    for(let i=t;i<t+size;i++)energy+=samples[i]*samples[i]
    if(energy>1e-7)frames.push({t,energy})
  }
  frames.sort((a,b)=>a.energy-b.energy)
  if(frames.length<8||frames[0].energy>frames.at(-1).energy*.25)return samples
  const floor=new Float64Array(hop+1)
  const count=Math.max(3,Math.ceil(frames.length*.15))
  for(const {t} of frames.slice(0,count)){
    frame(t)
    for(let k=0;k<=hop;k++)floor[k]+=power(k)/count
  }
  const out=new Float32Array(samples.length)
  const gain=new Float64Array(hop+1)
  for(let t=-hop;t<samples.length;t+=hop){
    frame(t)
    for(let k=0;k<=hop;k++){
      const p=power(k),noise=floor[k]
      const target=Math.max(.12,1-1.7*noise/(p+1e-12))
      gain[k]=Math.max(target,.55*gain[k])
    }
    for(let k=0;k<size;k++){
      const j=Math.min(k,size-k)
      const g=(gain[Math.max(0,j-1)]+2*gain[j]+gain[Math.min(hop,j+1)])/4
      real[k]*=g;imag[k]*=g
    }
    fft(real,imag,true)
    for(let i=Math.max(0,-t);i<size&&t+i<samples.length;i++){
      out[t+i]+=real[i]*windowFn[i]/size
    }
  }
  return out
}
