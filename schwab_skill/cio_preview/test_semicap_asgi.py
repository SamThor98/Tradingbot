from pathlib import Path
import json, hashlib, sys, unittest
import test_preview as tp
import preview_app as app
from test_preview_driver_cache import ROUTES
R=Path(__file__).resolve().parent
SOURCE=Path(r'D:/TradingBot_cio_semicap_history_20261230/out/envelopes')
TICKERS=('AMAT','LRCX','KLAC','ACMR','AEHR')
PATH='/api/research-desk/candidate-company-operating-history'
ASOF='2026-12-29'
def save(p,data):
 with p.open('x',encoding='utf8') as f:json.dump(data,f)
output=R/'out'/'semicap_asgi';output.mkdir(exist_ok=False)
cases={}
for route in ROUTES:
 resp=tp.asgi_request('GET',route);data=json.loads(resp['text']);assert resp['status']==200 and data['ok'] is True, (route,resp['status'],data.get('error'))
 assert resp['headers']['cache-control']=='no-store'
 cases[route]={'http':resp['status'],'ok':data['ok'],'bytes':len(resp['body']),'data_status':(data.get('data') or {}).get('status') if isinstance(data.get('data'),dict) else None}
 # Save actual fixtures under stage only; all names from fixed constants.
 fn=route.split('?')[0].split('/')[-1]+'.json';save(output/fn,data)
 print('old',route,resp['status'],len(resp['body']))
for t in TICKERS:
 route=f'{PATH}?ticker={t}&as_of={ASOF}'
 resp=tp.asgi_request('GET',route);data=json.loads(resp['text']);ref=json.loads((SOURCE/f'{t}.json').read_bytes())
 assert resp['status']==200 and data['ok'] is True and data['data']==ref,(t,data.get('data',{}).get('reason'))
 assert resp['headers']['cache-control']=='no-store'
 save(output/f'{t}.json',data);cases[route]={'http':200,'exact':True,'status':ref['status'],'receipts':len(ref['receipts'])};print(t,'exact',ref['status'],len(ref['quarters']),len(ref['receipts']))
# Existing ticker route stays old profile and exact scope; semicap invalid/duplicate/unknown reject.
for query in ('ticker=AMAT&as_of=2026-12-28','ticker=AMAT&as_of=2026-12-29&x=1','ticker=AMAT&as_of=2026-12-29&ticker=AMAT','ticker=AMAT&as_of=2026-12-29&as_of=2026-12-29','ticker=amat&as_of=2026-12-29'):
 status,data=tp.asgi_json('GET',PATH+'?'+query);assert status==200 and data['data']['status']=='unavailable' and not data['data']['quarters'],query
print('5 strict invalids closed')
for p in ('researchSemicapHistory.js','researchTickerContextCandidatePolicy.js'):
 resp=tp.asgi_request('GET','/static/modules/'+p);assert resp['status']==200 and resp['body']==(R/p).read_bytes()
assert len([x for x in app.SAFE_GET_PATHS if x.startswith('/api/research-desk/')])==20
save(output/'results.json',cases)
print('20 old + 5 exact new + 5 invalid + static assets PASS')

