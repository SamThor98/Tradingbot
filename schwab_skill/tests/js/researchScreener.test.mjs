import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { evaluateScreener, screenerRows, screenerPresets, screenerAddCondition, normalizeScreenerCondition, renderScreener } from "../../webapp/static/modules/researchScreener.js";
const data={universe_count:4,rows:[
  {ticker:"AAA",stage2:true,pead_shadow:false,filing_ready:null,ret_5:0,ret_20:10,roe:.2,netmargin:.15,currentratio:1.5},
  {ticker:"BBB",stage2:false,pead_shadow:true,filing_ready:true,ret_5:4,ret_20:null,roe:0,netmargin:-.02,currentratio:.5},
  {ticker:"CCC",stage2:true,ret_20:0,ret_5:-3,roe:.1},
  {ticker:"DDD",stage2:false,ret_20:-4,ret_5:-1,roe:null}
],as_of:"2026-12-29"};
const c=(field,op,value=null)=>({field,op,value});
const names=r=>r.matches.map(x=>x.ticker);
test("AND: complete measurement distinct from false and missing",()=>{
  const r=evaluateScreener(data,[c("stage2","yes"),c("ret_20","gte",10)]);
  assert.deepEqual(names(r),["AAA"]);assert.deepEqual([r.observed,r.eligible,r.unknown,r.matchCount,r.notMatching],[4,3,1,1,2]);
});
test("zero vs no measured comparison",()=>{
  assert.equal(evaluateScreener(data,[c("ret_20","gt",99)]).matchCount,0);
  assert.equal(evaluateScreener(data,[c("signal_score","gte",0)]).matchCount,null);
  assert.deepEqual(names(evaluateScreener(data,[c("ret_5","eq",0)])),["AAA"]);
  assert.deepEqual(names(evaluateScreener(data,[c("stage2","no")])),["BBB","DDD"]);
});
test("percent conversion plus strict absolute comparator",()=>{
  assert.deepEqual(names(evaluateScreener(data,[c("roe","gte",10)])),["AAA","CCC"]);
  assert.deepEqual(names(evaluateScreener(data,[c("roe","eq",0)])),["BBB"]);
  assert.deepEqual(names(evaluateScreener(data,[c("ret_5","abs_lt",3)])),["AAA","DDD"]);
});
test("conditions finite, supported, duplicate-safe",()=>{
  assert.equal(normalizeScreenerCondition(c("roe","gt",Infinity)),null);
  assert.equal(normalizeScreenerCondition(c("roe","gt","")),null);
  assert.equal(normalizeScreenerCondition(c("ret_5","abs_lt",-1)),null);
  assert.equal(normalizeScreenerCondition(c("fake","gt",1)),null);
  assert.equal(normalizeScreenerCondition(c("stage2","gt",1)),null);
  assert.match(screenerAddCondition([c("stage2","yes")],c("stage2","yes")).error,/already/);
});
test("unsafe identities skipped and conflicting duplicate fields become unknown",()=>{
  const malformed={rows:[{ticker:"ZZZ",stage2:true,ret_5:0},{ticker:"zzz",stage2:false,ret_5:0},{ticker:"<script>",ret_5:8},{ticker:"YYY",ret_5:true}]};
  const r=screenerRows(malformed);assert.deepEqual([r.duplicates,r.rejected],[1,1]);
  assert.deepEqual(r.rows.map(x=>[x.ticker,x.stage2,x.ret_5]),[["YYY",null,null],["ZZZ",null,0]]);
});
test("legacy positive intersections only; complete returned zero vs unavailable",()=>{
  const legacy={screens:[{id:"stage2_scan",available:true,count:1,tickers:["AAA"]},{id:"pead_shadow",available:true,count:1,tickers:["BBB"]},{id:"filing_ready",available:false,count:null,tickers:["PRIVATE"]}]};
  assert.equal(evaluateScreener(legacy,[c("stage2_scan","listed"),c("pead_shadow","listed")]).matchCount,0);
  assert.equal(evaluateScreener(legacy,[c("filing_ready","listed")]).matchCount,null);
  assert.deepEqual(names(evaluateScreener(legacy,[])),["AAA","BBB"]);
});
test("12 measured presets and visible native disclosure",()=>{
  assert.equal(screenerPresets(data).length,12);
  const ui={leadMeta:()=>"clock",deskTable:(_name,_heads,body)=>`<table>${body}</table>`,tickerLink:x=>x,evidenceFooter:()=>"footer"};
  const html=renderScreener(data,{},ui);
  assert.equal((html.match(/data-screener-preset=/g)||[]).length,12);
  assert.match(html,/<details class="research-screener-add-menu">/);
  const active=renderScreener(data,{conditions:[c("ret_5","eq",0)],error:"<script>"},ui);
  assert.match(active,/<details class="research-screener-add-menu" open>/);
  assert.match(active,/data-screener-remove="0"/);assert.doesNotMatch(active,/<script>/);
  assert.match(active,/20\.00%/);
});
test("panel local builder binds form, preset, reset and remove without API calls",()=>{
  const source=readFileSync(new URL("../../webapp/static/panels/researchDesk.js",import.meta.url),"utf8");
  const start=source.indexOf("function bindScreenerBuilder(");
  assert.ok(start>=0);
  const end=source.indexOf("\nfunction ",start+1);
  const binder=source.slice(start,end<0?undefined:end);
  for(const attr of ["data-screener-add","data-screener-preset","data-screener-reset","data-screener-remove"])assert.ok(binder.includes(attr),attr);
  assert.doesNotMatch(binder,/\bapiGet\s*\(|\bfetch\s*\(/);
});
