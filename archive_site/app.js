"use strict";
const $=id=>document.getElementById(id);
const normalize=s=>String(s).normalize("NFKC").toLocaleLowerCase("ja");
let articles=[];
function route(){
 const id=location.hash.slice(1);
 const a=articles.find(x=>x.id===id);
 $("listing").hidden=!!a;
 $("reader").hidden=!a;
 if(!a)return;
 $("title").textContent=a.title;
 $("meta").textContent=a.created_at.slice(0,10)+" · "+a.tags.join(" / ");
 $("original").href=a.url;
 $("body").textContent=a.body;
}
function render(){
 const terms=normalize($("query").value).trim().split(/\s+/).filter(Boolean);
 const tag=$("tags").value;
 const rows=articles.filter(a=>(!tag||a.tags.includes(tag))&&terms.every(t=>a.search.includes(t)));
 $("count").textContent=rows.length+" 件";
 $("results").replaceChildren();
 for(const a of rows){
  const row=document.createElement("div");row.className="entry";
  const link=document.createElement("a");link.href="#"+a.id;link.textContent=a.title;
  const meta=document.createElement("div");meta.className="meta";meta.textContent=a.created_at.slice(0,10)+" · "+a.tags.join(" / ")+" · いいね "+a.likes_count;
  row.append(link,meta);$("results").append(row);
 }
}
fetch("articles.json").then(r=>{if(!r.ok)throw Error("load");return r.json()}).then(data=>{
 articles=data.articles.sort((a,b)=>b.created_at.localeCompare(a.created_at));
 for(const a of articles)a.search=normalize([a.title,a.body,a.tags.join(" ")].join("\n"));
 $("profile").href="https://qiita.com/"+encodeURIComponent(data.owner);
 for(const tag of [...new Set(articles.flatMap(a=>a.tags))].sort()){
  const option=document.createElement("option");option.value=tag;option.textContent=tag;$("tags").append(option);
 }
 $("query").addEventListener("input",render);$("tags").addEventListener("change",render);
 window.addEventListener("hashchange",route);render();route();
}).catch(()=>{$("count").textContent="記事データを読み込めませんでした。"});
