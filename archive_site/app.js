"use strict";
const $=id=>document.getElementById(id);
const worker=new Worker("./worker.js",{type:"module"});
const pending=new Map();let serial=0,revision=0,offset=0;
worker.onmessage=({data:m})=>{const p=pending.get(m.id);if(p){pending.delete(m.id);m.error?p.reject(Error(m.error)):p.resolve(m.result);}};
worker.onerror=()=>{for(const p of pending.values())p.reject(Error("Worker failed"));pending.clear();$("count").textContent="検索エンジンの読み込みに失敗しました。";};
function ask(action,args={}){return new Promise((resolve,reject)=>{const id=++serial;pending.set(id,{resolve,reject});worker.postMessage({id,action,...args});});}
const md=window.markdownit({html:false,linkify:true});
md.block.ruler.before("fence","qiita_note",function(state,start,end,silent){
 const line=state.src.slice(state.bMarks[start]+state.tShift[start],state.eMarks[start]);
 const match=line.match(/^:::note(?:\s+(info|warn|alert))?\s*$/);
 if(!match)return false;
 let close=start+1;
 while(close<end&&state.src.slice(state.bMarks[close]+state.tShift[close],state.eMarks[close]).trim()!==":::")close++;
 if(close>=end)return false;
 if(silent)return true;
 const open=state.push("qiita_note_open","aside",1);
 open.attrSet("class","note note-"+(match[1]||"info"));
 state.md.block.tokenize(state,start+1,close);
 state.push("qiita_note_close","aside",-1);
 state.line=close+1;
 return true;
},{alt:["paragraph","reference","blockquote"]});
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
 for(const pre of $("body").querySelectorAll("pre")){
  const code=pre.querySelector("code");
  if(!code)continue;
  const wrap=document.createElement("div");wrap.className="code-wrap";
  pre.before(wrap);wrap.append(pre);
  const button=document.createElement("button");button.className="copy-code";button.textContent="コピー";
  button.onclick=async()=>{try{await navigator.clipboard.writeText(code.textContent);button.textContent="コピー済み";}catch{button.textContent="コピー失敗";}};
  wrap.prepend(button);
 }
}
async function render(){
 const current=++revision;
 try{
 $("count").textContent=$("mode").value==="keyword"?"検索中…":"意味検索モデルを準備・検索中…";
 const r=await ask("search",{mode:$("mode").value,query:$("query").value,tag:$("tags").value,sort:$("sort").value,offset});
 if(current!==revision)return;
 $("count").textContent=r.total+" 件";$("results").replaceChildren();
 for(const a of r.items){
 const row=document.createElement("div");row.className="entry";
 const link=document.createElement("a");link.href="#"+a.id;link.textContent=a.title;
 const m=document.createElement("div");m.className="meta";m.textContent=meta(a);row.append(link,m);$("results").append(row);
 }
 $("prev").disabled=offset===0;$("next").disabled=offset+50>=r.total;
 }catch(e){if(current===revision)$("count").textContent="検索に失敗しました。キーワード検索に切り替えて再試行できます。";}
}
ask("init").then(data=>{
 $("profile").href="https://qiita.com/"+encodeURIComponent(data.owner);
 for(const tag of data.tags){const o=document.createElement("option");o.value=tag;o.textContent=tag;$("tags").append(o);}
 let timer;
 for(const id of ["query","tags","sort","mode"])$(id).addEventListener(id==="query"?"input":"change",()=>{offset=0;clearTimeout(timer);timer=setTimeout(render,150);});
 $("prev").onclick=()=>{offset=Math.max(0,offset-50);render();};
 $("next").onclick=()=>{offset+=50;render();};
 window.addEventListener("hashchange",()=>route().catch(()=>{}));render();route().catch(()=>{});
}).catch(()=>{$("count").textContent="SQLiteデータベースを読み込めませんでした。";});
