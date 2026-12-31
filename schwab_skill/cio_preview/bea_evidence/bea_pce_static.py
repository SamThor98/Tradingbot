"""Bounded, fixed BEA release receipt. No original HTML locally; no network."""
from pathlib import Path
import hashlib,json,stat
ROOT=Path(__file__).absolute().parent
PINS={'extracted.json': ('9c3a5626b1dc525e9df106696a2ce082f136e9490bfd04673e586ab4cd9cb832', 6936), 'fetch_receipt.json': ('b0cad3f18e40c34ec27a9a820cf6f14091a49d4043e91fc5849afd5587dd0bb0', 367), 'bea_pce_payload.json': ('5f530874f58ab6bc19c88116a7eb29e98ef417d1bb7f6f16c722281d4fda7676', 2520)}
MAX_READ=8192
def closed(reason):
    return {'schema_id':'research_bea_pce_release_v1','status':'unavailable','reason':reason,'authorized':False,'research_only':True,'read_only':True,'promotion':False,'alpha_claim':False,'pit_qualified':False,'latest_vintage_verified':False,'rows':{},'abspath_omitted':True}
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
        receipt=json.loads(read_pinned('fetch_receipt.json')); source=json.loads(read_pinned('extracted.json')); data=json.loads(read_pinned('bea_pce_payload.json'))
        if source['receipt']!=receipt or data['rows']!=source['table']['rows'] or data['laptop_raw_reported_sha256']!=receipt['sha256'] or data['laptop_raw_reported_bytes']!=receipt['byte_count'] or data['source_url']!=receipt['url']:
            return closed('receipt_payload_mismatch')
        raw=json.dumps({k:v for k,v in data.items() if k!='payload_digest'},sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
        if data['payload_digest']!=hashlib.sha256(raw).hexdigest(): return closed('payload_digest_mismatch')
        return data
    except (OSError,ValueError,KeyError,TypeError): return closed('evidence_unavailable')
