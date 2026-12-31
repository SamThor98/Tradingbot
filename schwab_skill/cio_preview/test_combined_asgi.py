"""Combined report149/report151 acceptance: only direct ASGI, no live ports."""
from __future__ import annotations
from pathlib import Path
import json, hashlib, time
import test_preview as tp
import preview_app as app
from test_preview_driver_cache import ROUTES
from company_recompute_memo import MEMO
R=Path(__file__).resolve().parent
SOURCE=Path(r'D:/TradingBot_cio_semicap_history_20261230/out/envelopes')
PATH='/api/research-desk/candidate-company-operating-history'
ASOF='2026-12-29'
NAMES=('AMAT','LRCX','KLAC','ACMR','AEHR')
out=R/'out'/'combined_asgi'
out.mkdir(exist_ok=False)
def save(name,v):
    with (out/name).open('x',encoding='utf-8') as f: json.dump(v,f,indent=2)
def clean(value):
    if isinstance(value,dict):return {k:clean(v) for k,v in value.items() if k!='elapsed_ms'}
    if isinstance(value,list):return [clean(v) for v in value]
    return value
def sha(v):return hashlib.sha256(json.dumps(clean(v),sort_keys=True,separators=(',',':')).encode()).hexdigest()
def snap(url):
    start=time.perf_counter()
    response=tp.asgi_request('GET',url)
    elapsed=(time.perf_counter()-start)*1000
    data=json.loads(response['text'])
    assert response['status']==200 and data['ok'] is True and response['headers']['cache-control']=='no-store',(url,data.get('error'))
    return data,elapsed
MEMO.clear()
cases={}
base={}
for url in ROUTES:
    data,ms=snap(url)
    stem=url.split('?')[0].split('/')[-1]
    save(stem+'.json',data)
    prior=json.loads((R/'out'/'semicap_asgi'/f'{stem}.json').read_bytes())
    equal=clean(data)==clean(prior)
    # Earlier evidence receipt is fixed except explicit runtime clocks. Record
    # mismatches for diagnosis, never claim equality by silent dropping.
    base[stem]=data
    cases[url]={'http':200,'ok':True,'status':(data.get('data') or {}).get('status'),'canonical_sha256':sha(data),'parent151_canonical_equal':equal,'ms':round(ms,3)}
    if not equal:
        def diffs(a,b,p=''):
            if type(a)!=type(b):return [p]
            if isinstance(a,dict):return [q for k in (a.keys()|b.keys()) for q in ([p+'/'+k] if k not in a or k not in b else diffs(a[k],b[k],p+'/'+k))]
            if isinstance(a,list):return [p] if len(a)!=len(b) else [q for i,(x,y) in enumerate(zip(a,b,strict=True)) for q in diffs(x,y,p+'/'+str(i))]
            return [] if a==b else [p]
        cases[url]['changed_paths_sample']=diffs(clean(data),clean(prior))[:25]
    print(stem,'status',cases[url]['status'],'parent equal',equal,flush=True)
for name in NAMES:
    url=f'{PATH}?ticker={name}&as_of={ASOF}'
    data,ms=snap(url)
    ref=json.loads((SOURCE/f'{name}.json').read_bytes())
    assert data['data']==ref
    assert data['data']['quarter_count']==12
    save(name+'.json',data);cases[url]={'http':200,'ok':True,'exact_report150':True,'status':ref['status'],'receipts':len(ref['receipts']),'canonical_sha256':sha(data),'ms':round(ms,3)}
    print(name,'exact semicap',ref['status'],flush=True)
cache=[]
parent149={row['ticker']:row for row in json.loads((R/'out/company_cache_timings.json').read_text())['rows']}
for name,stem in (('CAT','reconciled-net-income-operating-history'),('WMT','reconciled-wmt-operating-history'),('AVGO','reconciled-net-income-operating-history')):
    url=f'/api/research-desk/{stem}?ticker={name}&as_of={ASOF}'
    first=base.get(stem) if name!='AVGO' else None
    if first is None:
        first,_=snap(url);save('AVGO_reconciled.json',first)
    before=MEMO.hits
    warm,ms=snap(url)
    assert MEMO.hits==before+1
    assert clean(first)==clean(warm)
    assert sha(warm)==parent149[name]['canonical_sha256']
    cache.append({'ticker':name,'canonical_sha256':sha(warm),'exact_report149':True,'warm_ms':round(ms,3),'status':warm['data']['status']})
    save(name+'_warm.json',warm)
    print(name,'warm exact report149',round(ms,3),flush=True)
assert MEMO.hits==3 and MEMO.misses==3
assert len(MEMO._entries)==3 and sum(len(v.rows_json) for v in MEMO._entries.values())==23951
rejects=[]
for query in ('ticker=AMAT&as_of=2026-12-28','ticker=AMAT&as_of=2026-12-29&x=1','ticker=AMAT&as_of=2026-12-29&ticker=AMAT','ticker=AMAT&as_of=2026-12-29&as_of=2026-12-29','ticker=amat&as_of=2026-12-29'):
    status,data=tp.asgi_json('GET',PATH+'?'+query)
    assert status==200 and data['data']['status']=='unavailable' and not data['data']['quarters']
    rejects.append(query)
for p in ('researchSemicapHistory.js','researchTickerContextCandidatePolicy.js'):
    response=tp.asgi_request('GET','/static/modules/'+p);assert response['status']==200 and response['body']==(R/p).read_bytes()
assert len([x for x in app.SAFE_GET_PATHS if x.startswith('/api/research-desk/')])==20
assert tp.asgi_request('GET','/api/research-desk/portfolio')['status']==404
save('results.json',{'cases':cases,'cache':cache,'cache_hits':MEMO.hits,'cache_misses':MEMO.misses,'cache_stored_bytes':23951,'invalid_semicap_queries':rejects,'live_ports_called':False})
print('PASS 20 old + five semicap exact + three memo warm exact + five invalid; old-parent mismatches:',[(u,v.get('changed_paths_sample')) for u,v in cases.items() if v.get('parent151_canonical_equal') is False],flush=True)

