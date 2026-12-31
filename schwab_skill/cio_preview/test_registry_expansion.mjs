
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {classifySourceRegistry,researchSourceRegistryHtml,sourceRegistryNav,bindResearchSourceRegistry} from "./researchSourceRegistry.js";
import {SOURCE_REGISTRY_CANONICAL} from "./sourceRegistryCanonical.js";
const data=JSON.parse(readFileSync(new URL("./out/source_registry.json",import.meta.url),"utf8"));
const prior=JSON.parse(readFileSync("D:/TradingBot_cio_final_registry_complete_20261230/out/source_registry.json","utf8"));
assert.deepEqual(data.sources.slice(0,14),prior.sources);
assert.equal(data.existing_catalog_sources,16);assert.equal(data.registered_rows,18);
assert.equal(data.present_on_deployed_parent,false);assert.equal(data.new_products_live_availability_claim,false);
assert.ok(Object.isFrozen(SOURCE_REGISTRY_CANONICAL.sources[17].review_pin));
assert.throws(()=>{SOURCE_REGISTRY_CANONICAL.sources[14].coverage_present=999});
assert.equal(classifySourceRegistry(data,{fake:true}).ok,true);
const html=researchSourceRegistryHtml(data);
assert.equal((html.match(/class="rsr-card"/g)||[]).length,18);
assert.match(html,/4 staged candidate rows/);assert.match(html,/no live availability claim/);
assert.match(html,/1462 \/ 1469 measured/);assert.match(html,/1452 \/ 1469 classified/);assert.match(html,/12 original 10-K receipts/);assert.match(html,/13 \/ 13 paired months/);
for(const mutate of [
 p=>p.sources[14].coverage_present=999,
 p=>p.sources[15].retrieval_date="2026-12-29",
 p=>p.sources[16].unknown_label="FCF certified",
 p=>p.sources[17].unknown_label="raw PDF acquired",
 p=>p.new_products_live_availability_claim=true,
 p=>p.sources[17].id="unknown_host",
 p=>p.existing_catalog_sources=18,
 p=>p.sources[1].coverage_present=999
]){
 const incoming=structuredClone(data);const fakeTrusted=structuredClone(data);mutate(incoming);mutate(fakeTrusted);
 assert.equal(classifySourceRegistry(incoming,fakeTrusted).ok,false);
 assert.match(researchSourceRegistryHtml(incoming,fakeTrusted),/unavailable/);
}
const expected=[
 ["weekly_stage_context","screener","researchWeeklyStageHost",undefined],
 ["current_sector_breadth","terrain","sector-breadth-card",undefined],
 ["cvx_annual_tagged_cash","company-history","researchCvxAnnualCashHost","CVX"],
 ["housing_rendered","terrain","researchHousingRenderedHost",undefined],
 ["company_profit_bridge_AAPL","company-history","researchProfitBridgeHost","AAPL"],
 ["company_profit_bridge_NVDA","company-history","researchProfitBridgeHost","NVDA"],
 ["company_profit_bridge_CVX","company-history","researchProfitBridgeHost","CVX"],
 ["alphabet_profit_bridge","company-history","researchProfitBridgeHost","GOOGL"],
 ["cvx_reconciled_history","company-history","researchCvxReconciledHost","CVX"],
];
for(const [id,tab,anchor,ticker] of expected){const nav=sourceRegistryNav(id);assert.equal(nav.tab,tab);assert.equal(nav.anchor,anchor);assert.equal(nav.ticker,ticker)}
assert.deepEqual(sourceRegistryNav("javascript:evil"),{tab:"sources",label:"Open related desk",anchor:""});
let listener;const seen=[];const root={addEventListener(_e,f){listener=f},removeEventListener(){}};
const dispose=bindResearchSourceRegistry(root,{onOpen:(...a)=>seen.push(a)});
const btn={getAttribute(name){return name==="data-rsr-nav"?"cvx_annual_tagged_cash":"NVDA"}};
listener({target:{closest(sel){return sel==="[data-rsr-nav]"?btn:null}}});
assert.deepEqual(seen.pop(),["company-history","researchCvxAnnualCashHost","CVX"]);
dispose();
console.log("PASS 18 staged rows, original14 exact and catalog16, canonical deep freeze, coherent forgeries rejected, 4 exact staged host anchors, 5 prior ticker pivots, forged attr ignored, unknown ID fallback");
