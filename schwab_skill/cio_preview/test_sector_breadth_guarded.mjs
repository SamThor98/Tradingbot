import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
import {decodeSectorBreadth,isVerifiedSectorBreadth,renderSectorBreadth,createSectorBreadthRequestGate,mountSectorBreadth} from "./sectorBreadth.js";
const raw=readFileSync(new URL("./out/sector_breadth.json",import.meta.url));
const p=await decodeSectorBreadth(raw);assert.ok(p);assert.equal(p.classified_rows,1452);assert.equal(p.unknown_sector_rows,17);assert.equal(p.classification_time,"Unknown");
assert.ok(Object.isFrozen(p.sectors[0].ret_20));assert.throws(()=>{p.sectors[0].ret_20.positive=9999});
const fake=structuredClone(p);fake.sectors[0].ret_20.positive=9999;fake.sectors[0].ret_20.breadth_positive_pct=999;
assert.equal(isVerifiedSectorBreadth(fake),false);
assert.equal(await decodeSectorBreadth(new TextEncoder().encode(JSON.stringify(fake))),null);
const mutations=[
 [raw.toString().replace('"classified_rows": 1452','"classified_rows": 9452'),"count"],
 [raw.toString().replace('"promotion": false','"promotion": true '),"promotion"],
 [raw.toString().replace('"classification_time": "Unknown"','"classification_time": "2026-01"'),"clock"],
 [raw.toString().replace('"positive": 31','"positive": 99'),"measured"],
];
for(const [v,label] of mutations){assert.notEqual(v,raw.toString(),label);assert.equal(await decodeSectorBreadth(Buffer.from(v)),null,label);}
const changed=Buffer.from(raw);changed[10]^=1;
const fakeDigest={digest:()=>Buffer.from(createHash("sha256").update(raw).digest("hex"),"hex")};
assert.equal(await decodeSectorBreadth(changed,fakeDigest),null);
const mut=Buffer.from(raw),pending=decodeSectorBreadth(mut);mut.fill(0);assert.ok(await pending);
class Elem{
 constructor(){this.children=[];this.dataset={};this.textContent="";}
 replaceChildren(){this.children=[];}
 append(...args){this.children.push(...args);}
}
const nodes=new Map(["status","summary","body","unknown","caveats"].map(k=>["#sector-breadth-"+k,new Elem()]));
const card={dataset:{},ownerDocument:{createElement:()=>new Elem()},querySelector:k=>nodes.get(k)};
assert.equal(renderSectorBreadth(card,p),true);assert.equal(card.dataset.sectorBreadthState,"ready");assert.equal(nodes.get("#sector-breadth-body").children.length,12);
assert.equal(renderSectorBreadth(card,fake),false);assert.equal(card.dataset.sectorBreadthState,"unavailable");assert.equal(nodes.get("#sector-breadth-body").children.length,0);
assert.equal(renderSectorBreadth(card,structuredClone(p)),false);
const gate=createSectorBreadthRequestGate(),commits=[];
let release;
const old=gate.request(()=>new Promise(r=>{release=r}),x=>commits.push(["old",x]));
assert.equal(await gate.request(()=>raw,x=>commits.push(["new",x])),true);
release(raw);assert.equal(await old,false);assert.deepEqual(commits.map(x=>x[0]),["new"]);
let reject;
const fail=gate.request(()=>new Promise((_,r)=>{reject=r}),x=>commits.push(["stale-reject",x]));
assert.equal(await gate.request(()=>raw,x=>commits.push(["new2",x])),true);
reject(Error("late"));assert.equal(await fail,false);
let release2;
const cancel=gate.request(()=>new Promise(r=>{release2=r}),x=>commits.push(["cancel",x]));
gate.invalidate();release2(raw);assert.equal(await cancel,false);
assert.deepEqual(commits.map(x=>x[0]),["new","new2"]);
assert.equal(await gate.request(()=>changed,x=>commits.push(["denied",x])),false);assert.equal(commits.at(-1)[1],null);
let resolveMount;const first=mountSectorBreadth(card,()=>new Promise(r=>{resolveMount=r}));const loading=first.load();
const second=mountSectorBreadth(card,()=>raw);assert.equal(await second.load(),true);
resolveMount(changed);assert.equal(await loading,false);assert.equal(await first.load(),false);first.cleanup();assert.equal(card.dataset.sectorBreadthState,"ready");second.cleanup();assert.equal(await second.load(),false);
console.log("PASS native exact raw digest/private immutable brand; coherent forgeries, same-length mutations, fake digest and TOCTOU rejected/isolated; real render and clear-on-denial; stale success/failure/cancel/rebind rejected");
