// Retain word-internal apostrophes, including Uzbek o‘, g‘ and the tutuq belgisi.
function units(text, normalize) {
  let s = text.normalize('NFC').trim()
  if (normalize) {
    s = s.toLowerCase().replace(/[’‘ʻʼ'`]/gu, "'")
      .replace(/(?<![\p{L}\p{M}])'|(?<![og])'(?![\p{L}\p{M}])/gu,' ')
      .replace(/[^\p{L}\p{N}\p{M}']+/gu,' ').trim()
  }
  return s.split(/\s+/u).filter(Boolean)
}

// Two rows per counter. On equal edit costs prefer substitution, then deletion.
export function measure(reference, prediction, normalize=true) {
  const a=units(reference,normalize), b=units(prediction,normalize)
  if (!a.length) throw Error('To‘g‘ri matn kerak.')
  if (!b.length) return {total:a.length, edits:a.length, substitutions:0, deletions:a.length, insertions:0}
  if (b.length>100000 || a.length*b.length>6e6) throw Error('Matnni bo‘laklarga ajrating.')
  const row=()=>new Uint32Array(b.length+1)
  let cost=row(), sub=row(), del=row(), next=row(), nextSub=row(), nextDel=row()
  for (let j=0;j<=b.length;j++) cost[j]=j
  for (let i=1;i<=a.length;i++) {
    next[0]=nextDel[0]=i
    nextSub[0]=0
    for (let j=1;j<=b.length;j++) {
      const mismatch=Number(a[i-1]!==b[j-1])
      const diag=cost[j-1]+mismatch, drop=cost[j]+1, add=next[j-1]+1
      const best=next[j]=Math.min(diag,drop,add)
      nextSub[j]=best===diag?sub[j-1]+mismatch:best===drop?sub[j]:nextSub[j-1]
      nextDel[j]=best===diag?del[j-1]:best===drop?del[j]+1:nextDel[j-1]
    }
    ;[cost,next]=[next,cost]
    ;[sub,nextSub]=[nextSub,sub]
    ;[del,nextDel]=[nextDel,del]
  }
  const edits=cost[b.length], substitutions=sub[b.length], deletions=del[b.length]
  return {total:a.length, edits, substitutions, deletions, insertions:edits-substitutions-deletions}
}

// Corpus WER is total edits / total reference words, not mean clip WER.
export function summary(rows){
  const groups=new Map()
  for(const {lang,model='unknown',condition,normalized,...stats} of rows){
    const key=[lang,model,condition,normalized].join('/')
    if(!groups.has(key))groups.set(key,{lang,model,condition,normalized,count:0,total:0,edits:0,substitutions:0,deletions:0,insertions:0})
    const group=groups.get(key)
    group.count++
    for(const field of ['total','edits','substitutions','deletions','insertions'])group[field]+=stats[field]
  }
  return [...groups.values()]
}

// A separate written-number check preserves historical WER normalization.
// Compare literal digits only; words such as "sakkiz" need human review.
export function writtenNumberReview(reference,prediction){
  const literals=text=>Array.from(text.normalize('NFC').replace(/−/gu,'-')
    .matchAll(/(?<![\p{L}\p{N}])(?:[+\-]\s*)?\p{Nd}+(?:[.,:/-]\p{Nd}+)*(?:\s*%)?/gu),m=>m[0].replace(/\s+/gu,''))
  const expected=literals(reference), actual=literals(prediction)
  return {expected,actual,differ:expected.length!==actual.length||expected.some((value,i)=>value!==actual[i])}
}
