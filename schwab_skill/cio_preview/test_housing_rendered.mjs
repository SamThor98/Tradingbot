import assert from 'node:assert/strict';
import {HOUSING_CANONICAL} from './housingRenderedCanonical.mjs';
import {classify,html,createRenderer} from './researchHousingRendered.mjs';
const original=structuredClone(HOUSING_CANONICAL);
assert(classify(original).ok);
assert(Object.isFrozen(HOUSING_CANONICAL.rows[0]));
assert(Object.isFrozen(HOUSING_CANONICAL.published_changes.starts));
assert.throws(()=>{HOUSING_CANONICAL.rows[0].month='changed';},TypeError);
for(const mutate of [
 x=>{x.rows.at(-1).permits_thousand_saar=2222;},
 x=>{x.raw_sha256='invented';},
 x=>{x.pit_qualified=true;},
 x=>{x.latest_vintage_verified=true;},
 x=>{x.starts_ci90_bounds_pct.mom=['-20','-1'];},
 x=>{x.units='actual monthly counts';},
 x=>{x.publication_at_utc='2026-12-31T13:30:00Z';},
 x=>{x.source_url='https://example.com';},
 x=>{x.rows.pop();},
]) {const v=structuredClone(original);mutate(v);assert(!classify(v,v).ok);assert(html(v).includes('unavailable'));}
const out=html(original);for(const q of ['seasonally adjusted annual rate','1191','-19.7 to 5.5','-21.6 to 2.2','not statistically significant','Raw PDF bytes and SHA unavailable','not PIT','December 2026 absent','official Census'])assert(out.toLowerCase().includes(q.toLowerCase()));
const host={innerHTML:''};const widget=createRenderer(host);const old=widget.begin(),fresh=widget.begin();assert(widget.render(fresh,original));const text=host.innerHTML;assert(!widget.render(old,{}));assert.equal(host.innerHTML,text);
console.log('PASS canonical, nested freeze, 9 coherent tamper cases, rendered labels, stale generation');
