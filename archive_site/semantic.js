// Lazy, local multilingual embeddings. No query text is sent to an API.
import sqlite3InitModule from "./vendor/index.mjs";
let engine;
const MODEL="Xenova/multilingual-e5-small";
async function init(){
 const {pipeline,env}=await import("./vendor/transformers/transformers.min.js");
 env.allowLocalModels=false;
 env.backends.onnx.wasm.numThreads=1;
 const embed=await pipeline("feature-extraction",MODEL,{dtype:"q8",device:"wasm"});
 const sqlite=await sqlite3InitModule();
 const r=await fetch("vectors.sqlite3");
 if(!r.ok)throw Error("Semantic index unavailable");
 const bytes=new Uint8Array(await r.arrayBuffer());
 const db=new sqlite.oo1.DB(":memory:");
 const p=sqlite.wasm.allocFromTypedArray(bytes);
 const rc=sqlite.capi.sqlite3_deserialize(db.pointer,"main",p,bytes.length,bytes.length,sqlite.capi.SQLITE_DESERIALIZE_FREEONCLOSE|sqlite.capi.SQLITE_DESERIALIZE_READONLY);
 if(rc){sqlite.wasm.dealloc(p);throw Error("Vector index load failed");}
 const rows=db.exec({sql:"SELECT article_id, embedding FROM vectors",rowMode:"object",returnValue:"resultRows"});
 const vectors=rows.map(r=>({id:r.article_id,v:new Float32Array(r.embedding.buffer.slice(r.embedding.byteOffset,r.embedding.byteOffset+r.embedding.byteLength))}));
 db.close();
 return {embed,vectors};
}
export async function semantic(query,allowed){
 if(!engine)engine=init().catch(e=>{engine=undefined;throw e;});
 const {embed,vectors}=await engine;
 const q=(await embed("query: "+query,{pooling:"mean",normalize:true})).data;
 const best=new Map();
 for(const {id,v} of vectors){
  if(!allowed.has(id)||v.length!==q.length)continue;
  let score=0;for(let i=0;i<q.length;i++)score+=q[i]*v[i];
  if(Number.isFinite(score)&&(!best.has(id)||score>best.get(id)))best.set(id,score);
 }
 return [...best].sort((a,b)=>b[1]-a[1]).map(([id])=>id);
}
export function rrf(lexical,semantic){
 const scores=new Map();
 for(const list of [lexical,semantic])list.forEach((id,i)=>scores.set(id,(scores.get(id)||0)+1/(60+i+1)));
 return [...scores].sort((a,b)=>b[1]-a[1]).map(([id])=>id);
}
