import sqlite3InitModule from "./vendor/index.mjs";
import {canonical,lexicalScore,rankResults} from "./ranking.mjs";
let db;
const rows=(sql,bind=[])=>db.exec({sql,bind,rowMode:"object",returnValue:"resultRows"});
const ready=(async()=>{
 const sqlite=await sqlite3InitModule({locateFile:name=>new URL("./vendor/"+name,import.meta.url).href});
 const response=await fetch("articles.sqlite3");
 if(!response.ok)throw Error("DB download failed");
 const bytes=new Uint8Array(await response.arrayBuffer());
 db=new sqlite.oo1.DB(":memory:");
 const ptr=sqlite.wasm.allocFromTypedArray(bytes);
 const rc=sqlite.capi.sqlite3_deserialize(db.pointer,"main",ptr,bytes.length,bytes.length,sqlite.capi.SQLITE_DESERIALIZE_FREEONCLOSE|sqlite.capi.SQLITE_DESERIALIZE_READONLY);
 if(rc!==0){sqlite.wasm.dealloc(ptr);throw Error("DB load failed: "+rc);}
 rows("PRAGMA query_only=ON");
 rows("SELECT count(*) FROM search WHERE search MATCH ?",["test"]);
})();
self.onmessage=async({data:m})=>{
 try{
  await ready;
  let result;
  if(m.action==="init")result={owner:rows("SELECT owner FROM metadata")[0].owner,tags:rows("SELECT DISTINCT j.value AS tag FROM articles a,json_each(a.tags) j ORDER BY tag").map(x=>x.tag)};
  else if(m.action==="read")result=rows("SELECT * FROM articles WHERE id=?",[m.article])[0]||null;
  else if(m.action==="search"){
   const query=String(m.query||"").trim();
   const terms=query.split(/\s+/u).filter(Boolean).slice(0,12);
   const where=[],params=[];
   for(const t of terms){
    if(Array.from(t).length>=3){where.push("a.id IN (SELECT id FROM search WHERE search MATCH ?)");params.push('"'+t.replaceAll('"','""')+'"');}
    else {where.push("(instr(lower(a.title),lower(?))>0 OR instr(lower(a.body),lower(?))>0 OR instr(lower(a.tags),lower(?))>0)");params.push(t,t,t);}
   }
   if(m.tag){where.push("EXISTS (SELECT 1 FROM json_each(a.tags) WHERE value=?)");params.push(m.tag);}
   const clause=where.length?" WHERE "+where.join(" AND "):"";
   const order=m.sort==="likes"?"a.likes_count DESC,a.created_at DESC":"a.created_at DESC";
   const offset=Math.max(0,Number(m.offset)||0);
   const cols="a.id,a.title,a.url,a.tags,a.created_at,a.likes_count";
   const tagClause=m.tag?" WHERE EXISTS (SELECT 1 FROM json_each(a.tags) WHERE value=?)":"";
   if(terms.length){
    const candidates=rows("SELECT "+cols+",a.body FROM articles a"+tagClause,m.tag?[m.tag]:[]);
    const byId=new Map(candidates.map(a=>[a.id,a]));
    const ftsTerms=terms.filter(t=>Array.from(t).length>=3).map(t=>'"'+t.replaceAll('"','""')+'"');
    const bm=new Map(ftsTerms.length?rows("SELECT id,bm25(search,0,5,1,3) AS rank FROM search WHERE search MATCH ? ORDER BY rank",[ftsTerms.join(" OR ")]).map((x,i)=>[x.id,i]):[]);
    const lexical=candidates.map(a=>({id:a.id,...lexicalScore(a,query)})).filter(x=>x.coverage===1||x.exact).sort((a,b)=>b.score-a.score||(bm.get(a.id)??1e9)-(bm.get(b.id)??1e9)||a.id.localeCompare(b.id));
    const output=(ids)=>ids.slice(offset,offset+50).map(x=>{const {body,...a}=byId.get(x.id);return {...a,...x};});
    if(m.mode&&m.mode!=="keyword"){
     const {semantic}=await import("./semantic.js");
     const {ranked,timing}=await semantic(canonical(query),new Set(byId.keys()),progress=>self.postMessage({id:m.id,progress}));
     const n=Number(m.threshold??0.85);
     const threshold=Number.isFinite(n)?Math.min(1,Math.max(-1,n)):0.85;
     const fuseStart=performance.now();
     const ids=rankResults(byId,ranked,lexical,m.mode,threshold);
     result={total:ids.length,semanticCount:ranked.filter(([,s])=>s>=threshold).length,lexicalCount:lexical.length,timing:{...timing,fuseMs:performance.now()-fuseStart},items:output(ids)};
    }else{
     if(m.sort==="new"||m.sort==="likes")lexical.sort((a,b)=>{const x=byId.get(a.id),y=byId.get(b.id);return (m.sort==="likes"?y.likes_count-x.likes_count:0)||y.created_at.localeCompare(x.created_at);});
     result={total:lexical.length,items:output(lexical)};
    }
   }else result={total:rows("SELECT count(*) AS n FROM articles a"+tagClause,m.tag?[m.tag]:[])[0].n,items:rows("SELECT "+cols+" FROM articles a"+tagClause+" ORDER BY "+order+" LIMIT 50 OFFSET ?",[...(m.tag?[m.tag]:[]),offset])};
  }else throw Error("Unknown operation");
  self.postMessage({id:m.id,result});
 }catch(e){self.postMessage({id:m.id,error:String(e.message||e)});}
};
