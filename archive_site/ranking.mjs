// Keep similarity (raw cosine) separate from lexical relevance.
const aliases=[
 ["bluetooth","ブルートゥース","ブルートゥス","ブルーツース"],
 ["new relic","newrelic","ニューレリック"],
 ["sqlite","エスキューライト","エスキューエルライト"],
 ["postgresql","postgres","ポストグレス"],
 ["cloudflare","クラウドフレア"],
 ["python","パイソン"],["rust","ラスト"],["javascript","ジャバスクリプト"],
 ["embedding","埋め込み","エンベディング"],["vector search","ベクトル検索"],
 ["brute force","ブルートフォース","総当たり"],
 ["web scraping","スクレイピング","ウェブスクレイピング"]
];
export const normalize=s=>String(s??"").normalize("NFKC").toLowerCase().replace(/\s+/gu," ").trim();
export function canonical(s){
 let n=normalize(s);
 for(const group of aliases)for(const alias of [...group].sort((a,b)=>b.length-a.length)){
  if(alias===group[0])continue;
  // ASCII aliases need word boundaries; Japanese terms can be embedded in phrases.
  if(/^[a-z]/.test(alias)){n=n.replace(new RegExp("\\b"+alias+"\\b","gu"),group[0]);}
  else n=n.replaceAll(alias,group[0]);
 }
 return n;
}
export function queryTerms(query){
 const n=canonical(query);
 return [...new Set(n.split(/\s+/u).filter(Boolean))].slice(0,12);
}
export function lexicalScore(article,query){
 const q=canonical(query),terms=queryTerms(q);
 if(!terms.length)return {score:0,coverage:0,exact:false};
 const title=canonical(article.title),tags=JSON.parse(article.tags).map(canonical),body=canonical(article.body);
 let score=0,matched=0;
 for(const t of terms){
  const inTitle=title.includes(t),inTag=tags.some(tag=>tag===t||tag.includes(t)),inBody=body.includes(t);
  if(inTitle||inTag||inBody)matched++;
  score+=(inTitle?5:0)+(inTag?6:0)+(inBody?1:0);
 }
 const exact=title.includes(q)||tags.includes(q);
 if(exact)score+=12;
 return {score,coverage:matched/terms.length,exact};
}
export function rankResults(candidates,raw,lexical,mode,threshold){
 const semantic=new Map(raw);
 const lex=new Map(lexical.map((a,i)=>[a.id,{...a,rank:i}]));
 const selected=new Set(raw.filter(([,s])=>s>=threshold).map(([id])=>id));
 // An explicit title/tag match can rescue a weak embedding only in hybrid mode.
 if(mode==="hybrid")for(const x of lexical)selected.add(x.id);
 const semRank=new Map(raw.filter(([id])=>selected.has(id)&&semantic.get(id)>=threshold).map(([id],i)=>[id,i]));
 return [...selected].map(id=>{
  const l=lex.get(id),s=semantic.get(id)??null,rank=semRank.get(id);
  const rrf=(rank===undefined?0:1/(60+rank+1))+(mode==="hybrid"&&l?1/(60+l.rank+1):0);
  // Small bounded lexical tie-breaking in semantic mode; raw cosine remains visible.
  const value=mode==="semantic"?(s??-1)+Math.min(0.06,(l?.score??0)*0.003):rrf+(l?.exact?0.008:0);
  return {id,value,similarity:s,lexicalMatch:!!l};
 }).filter(x=>candidates.has(x.id)).sort((a,b)=>b.value-a.value||a.id.localeCompare(b.id));
}
