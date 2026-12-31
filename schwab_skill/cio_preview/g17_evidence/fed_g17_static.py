"""Fixed public sanitized Fed G17 Table11 archive. No raw HTML locally."""
from pathlib import Path
import hashlib,json,stat,csv,io
ROOT=Path(__file__).absolute().parent
PINS={'fetch_receipt.json': ('523759f0dc6937e5d8127ecb557c2e0dfeace60c001702e361e78117abceae43', 539), 'table11_monthly.json': ('e528fa66955667c08eb58ca46a3f573e0882e7c9529cfd710600d054b71d2d54', 13530), 'table11_summary.json': ('518428b6eb6eed3512a019d91f40009b127d094b7f3f72d1234307544b9aed6d', 1867), 'table11_monthly.csv': ('6355a3776fa0df3f42343ea6016fd4c18738445481cee3d6fd2d2a486ad65fea', 2434), 'fed_g17_payload.json': ('946742de59d89b8c493cab8e6a38b5a3966afe628fb436b0331ce75f29ffa011', 13506)}
MAX_READ=32768
def closed(reason):
    return {'schema_id':'research_fed_g17_table11_v1','status':'unavailable','reason':reason,'authorized':False,'research_only':True,'read_only':True,'promotion':False,'alpha_claim':False,'pit_qualified':False,'latest_vintage_verified':False,'rows':[],'abspath_omitted':True}
def not_reparse(p):
    s=p.lstat()
    return not(stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&0x400)
def read_pinned(name):
    if name not in PINS: raise ValueError('unrecognized evidence file')
    digest,size=PINS[name]
    if not 0<size<=MAX_READ: raise ValueError('bad evidence size')
    path=ROOT/'data'/name
    if not all(not_reparse(p) for p in [path,*path.parents]) or path.resolve()!=path or not path.is_file(): raise ValueError('noncanonical evidence')
    with path.open('rb') as f: raw=f.read(size+1)
    if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=digest: raise ValueError('evidence pin mismatch')
    return raw
def assemble():
    try:
        receipt=json.loads(read_pinned('fetch_receipt.json')); source=json.loads(read_pinned('table11_monthly.json')); summary=json.loads(read_pinned('table11_summary.json')); data=json.loads(read_pinned('fed_g17_payload.json')); c=list(csv.DictReader(io.StringIO(read_pinned('table11_monthly.csv').decode())))
        if source['summary']!=summary or data['rows']!=source['rows'] or data['latest']!=summary['latest'] or data['laptop_raw_reported_sha256']!=receipt['source_sha256'] or data['laptop_raw_reported_bytes']!=receipt['source_bytes'] or data['source_url']!=receipt['url'] or len(c)!=len(data['rows']): return closed('receipt_payload_mismatch')
        for x,y in zip(data['rows'],c):
            if x['period']!=y['period'] or any((v=='unknown' and y[k]!='unknown') or (v!='unknown' and float(y[k])!=v) for k,v in x.items() if k!='period'):return closed('receipt_payload_mismatch')
        raw=json.dumps({k:v for k,v in data.items() if k!='payload_digest'},sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
        if data['payload_digest']!=hashlib.sha256(raw).hexdigest(): return closed('payload_digest_mismatch')
        return data
    except (OSError,ValueError,KeyError,TypeError): return closed('evidence_unavailable')
