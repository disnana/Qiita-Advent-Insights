// Lazy, local multilingual embeddings. No query text is sent to an API.
import sqlite3InitModule from "./vendor/index.mjs";
let engine;
const MODEL="Xenova/multilingual-e5-small";
let cachedQuery, cachedVector;
async function init(progress){
 progress({stage:'runtime'});
 const {pipeline,env}=await import("./vendor/transformers/transformers.min.js");
 env.allowLocalModels=false;
 env.backends.onnx.wasm.numThreads=1;
 env.backends.onnx.wasm.proxy=false;
 env.backends.onnx.wasm.wasmPaths=new URL("./vendor/transformers/",import.meta.url).href;
 const embed=await pipeline("feature-extraction",MODEL,{dtype:"q8",device:"wasm",progress_callback:p=>progress({stage:"model",status:p.status,file:p.file,percent:p.progress,loaded:p.loaded,total:p.total})});
 progress({stage:"index"});
 const sqlite=await sqlite3InitModule({locateFile:name=>new URL("./vendor/"+name,import.meta.url).href});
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
export async function semantic(query,allowed,progress){
 const start=performance.now(),warm=!!engine;
 if(!engine)engine=init(progress).catch(e=>{engine=undefined;throw e;});
 const {embed,vectors}=await engine;
 const prepareMs=performance.now()-start;
 progress({stage:"inference"});
 const t=performance.now();
 let reused=cachedQuery===query&&cachedVector;
 const q=reused?cachedVector:(await embed("query: "+query,{pooling:"mean",normalize:true})).data;
 cachedQuery=query;cachedVector=q;
 const inferenceMs=performance.now()-t;
 const scanStart=performance.now();
 const best=new Map();
 for(const {id,v} of vectors){
  if(!allowed.has(id)||v.length!==q.length)continue;
  let score=0;for(let i=0;i<q.length;i++)score+=q[i]*v[i];
  if(Number.isFinite(score)&&(!best.has(id)||score>best.get(id)))best.set(id,score);
 }
 return {ranked:[...best].sort((a,b)=>b[1]-a[1]),timing:{prepareMs,inferenceMs,scanMs:performance.now()-scanStart,warm,reused:!!reused}};
}
export function rrf(lexical,semantic){
 const scores=new Map();
 for(const list of [lexical,semantic])list.forEach((id,i)=>scores.set(id,(scores.get(id)||0)+1/(60+i+1)));
 return [...scores].sort((a,b)=>b[1]-a[1]).map(([id])=>id);
}
