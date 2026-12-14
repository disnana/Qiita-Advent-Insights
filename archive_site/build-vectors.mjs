import {pipeline,env} from "@huggingface/transformers";
import {DatabaseSync} from "node:sqlite";
import {createHash} from "node:crypto";
import {existsSync,unlinkSync} from "node:fs";
const [source,target]=process.argv.slice(2);
if(!source||!target)throw Error("source and target required");
const input=new DatabaseSync(source,{readOnly:true});
const articles=input.prepare("SELECT id,title,body,tags FROM articles ORDER BY id").all();
input.close();
const model="Xenova/multilingual-e5-small";
let embed;
let reused=0,generated=0;
const db=new DatabaseSync(target);
db.exec("CREATE TABLE IF NOT EXISTS vectors(article_id TEXT NOT NULL, chunk_hash TEXT NOT NULL, embedding BLOB NOT NULL, PRIMARY KEY(article_id,chunk_hash)); CREATE TABLE IF NOT EXISTS metadata(model TEXT NOT NULL)");
const previous=db.prepare("SELECT model FROM metadata").get();
if(previous?.model!==model){db.exec("DELETE FROM vectors;DELETE FROM metadata");db.prepare("INSERT INTO metadata VALUES(?)").run(model);}
const old=db.prepare("SELECT embedding FROM vectors WHERE article_id=? AND chunk_hash=?");
const insert=db.prepare("INSERT OR REPLACE INTO vectors VALUES(?,?,?)");
const keep=new Map();
for(const a of articles){
 const text=Array.from(a.body);
 const chunks=[a.title+" "+a.tags];
 for(let i=0;i<text.length;i+=600)chunks.push(a.title+"\n"+text.slice(i,i+800).join(""));
 const hashes=new Set();keep.set(a.id,hashes);
 for(const chunk of chunks){
  const hash=createHash("sha256").update(chunk).digest("hex");hashes.add(hash);
  if(old.get(a.id,hash)){reused++;continue;}
  embed??=await pipeline("feature-extraction",model,{dtype:"q8",device:"cpu"});
  const tensor=await embed("passage: "+chunk,{pooling:"mean",normalize:true});
  const v=Float32Array.from(tensor.data);
  insert.run(a.id,hash,Buffer.from(v.buffer));generated++;
 }
}
db.exec("BEGIN");
const del=db.prepare("DELETE FROM vectors WHERE article_id=? AND chunk_hash=?");
for(const r of db.prepare("SELECT article_id,chunk_hash FROM vectors").all())if(!keep.get(r.article_id)?.has(r.chunk_hash))del.run(r.article_id,r.chunk_hash);
db.exec("COMMIT; VACUUM");
console.log("Generated:",generated,"reused:",reused);
console.log("Indexed articles:",articles.length,"chunks:",db.prepare("SELECT count(*) AS n FROM vectors").get().n);
db.close();
