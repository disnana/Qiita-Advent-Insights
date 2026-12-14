"use strict";
const $=id=>document.getElementById(id);
const worker=new Worker("./worker.js",{type:"module"});
const pending=new Map();let serial=0,revision=0,offset=0;
worker.onmessage=({data:m})=>{const p=pending.get(m.id);if(p){pending.delete(m.id);m.error?p.reject(Error(m.error)):p.resolve(m.result);}};
worker.onerror=()=>{for(const p of pending.values())p.reject(Error("Worker failed"));pending.clear();$("count").textContent="検索エンジンの読み込みに失敗しました。";};
function ask(action,args={}){return new Promise((resolve,reject)=>{const id=++serial;pending.set(id,{resolve,reject});worker.postMessage({id,action,...args});});}
const md=window.markdownit({html:false,linkify:true});
md.disable("image"); // Do not load third-party tracking images automatically.
function meta(a){return a.created_at.slice(0,10)+" · "+JSON.parse(a.tags).join(" / ")+" · いいね "+a.likes_count;}
async function route(){
 const id=location.hash.slice(1);
 if(!/^[0-9a-f]{20}$/.test(id)){$("listing").hidden=false;$("reader").hidden=true;return;}
 const a=await ask("read",{article:id});
 if(location.hash.slice(1)!==id||!a)return;
 $("listing").hidden=true;$("reader").hidden=false;
 $("title").textContent=a.title;$("meta").textContent=meta(a);$("original").href=a.url;
 $("body").innerHTML=md.render(a.body);
}
async function render(){
 const current=++revision;
 try{
 const r=await ask("search",{query:$("query").value,tag:$("tags").value,sort:$("sort").value,offset});
 if(current!==revision)return;
 $("count").textContent=r.total+" 件";$("results").replaceChildren();
 for(const a of r.items){
 const row=document.createElement("div");row.className="entry";
 const link=document.createElement("a");link.href="#"+a.id;link.textContent=a.title;
 const m=document.createElement("div");m.className="meta";m.textContent=meta(a);row.append(link,m);$("results").append(row);
 }
 $("prev").disabled=offset===0;$("next").disabled=offset+50>=r.total;
 }catch(e){$("count").textContent="検索できませんでした。";}
}
ask("init").then(data=>{
 $("profile").href="https://qiita.com/"+encodeURIComponent(data.owner);
 for(const tag of data.tags){const o=document.createElement("option");o.value=tag;o.textContent=tag;$("tags").append(o);}
 let timer;
 for(const id of ["query","tags","sort"])$(id).addEventListener(id==="query"?"input":"change",()=>{offset=0;clearTimeout(timer);timer=setTimeout(render,150);});
 $("prev").onclick=()=>{offset=Math.max(0,offset-50);render();};
 $("next").onclick=()=>{offset+=50;render();};
 window.addEventListener("hashchange",()=>route().catch(()=>{}));render();route().catch(()=>{});
}).catch(()=>{$("count").textContent="SQLiteデータベースを読み込めませんでした。";});
