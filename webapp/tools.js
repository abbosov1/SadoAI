export const $=s=>document.querySelector(s),esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])), n=(v,d=2)=>Number(v).toLocaleString('ru-RU',{maximumFractionDigits:d}),pct=(x,d=1)=>n(x*100,d)+'%',html=(id,str)=>$(id).innerHTML=str,stat=(label,v)=>`<div class="stat"><small>${esc(label)}</small><b>${esc(v)}</b></div>`,
 field=(label,key,v,min,max,step=1)=>`<label>${esc(label)}<input required type="number" name="${key}" value="${v}" min="${min}" max="${max}" step="${step}"></label>`,
 select=(label,key,values)=>`<label>${esc(label)}<select name="${key}">${values.map(x=>`<option>${esc(x)}</option>`).join('')}</select></label>`,
 bar=(label,value,suffix=pct(value))=>`<div class="between"><span>${esc(label)}</span><b>${esc(suffix)}</b></div><div class="meter"><i style="width:${100*Math.max(0,Math.min(1,value))}%"></i></div>`,
 table=(titles,rows)=>`<div class="scroll"><table><thead><tr>${titles.map(x=>`<th>${esc(x)}</th>`).join('')}</tr></thead><tbody>${rows.map(r=>`<tr>${r.map(c=>`<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`
export function notice(msg,error=false){let e=$('#notice');e.textContent=msg;e.className=error?'error':''}
export function action(fn){return async function(e){e?.preventDefault();const el=e?.currentTarget;if(el?.tagName==='BUTTON')el.disabled=true;notice('');try{await fn(e)}catch(x){console.warn(x);notice(x.message||String(x),true)}finally{if(el?.tagName==='BUTTON')el.disabled=false}}}
export async function load(f){let r=await fetch(f);if(!r.ok)throw Error(f+' ochilmadi');return r.json()}
export function save(name,text){let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1500)}
export function csv(file,arr){save(file,'\ufeff'+Papa.unparse(arr,{escapeFormulae:true}))}
export async function readCSV(f,limit=10000){if(!f||f.size>8e6)throw Error('8 MB gacha CSV tanlang');let p=Papa.parse(await f.text(),{header:true,skipEmptyLines:'greedy',transformHeader:s=>s.trim(),delimitersToGuess:[',',';','\t']});if(p.errors.length||p.meta.renamedHeaders||!p.data.length||p.data.length>limit)throw Error('CSV ustunlari va qatorlarini tekshiring. Chegara '+limit+' qator.');return p.data}
export function score(m,x){
 let result=m.base;
 for(const tree of m.trees){let t=tree[0];while(t.length>1)t=tree[x[t[0]]<=t[1]?t[2]:t[3]];result+=t[0]}
 return result
}
export function plot(series,labels=[]){
 const a=series.flatMap(s=>s[1]),lo=Math.min(...a),hi=Math.max(...a),r=hi-lo||1,X=i=>55+624*i/Math.max(1,series[0][1].length-1),Y=v=>205-(v-lo)*182/r;
 return `<svg class="plot" viewBox="0 0 700 244" role="img" aria-label="${esc(series.map(x=>x[0]).join(', '))}">${[0,.25,.5,.75,1].map(t=>`<path d="M55 ${205-t*182}h624" stroke="#dfe7e6"/><text x="48" y="${210-t*182}" text-anchor="end" font-size="13" fill="#456">${n(lo+r*t,0)}</text>`).join('')}${series.map(([title,ys,c])=>`<polyline fill="none" stroke="${c}" stroke-width="3" points="${ys.map((y,i)=>[X(i),Y(y)].join(',')).join(' ')}"/><g fill="${c}">${ys.length>90?'':ys.map((y,i)=>`<circle cx="${X(i)}" cy="${Y(y)}" r="3"><title>${esc(title)} · ${i} · ${n(y)}</title></circle>`).join('')}</g>`).join('')}${labels.map((x,i)=>`<text x="${X(i)}" y="232" text-anchor="middle" fill="#456" font-size="14">${esc(x)}</text>`).join('')}</svg><div class="legend">${series.map(([title,v,c])=>`<span><i style="background:${c}"></i>${esc(title)}</span>`).join('')}</div>`
}
