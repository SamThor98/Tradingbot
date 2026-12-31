"""Bounded fixed BEA GDP sanitized source, no raw HTML locally."""
from pathlib import Path
import hashlib,json,stat
ROOT=Path(__file__).absolute().parent
PINS={'receipt.json': ('ee54f7ca21dad853b9671d9858c4d229b237b8b922bf07adbeb93710623da644', 381), 'parsed.json': ('daacbbe3e6a92dc6438f89bd635d5b47d248b3072ec3166544b6a21d37ad7a8d', 15027), 'PUBLIC_INDEPENDENT_VALIDATION.json': ('635cda9684051d24c2c31bd82a37cff10f53a5eebd8b9518e1a7858cb19286b0', 1301), 'bea_gdp_payload.json': ('ab6e4307c52644fb2e65fdda0a2fd0ea77f067ff14da3d5ca3f4f039987f18d4', 3557)}
MAX_READ=32768
def closed(reason):
    return {'schema_id':'research_bea_gdp_release_v1','status':'unavailable','reason':reason,'authorized':False,'research_only':True,'read_only':True,'promotion':False,'alpha_claim':False,'pit_qualified':False,'latest_vintage_verified':False,'rows':[],'abspath_omitted':True}
def not_reparse(p):
    s=p.lstat()
    return not(stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&0x400)
def read_pinned(name):
    if name not in PINS:raise ValueError('unrecognized evidence file')
    digest,size=PINS[name]
    if not 0<size<=MAX_READ:raise ValueError('bad evidence size')
    path=ROOT/'data'/name
    if not all(not_reparse(p) for p in [path,*path.parents]) or path.resolve()!=path or not path.is_file():raise ValueError('noncanonical evidence')
    with path.open('rb') as f:raw=f.read(size+1)
    if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=digest:raise ValueError('evidence pin mismatch')
    return raw
def assemble():
    try:
        receipt=json.loads(read_pinned('receipt.json'));source=json.loads(read_pinned('parsed.json'));review=json.loads(read_pinned('PUBLIC_INDEPENDENT_VALIDATION.json'));data=json.loads(read_pinned('bea_gdp_payload.json'))
        keys=['measure','advance_estimate','second_estimate','third_estimate'];rows=[{k:x[k] for k in keys} for x in source['published_table']['rows']]
        if source['source']['retrieval']!=receipt or rows!=data['rows'] or data['laptop_raw_reported_sha256']!=receipt['sha256'] or data['laptop_raw_reported_bytes']!=receipt['bytes'] or data['source_url']!=receipt['url'] or review['raw_sha256'].lower()!=receipt['sha256'] or review['raw_bytes']!=receipt['bytes']:return closed('receipt_payload_mismatch')
        if data['gdp_deflator_pct'] is not None or data['numeric_expenditure_contributions'] is not None or data['numeric_industry_contributions'] is not None:return closed('receipt_payload_mismatch')
        raw=json.dumps({k:v for k,v in data.items() if k!='payload_digest'},sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
        if data['payload_digest']!=hashlib.sha256(raw).hexdigest():return closed('payload_digest_mismatch')
        return data
    except (OSError,ValueError,KeyError,TypeError):return closed('evidence_unavailable')
