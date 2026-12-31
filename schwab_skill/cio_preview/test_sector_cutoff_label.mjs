import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {decodeSectorBreadth,renderSectorBreadth,mountSectorBreadth} from './sectorBreadth.js';
const raw=readFileSync(new URL('./out/sector_breadth.json',import.meta.url));
const p=await decodeSectorBreadth(raw);assert.ok(p);
class Elem {constructor(){this.children=[];this.dataset={};this.textContent='';} replaceChildren(){this.children=[];} append(...v){this.children.push(...v);}}
const nodes=new Map(['status','summary','body','unknown','caveats'].map(k=>['#sector-breadth-'+k,new Elem()]));
const card={dataset:{},ownerDocument:{createElement:()=>new Elem()},querySelector:k=>nodes.get(k)};
const status=()=>nodes.get('#sector-breadth-status').textContent;
const expected='Cached membership cross-section. Observation cutoff 2026-12-29. Classification time Unknown. Not a live feed or a backtest.';
assert.equal(renderSectorBreadth(card,p),true);assert.equal(status(),expected);assert.equal(nodes.get('#sector-breadth-body').children.length,12);
for(const [key,value] of [['as_of','2099-01-01'],['classification_time','2026-12-29'],['as_of','Unknown']]){
 const fake=structuredClone(p);fake[key]=value;assert.equal(renderSectorBreadth(card,fake),false);assert.equal(status(),'Sealed sector breadth is unavailable.');assert.equal(nodes.get('#sector-breadth-body').children.length,0);
}
const mount=mountSectorBreadth(card,()=>raw);assert.equal(await mount.load(),true);assert.equal(status(),expected);mount.cleanup();assert.equal(await mount.load(),false);
console.log('PASS verified observation cutoff, distinct Unknown classification clock, non-live label; 3 forged clocks denied, 12 rows preserved, mount cleanup');
