from pathlib import Path
import json,hashlib
from starlette.requests import Request
from unittest.mock import patch
import test_preview as tp
from dump_parent_49 import prior_urls
ROOT=Path(__file__).resolve().parent
VOLATILE={'audited_at','checked_at','elapsed_ms','elapsed_sec','last_check','session_clock_now_et'}
def drop(x):
 if isinstance(x,dict):return {k:drop(v) for k,v in x.items() if k not in VOLATILE}
 if isinstance(x,list):return [drop(v) for v in x]
 return x
urls=prior_urls()+['/api/research-desk/ppi-macro?as_of=2026-12-29','/api/research-desk/annual-cash-conversion?as_of=2026-12-29','/api/research-desk/source-registry','/api/research-desk/weekly-stage-context?as_of=2026-12-29','/api/research-desk/current-sector-breadth?as_of=2026-12-29','/api/research-desk/cvx-annual-cash?ticker=CVX&as_of=2026-12-29','/api/research-desk/housing-rendered'];assert len(urls)==56
result={}
for url in urls:
 a=tp.asgi_request('GET',url);assert a['status']==200,url
 payload=a['body'] if ('weekly-stage-context?' in url or 'current-sector-breadth?' in url) else json.dumps(drop(json.loads(a['body'])),sort_keys=True,separators=(',',':')).encode()
 result[url]={'sha256':hashlib.sha256(payload).hexdigest(),'bytes':len(payload),'status':a['status']}
old=json.loads((ROOT/'parent56_semantic.json').read_bytes()); assert result==old,[(k,old[k],result[k]) for k in result if old[k]!=result[k]]
new=[('/api/research-desk/bea-pce-release','bea_evidence/data/bea_pce_payload.json',False),('/api/research-desk/fed-g17-table11','g17_evidence/data/fed_g17_payload.json',False),('/api/research-desk/msft-annual-cash?ticker=MSFT&as_of=2026-12-29','out/msft_annual_cash.json',False),('/api/research-desk/treasury-curve?as_of=2026-12-29','treasury_curve.json',True)]
exact={};negative=0
for url,rel,raw in new:
 a=tp.asgi_request('GET',url);b=(ROOT/rel).read_bytes();assert a['status']==200 and (a['body']==b if raw else json.loads(a['body'])['data']==json.loads(b)),url
 exact[url]=hashlib.sha256(b).hexdigest(); path=url.split('?')[0]
 assert tp.asgi_request('POST',url)['status']==405;assert tp.asgi_request('GET',url,[(b'host',b'evil.com')])['status']==403;assert tp.asgi_request('GET',url,[(b'host',b'127.0.0.1:8183'),(b'origin',b'https://evil.com')])['status']==403
 assert tp.asgi_request('GET',path.replace('/api/','/api/tenant/'))['status']==404;assert tp.asgi_request('GET','/'+rel)['status']==404;negative+=5
 extra=url+('&' if '?' in url else '?')+'operator_authorized=true'; a=tp.asgi_request('GET',extra)
 if raw: assert a['status']==400
 else: assert not json.loads(a['body'])['data']['authorized']
 negative+=1
from preview_app import preview_bea_pce,preview_fed_g17,preview_msft_annual_cash,preview_treasury_curve
for f,url,data in [(preview_bea_pce,new[0][0],'bea'),(preview_fed_g17,new[1][0],'g17'),(preview_msft_annual_cash,new[2][0],'msft'),(preview_treasury_curve,new[3][0],'treasury')]:
 path,_,q=url.partition('?'); req=Request({'type':'http','method':'GET','path':path,'query_string':q.encode(),'headers':[],'client':('192.0.2.1',1)})
 a=f(req)
 if data=='treasury':assert a.status_code==403
 else: assert not a.data['authorized']
 negative+=1
assets=['researchBeaPce.mjs','beaPceCanonical.mjs','researchBeaPce.css','researchFedG17.mjs','fedG17Canonical.mjs','researchFedG17.css','researchMsftAnnualCash.js','researchMsftAnnualCash.css','researchTreasuryCurve.mjs','researchTreasuryCurve.css']
for rel in assets:
 a=tp.asgi_request('GET','/'+rel);assert a['status']==200 and a['body']==(ROOT/rel).read_bytes() and a['headers']['content-type'].startswith('text/')
assert json.loads((ROOT/'out/source_registry.json').read_bytes())['registered_rows']==18
report={'prior_cases':56,'exact_prior_semantic_matches':56,'volatile_keys':sorted(VOLATILE),'new_exact_payloads':exact,'negative_checks':negative,'static_assets_exact':len(assets),'registry18_unchanged':True,'live_ports_called':False,'status':'PROVISIONAL_FOUR_MOUNTS_ONLY','prior_hashes':result}
with (ROOT/'PROVISIONAL_ASGI.json').open('x',encoding='utf-8') as f:json.dump(report,f,indent=2)
print('PASS 56 exact prior semantic digests, 4 new exact payloads,',negative,'negative probes and 10 exact static assets')
