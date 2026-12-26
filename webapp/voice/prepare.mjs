function numberRu(s){
  const n=Number(s);
  const units=['ноль','один','два','три','четыре','пять','шесть','семь','восемь','девять','десять','одиннадцать','двенадцать','тринадцать','четырнадцать','пятнадцать','шестнадцать','семнадцать','восемнадцать','девятнадцать'];
  if(s.length>4||s.length>1&&s.startsWith('0'))return [...s].map(i=>units[Number(i)]).join(' ');
  if(n<20)return units[n];
  const tens=['','','двадцать','тридцать','сорок','пятьдесят','шестьдесят','семьдесят','восемьдесят','девяносто'];
  const hundreds=['','сто','двести','триста','четыреста','пятьсот','шестьсот','семьсот','восемьсот','девятьсот'];
  const k=Math.floor(n/1000);
  return [k===1?'одна тысяча':k===2?'две тысячи':k?units[k]+(k<5?' тысячи':' тысяч'):'',
    hundreds[Math.floor(n/100)%10],tens[Math.floor(n/10)%10],
    n%100<20?(n%100?units[n%100]:''):(n%10?units[n%10]:'')].filter(Boolean).join(' ');
}

const months=['yanvar','fevral','mart','aprel','may','iyun','iyul','avgust','sentabr','oktabr','noyabr','dekabr']

export function prepareUz(text){
  return text.normalize('NFC')
    .replace(/\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b/g,(raw,d,m,y)=>{
      const date=new Date(Date.UTC(+y,m-1,+d))
      return date.getUTCMonth()===m-1 && date.getUTCDate()===+d && date.getUTCFullYear()===+y
        ? +d+'-'+months[m-1]+' '+y+'-yil' : raw
    })
    .replace(/(^|[\s(])[-−](?=\d)/gu,'$1minus ')
    .replace(/(?<![\d.])(\d+)\.(\d{1,3})(?!\d|\.\d)/g,'$1,$2')
    .replace(/\b\d{12,}\b/g,s=>[...s].map(d=>['nol','bir','ikki','uch','toʻrt','besh','olti','yetti','sakkiz','toʻqqiz'][+d]).join(' '))

}

function fractionRu(a,b){
  function single(s){return s.endsWith('1')&&!s.endsWith('11')}
  function feminine(s){
    return numberRu(String(Number(s))).replace(/один$/,'одна').replace(/два$/,'две')
  }
  const part=['десят','сот','тысячн'][b.length-1]+(single(b)?'ая':'ых')
  return [feminine(a),single(a)?'целая':'целых',feminine(b),part].join(' ')
}

export function prepareRu(text){
  return text.toLowerCase().replace(/ё/g,'е')
    .replace(/(^|[\s(])[-−](?=\d)/gu,'$1минус ')
    .replace(/(?<![\d.])(\d{1,4})[.,](\d{1,3})(?!\d|\.\d)(\s*%)?/g,
      (_,a,b,percent)=>fractionRu(a,b)+(percent?' процента':''))
    .replace(/(\d+)\s*%/g,(_,digits)=>{
      const n=Number(digits.slice(-2))
      const suffix=n>=11&&n<=14?'процентов':n%10===1?'процент':n%10>=2&&n%10<=4?'процента':'процентов'
      return numberRu(digits)+' '+suffix
    })
    .replace(/\d+/g,numberRu).replace(/[^а-я -]/g,' ').replace(/\s+/g,' ').trim()
}
