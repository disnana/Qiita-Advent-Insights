import sqlite3InitModule from "./vendor/index.mjs";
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
   const terms=String(m.query||"").trim().split(/\s+/u).filter(Boolean).slice(0,12);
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
   if(m.mode && m.mode!=="keyword" && terms.length){
    const {semantic,rrf}=await import("./semantic.js");
    const candidates=rows("SELECT "+cols+" FROM articles a"+(m.tag?" WHERE EXISTS (SELECT 1 FROM json_each(a.tags) WHERE value=?)":""),m.tag?[m.tag]:[]);
    const byId=new Map(candidates.map(a=>[a.id,a]));
    const {ranked,timing}=await semantic(String(m.query).trim(),new Set(byId.keys()),progress=>self.postMessage({id:m.id,progress}));
    const threshold=Math.min(1,Math.max(-1,Number(m.threshold??0.80)));
    const scores=new Map(ranked);
    const selected=ranked.filter(([,score])=>score>=threshold).map(([id])=>id);
    const lexical=rows("SELECT a.id FROM articles a"+clause+" ORDER BY "+order,params).map(a=>a.id);
    const fuseStart=performance.now();
    const ids=m.mode==="hybrid"?rrf(lexical,selected):selected;
    result={total:ids.length,semanticCount:selected.length,lexicalCount:lexical.length,timing:{...timing,fuseMs:performance.now()-fuseStart},items:ids.slice(offset,offset+50).map(id=>({...byId.get(id),similarity:scores.get(id)??null}))};
   }else result={total:rows("SELECT count(*) AS n FROM articles a"+clause,params)[0].n,items:rows("SELECT "+cols+" FROM articles a"+clause+" ORDER BY "+order+" LIMIT 50 OFFSET ?",[...params,offset])};
  }else throw Error("Unknown operation");
  self.postMessage({id:m.id,result});
 }catch(e){self.postMessage({id:m.id,error:String(e.message||e)});}
};
