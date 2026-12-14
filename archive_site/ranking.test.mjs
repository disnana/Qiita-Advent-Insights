import test from "node:test";
import assert from "node:assert/strict";
import {canonical,lexicalScore,rankResults} from "./ranking.mjs";
const a={id:"audio",title:"Bluetoothが約4倍高速化",tags:'["bluetooth"]',body:"無線通信"};
const b={id:"other",title:"スクレイピング",tags:'["Python"]',body:"Bot判定"};
test("Japanese aliases and title/tag priority",()=>{
 assert.equal(canonical("ブルートゥース"),"bluetooth");
 assert.ok(lexicalScore(a,"ブルートゥース").score>lexicalScore(b,"ブルートゥース").score);
});
test("hybrid rescues exact matches without falsifying cosine",()=>{
 const candidates=new Map([[a.id,a],[b.id,b]]);
 const result=rankResults(candidates,[[b.id,.836],[a.id,.833]],[{id:a.id,...lexicalScore(a,"ブルートゥース")}],"hybrid",.85);
 assert.equal(result[0].id,a.id);assert.equal(result[0].similarity,.833);
});
test("semantic rerank and strict threshold",()=>{
 const candidates=new Map([[a.id,a],[b.id,b]]);
 const lex=[{id:a.id,...lexicalScore(a,"ブルートゥース")}];
 assert.equal(rankResults(candidates,[[b.id,.836],[a.id,.833]],lex,"semantic",.82)[0].id,a.id);
 assert.equal(rankResults(candidates,[[b.id,.836],[a.id,.833]],lex,"semantic",.85).length,0);
});
